"""Replay dense veins with preview swings and Instant XP on the disposable host."""
from collections import defaultdict
from pathlib import Path
import re
import runpy
import struct
import sys

tests = Path(__file__).parent
features = runpy.run_path(str(tests / "features.py"))
api = features["api"]
LIMITS = [32, 16, 16, 32, 32, 16, 32, 16, 32, 16]


def audit_harvests(path):
    log = path.read_text(errors="replace")
    assert "Plugin Host/ERROR" not in log and "time budget" not in log
    groups = defaultdict(set)
    seen = set()
    for op, origin, secondary, x, y, z in re.findall(
            r"\[veinguard\] harvest \d+ (\d+) (\d+) (\w+) (-?\d+) (-?\d+) (-?\d+)", log):
        assert op not in seen and (x, y, z) not in groups[origin]
        assert (secondary == "true") == (op != origin) == bool(groups[origin])
        seen.add(op)
        groups[origin].add((x, y, z))
    assert [len(g) for g in groups.values()] == LIMITS + [3, 2, 1]
    print(f"PASS {len(seen)} unique successful operations with no duplicated positions per vein")


def check(c):
    c.setup()
    c.cmd("vm admin reset", "vm reset", "vm admin instant_xp on", "vm preview on",
          "vm stats on", "attribute @s minecraft:block_break_speed base set 1024")
    c.verify("")
    try:
        c.sneak(True)
        for index, count in enumerate(LIMITS):
            if index:
                c.cmd(f"vm limit {count}")
            c.fixture()
            c.cmd("fill 6 100 6 9 103 9 diamond_ore")
            c.verify("if block 6 103 9 diamond_ore")
            c.messages.clear()
            c.send(46)
            c.dig((7, 100, 6))
            for _ in range(3):
                c.wait(.08)
                c.send(46)
            c.wait(4, lambda: any("Blocks Mined:" in text for text in c.chat), "chain feedback")
            receipt = next(text for text in c.chat if "Blocks Mined:" in text)
            print(index, receipt, flush=True)
            assert f"Blocks Mined: {count} | Limit Reached" in receipt
            c.verify(f"if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage={count}]")
            with features["screen"](c, "vm stats last", "Statistics") as menu:
                totals = features["totals"](menu)
                assert totals[:4] == [1, count, count, count - 1] and totals[5] == count, totals
                assert 3 * count <= totals[4] <= 7 * count
        print("PASS 10 dense veins with Auto Preview, Instant XP, actual wear and recorded totals")
        # The +Z branch comes first and lies beyond reach. Its -Z sibling
        # must still mine, without traversing or retrying the missed block.
        c.cmd("fill 6 100 6 9 103 9 air")
        c.fixture()
        c.cmd("fill 7 100 8 9 100 8 air", "fill 8 100 8 8 100 12 diamond_ore")
        c.verify("if block 8 100 10 diamond_ore")
        c.messages.clear()
        c.dig((8, 100, 10))
        c.wait(1.5)
        print([s for s in c.chat if "Blocks Mined:" in s], flush=True)
        c.verify("if block 8 100 8 air if block 8 100 9 air if block 8 100 10 air "
                 "if block 8 100 11 diamond_ore if block 8 100 12 diamond_ore",
                 "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=3]")
        assert "VeinMiner | Blocks Mined: 3 | Out of Reach" in c.chat
        print("PASS reachable sibling completes after an out-of-reach branch")
        c.cmd("vm limit 2", "item replace entity @s weapon.mainhand with diamond_pickaxe",
              "fill 8 100 8 8 100 12 diamond_ore")
        c.verify("if block 8 100 10 diamond_ore")
        c.messages.clear()
        c.dig((8, 100, 10))
        c.wait(2, lambda: "VeinMiner | Blocks Mined: 2 | Limit Reached" in c.chat, "two-block fork")
        c.verify("if block 8 100 8 diamond_ore if block 8 100 9 air if block 8 100 10 air "
                 "if block 8 100 11 diamond_ore if block 8 100 12 diamond_ore",
                 "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=2]")
        print("PASS a range miss does not consume the last available slot")
        # Stock API 1.5 checks the player's current reach. Move after the
        # direct harvest but before the first delayed request.
        c.sneak(False)
        c.cmd("vm admin instant off", "vm admin interval 20", "vm limit 32",
              "vm mode always", "fill 8 99 1 8 99 3 stone")
        c.fixture()
        c.messages.clear()
        c.dig()
        # A command in the same network tick can run ahead of the dig.
        c.wait(.2)
        c.verify("if block 7 100 8 air if block 8 100 8 diamond_ore")
        # A teleport invalidates the origin independently of reach.
        for step in range(1, 14):
            c.send(31, struct.pack(">dddffB", 8.5, 100., 5.5 - step * .30, 0., 20., 1))
            c.send(13)  # client_tick_end, one position per client tick
            c.wait(.05)
        c.verify("if entity @s[x=8.5,y=100,z=1.6,distance=..0.3]")
        c.wait(3, lambda: "VeinMiner | Blocks Mined: 1 | Out of Reach" in c.chat, "walk away")
        c.verify("if block 8 100 8 diamond_ore if block 9 100 8 diamond_ore",
                 "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=1]")
        print("PASS stock Calcite rechecks live reach after moving away")
    finally:
        c.sneak(False)
        c.cmd("tp @s 8.5 100 5.5 0 20", "fill 8 99 1 8 99 3 air",
              "fill 6 100 6 9 103 9 air", "fill 8 100 8 8 100 12 air", "vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    props = (tests.parent/"build/fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {"server-ip=127.0.0.1", "server-port=25579", "online-mode=false"}.issubset(props):
        raise SystemExit("Requires the local disposable fixture")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        check(player)
    audit_harvests(tests.parent / "build/live.log")
