"""Connected branches, interruption and ownership on the disposable server."""
import argparse
from contextlib import closing
from pathlib import Path
import re
import runpy
import struct

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "build"
LOG = LAB / "live.log"
PORT = 25579
features = runpy.run_path(str(ROOT / "tests/features.py"))
api = features["api"]
Client = api["Client"]
block = api["block"]
ORE = "diamond_ore"
DEEP = "deepslate_diamond_ore"
LINE = ((7, 100, 8), (8, 100, 8), (9, 100, 8))


def settings(c, *commands):
    for command in commands:
        c.cmd("vm " + command)
        c.wait(.13)


def prepare(c, cells, tool="diamond_pickaxe"):
    c.cmd("kill @e[type=item,distance=..12]", "kill @e[type=experience_orb,distance=..12]",
          "fill 4 100 6 13 103 12 air", f"item replace entity @s weapon.mainhand with {tool}")
    for (x, y, z), material in cells.items():
        c.cmd(f"setblock {x} {y} {z} {material}")
    c.verify(" ".join(block(pos, material) for pos, material in cells.items()))
    c.wait(.15)
    c.messages.clear()
    return LOG.stat().st_size


def feedback(c, count, reason, timeout=5):
    c.wait(timeout, lambda: any("Blocks Mined:" in text for text in c.chat), "mining receipt")
    line = next(text for text in c.chat if "Blocks Mined:" in text)
    assert f"Blocks Mined: {count} | {reason}" in line, line
    print(line, flush=True)


def verify(c, offset, mined, untouched=None, *, damage=None, interval=0, race=False):
    # Compare a live world query and the actual tool with the independent
    # veinguard log. A single successful receipt cannot stand in for either.
    cells = dict.fromkeys(mined, "air")
    cells.update(untouched or {})
    c.verify(" ".join(block(pos, material) for pos, material in cells.items()))
    if not race:
        n = len(mined) if damage is None else damage
        c.verify(f"if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage={n}]")
    with LOG.open("rb") as f:
        f.seek(offset)
        log = f.read().decode(errors="replace")
    assert not any(s in log for s in ("Plugin Host/ERROR", "over its time budget", "PLUGIN DISABLED"))
    rows = re.findall(r"\[veinguard\] harvest (\d+) (\d+) (\d+) (true|false) (-?\d+) (-?\d+) (-?\d+)", log)
    assert len(rows) == len(mined) == len({r[1] for r in rows}), rows
    assert {tuple(map(int, r[-3:])) for r in rows} == set(mined), rows
    roots = {op: int(tick) for tick, op, origin, secondary, *_ in rows if op == origin and secondary == "false"}
    assert len(roots) == (2 if race else 1), rows
    for tick, op, origin, secondary, *_ in rows:
        assert origin in roots and (secondary == "true") == (op != origin), rows
        assert int(tick) >= roots[origin], rows
    ticks = [int(r[0]) for r in rows]
    if race:
        assert rows[-1][3] == "true" and tuple(map(int, rows[-1][-3:])) == LINE[1], rows
        assert ticks[1] < ticks[2], rows
    elif interval:
        assert all(b - a >= interval for a, b in zip(ticks, ticks[1:])), rows
    print(f"Verified {len(rows)} unique harvests at ticks {ticks}", flush=True)


def last(c, n):
    with features["screen"](c, "vm stats last", "Statistics") as menu:
        values = features["totals"](menu)
        assert values[:4] == [1, n, n, n-1] and values[5] == n, values


def diagonal(c):
    # First an edge, then two corners. Gold is adjacent but out of family.
    chain = ((7, 100, 8), (8, 101, 8), (9, 102, 9), (10, 103, 10))
    other = {(6, 100, 8): "gold_ore"}
    cells = dict.fromkeys(chain, ORE)
    cells[chain[1]] = DEEP
    offset = prepare(c, cells | other)
    c.dig(chain[0])
    feedback(c, 4, "Complete")
    verify(c, offset, chain, other)
    last(c, 4)
    print("PASS edge and corner links across diamond variants, adjacent gold untouched", flush=True)
    del cells[chain[2]]
    offset = prepare(c, cells)
    c.dig(chain[0])
    feedback(c, 2, "Complete")
    verify(c, offset, chain[:2], {chain[2]: "air", chain[3]: ORE})
    last(c, 2)
    print("PASS missing diagonal bridge cannot connect a detached block", flush=True)


def denied(c):
    root, sibling = (9, 100, 8), (8, 101, 7)
    # The ore at x=11 touches only the vetoed x=10 target.
    protected = {(10, 100, 8): ORE, (11, 100, 8): ORE}
    offset = prepare(c, {root: ORE, sibling: ORE} | protected)
    c.dig(root)
    feedback(c, 2, "Break Denied")
    verify(c, offset, (root, sibling), protected)
    last(c, 2)
    print("PASS denied parent blocks its descendant while independent sibling mines", flush=True)


def reserve(c):
    # Diamond has 1561 uses. Leave three available, with the last one reserved.
    settings(c, "reserve 1")
    offset = prepare(c, dict.fromkeys(LINE, ORE), "diamond_pickaxe[minecraft:damage=1558]")
    c.dig()
    c.wait(4, lambda: any("Durability Left: 1" in t for t in c.chat), "reserve warning")
    verify(c, offset, LINE[:2], {LINE[2]: ORE}, damage=1560)
    last(c, 2)
    c.dig(LINE[2])
    c.wait(.5)
    verify(c, offset, LINE[:2], {LINE[2]: ORE}, damage=1560)
    print("PASS reserve stops the batch and the following manual swing at one use", flush=True)


def delayed(c):
    settings(c, "admin instant off", "admin interval 20")
    offset = prepare(c, dict.fromkeys(LINE, ORE))
    c.dig()
    c.wait(.18)
    c.verify("if block 7 100 8 air if block 8 100 8 diamond_ore")
    return offset


def stale(c):
    offset = delayed(c)
    # Same family, different exact runtime state.
    c.cmd("setblock 8 100 8 deepslate_diamond_ore")
    feedback(c, 1, "Block Changed")
    verify(c, offset, LINE[:1], {LINE[1]: DEEP, LINE[2]: ORE})
    print("PASS stale bridge and its descendant remain intact", flush=True)


def tool(c):
    offset = delayed(c)
    c.send(54, struct.pack(">h", 1))
    c.send(54, struct.pack(">h", 0))
    c.send(13)
    feedback(c, 1, "Tool Changed")
    verify(c, offset, LINE[:1], dict.fromkeys(LINE[1:], ORE))
    print("PASS changing and restoring the selected slot interrupts the vein", flush=True)


def walk(c):
    c.cmd("fill 8 99 1 8 99 3 stone")
    offset = delayed(c)
    # A teleport would invalidate the origin. Walk outside ordinary reach
    # before the first delayed break, one movement per client tick.
    for step in range(1, 14):
        c.send(31, struct.pack(">dddffB", 8.5, 100., 5.5 - step * .30, 0., 20., 1))
        c.send(13)
        c.wait(.05)
    c.verify("if entity @s[x=8.5,y=100,z=1.6,distance=..0.3] if block 8 100 8 diamond_ore")
    feedback(c, 3, "Complete")
    c.verify("if entity @s[x=8.5,y=100,z=1.6,distance=..0.3]")
    verify(c, offset, LINE, interval=20)
    last(c, 3)
    print("PASS Normal mode continues after walking out of reach with mine_from_origin", flush=True)


def race(c):
    # Give both clients time to commit their own origin before the shared
    # target is processed. Each must pay for exactly its own successful hits.
    settings(c, "admin instant off", "admin interval 10")
    with closing(Client(PORT, "VeinPeer")) as peer:
        peer.join()
        c.cmd("gamemode survival VeinPeer", "tp VeinPeer 9.5 100 5.5 0 20",
              "attribute VeinPeer minecraft:block_break_speed base set 1024",
              "item replace entity VeinPeer weapon.mainhand with diamond_pickaxe")
        peer.wait(4, lambda: peer.loc == (9.5, 100., 5.5), "peer teleport")
        settings(peer, "reset", "mode always")
        offset = prepare(c, dict.fromkeys(LINE, ORE))
        peer.messages.clear()
        c.dig(LINE[0])
        peer.dig(LINE[-1])
        c.wait(2.2)
        peer.wait(.2)
        verify(c, offset, LINE, race=True)
        c.cmd("scoreboard objectives add vm08race dummy", "scoreboard players set wear vm08race 0")
        for actor in (c, peer):
            name = actor.name
            c.cmd(f'execute store result score {name} vm08race run data get entity {name} SelectedItem.components."minecraft:damage"',
                  f"scoreboard players operation wear vm08race += {name} vm08race")
            c.verify(f"if score {name} vm08race matches 1..2")
        c.verify("if score wear vm08race matches 3")
        c.cmd("scoreboard players set total vm08race 0",
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] store result score @s vm08race run data get entity @s Item.count',
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] run scoreboard players operation total vm08race += @s vm08race')
        c.verify("if score total vm08race matches 3")
        c.cmd("attribute VeinPeer minecraft:block_break_speed base reset")
        settings(peer, "reset")
        print("PASS concurrent roots, one shared harvest, three diamond drops and three uses", flush=True)


CASES = (diagonal, denied, reserve, stale, tool, race, walk)


def check(c, selected):
    c.setup()
    c.send(13)
    c.cmd("attribute @s minecraft:block_break_speed base set 1024",
          "scoreboard objectives remove vm08race")
    try:
        settings(c, "admin reset", "reset", "mode always", "stats on")
        for case in CASES:
            if not selected or case.__name__ == selected:
                print("READY", case.__name__, flush=True)
                case(c)
    finally:
        settings(c, "stop", "admin reset", "reset")
        c.cmd("tp @s 8.5 100 5.5 0 20", "fill 8 99 1 8 99 3 air",
              "fill 4 100 6 13 103 12 air", "attribute @s minecraft:block_break_speed base reset",
              "scoreboard objectives remove vm08race", "kill @e[type=item,distance=..12]",
              "kill @e[type=experience_orb,distance=..12]")
        c.verify("")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disposable", action="store_true", required=True)
    parser.add_argument("--case", choices=[case.__name__ for case in CASES])
    args = parser.parse_args()
    props = (LAB / "fixture/server.properties").read_text().splitlines()
    if not {"server-ip=127.0.0.1", "server-port=25579", "online-mode=false"}.issubset(props):
        raise SystemExit("Requires the disposable loopback fixture")
    with closing(Client(PORT)) as player:
        player.join()
        check(player, args.case)
