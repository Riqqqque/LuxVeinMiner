"""Extra cases for the disposable project fixture. Run after the base suite."""
from collections import Counter
from pathlib import Path
import runpy
import re
import time

root = Path(__file__).resolve().parents[1]
fixture = root / "build/fixture"
config = fixture / "plugins/veinminer/config.toml"
api = runpy.run_path(str(root / "tests/client.py"))


def reload_config(c, text, cap):
    config.write_text(text, encoding="utf-8")
    log = root / "build/live.log"
    offset = log.stat().st_size
    c.cmd("plugin reload veinminer")
    # An unchanged cap cannot establish that the new module actually loaded.
    def completed():
        with log.open("rb") as stream:
            stream.seek(offset)
            output = stream.read()
        return b"[veinminer] Lux VeinMiner ready." in output or b"[veinminer] Keeping previous rules." in output
    c.wait(8, completed, "reload confirmation")
    c.messages.clear()
    c.cmd("vm status")
    c.wait(2, lambda: any(f"Server Cap: {cap}" in msg for msg in c.chat), "config cap")


def check_access_change(c):
    """Only in the isolated fixture. The guest never receives operator status."""
    chest = runpy.run_path(str(root / "tests/chest.py"))
    with api["closing"](api["Client"](25579, "VeinAccess")) as guest:
        guest.join()
        menu = chest["_Screen"](guest)
        guest.handle = menu.handle
        digest = api["hashlib"].md5(b"OfflinePlayer:VeinAccess").digest()
        identity = api["uuid"].UUID(bytes=digest, version=3)
        grant = f'owner_uuid = "{identity}"\nmax_blocks = 7\nhold_sneak = true\n'
        reload_config(c, grant, 7)
        assert "/vm admin" in chest["suggestions"](guest, "/vm ")
        guest.cmd("vm admin")
        menu.expect("Server Settings")
        menu.check(28, "Hold Sneak - ON")
        menu.check(19, "Player Block Cap", "- 7 Blocks.")
        old, state = menu.window, menu.state
        reload_config(c, "max_blocks = 0\n", 7)
        assert "/vm admin" not in chest["suggestions"](guest, "/vm ")
        if menu.window == old:
            guest.send(18, chest["_vint"](old) + chest["_vint"](state) +
                       chest["struct"].pack(">hbBBB", 19, 0, 0, 0, 0))
            guest.wait(.3)
        guest.cmd("vm admin max_blocks 8")
        guest.wait(2, lambda: any(b"Requires veinminer.admin" in m for m in guest.messages), "revoked access")
        c.messages.clear()
        c.cmd("vm admin status")
        c.wait(2, lambda: any("Player Block Cap: 7 | Extended Cap: 32" in m for m in c.chat), "unchanged rules")
        c.cmd("vm admin reset")
        c.verify("")
        assert "/vm admin" not in chest["suggestions"](guest, "/vm ")
        reload_config(c, grant, 7)
        assert "/vm admin" in chest["suggestions"](guest, "/vm ")
        reload_config(c, "max_blocks = 7\n", 7)
        assert "/vm admin" not in chest["suggestions"](guest, "/vm ")
        print("PASS guest grant, invalid file revocation, stale owner view, reset and valid removal")


def extra(c):
    c.setup()
    c.cmd("vm admin reset", "vm reset", "vm mode always", "attribute @s minecraft:block_break_speed base set 1024")
    c.fixture("iron_pickaxe[minecraft:damage=247]")
    c.dig()
    c.wait(.75)
    assert any(b"Durability Left: 1" in msg and msg.endswith(b"\x01") for msg in c.messages)
    assert c.alerts == 1
    c.verify("if block 8 100 8 air if block 9 100 8 diamond_ore")
    c.cmd("setblock 8 100 8 stone", "vm mode off")
    c.wait(.2)
    c.dig((8,100,8))
    c.wait(.35)
    c.verify("if block 8 100 8 stone if items entity @s weapon.mainhand iron_pickaxe[minecraft:damage=249]")
    print("PASS action bar, sound and reserve veto on manual stone with mode Off")
    c.cmd("vm reserve 0", "vm mode always")
    c.fixture("iron_pickaxe[minecraft:damage=249]")
    c.dig()
    c.wait(.75)
    c.verify("if block 7 100 8 air if block 8 100 8 diamond_ore unless items entity @s weapon.mainhand iron_pickaxe")
    print("PASS manual last use, no automated break")
    c.cmd("vm reserve 1")
    c.fixture("wooden_pickaxe")
    c.dig()
    c.result("insufficient tool", 1, tool="wooden_pickaxe",
             extra=['unless entity @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}]'])
    c.fixture(ore="ancient_debris")
    c.dig()
    c.result("debris on by default", 3, ore="ancient_debris")
    c.cmd("vm admin ancient_debris off")
    c.fixture(ore="ancient_debris")
    c.dig()
    c.result("debris turned off", 1, ore="ancient_debris")
    c.cmd("vm admin ancient_debris on")
    c.fixture()
    c.cmd("fill 7 100 8 10 103 8 diamond_ore", "fill 7 100 9 10 103 9 diamond_ore")
    c.cmd("vm limit 16")
    # Avoid the guard at (10,100,8) by staying entirely to its left.
    c.cmd("fill 10 100 8 10 103 9 air")
    c.dig()
    c.wait(2.8)
    c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=16]")
    print("PASS 16 inclusive cap on 24 connected ores")
    c.cmd("vm limit 32", "fill 7 100 8 10 103 9 air")
    c.fixture()
    c.cmd("vm mode off", "vm toggle", "vm limit 999", "vm reserve -1", "vm status")
    c.wait(.4)
    assert "Mode: Always | Limit: 32 | Reserve: 1" in c.chat[-1]
    c.cmd("item replace entity @s weapon.mainhand with emerald_ore", "vm suggest")
    c.wait(.4)
    assert b"minecraft:emerald_ore" in c.messages[-1], c.messages[-1]
    print("PASS toggle, bad input and held-block suggestion")
    c.cmd("vm admin enchant on")
    c.fixture()
    c.dig()
    c.result("no Vein Miner enchantment", 1)
    c.fixture()
    c.cmd("enchant @s veinminer:vein_miner 1")
    c.wait(.25)
    c.dig()
    c.result("enchanted pickaxe", 3)
    c.cmd("vm admin enchant off", "vm admin hunger on", "vm admin hunger_cost 1", "difficulty normal")
    c.fixture()
    c.cmd("scoreboard objectives add vmfood dummy",
          "execute store result score before vmfood run data get entity @s foodLevel")
    c.dig()
    c.wait(.6)
    c.cmd("execute store result score after vmfood run data get entity @s foodLevel",
          "scoreboard players operation before vmfood -= after vmfood")
    c.verify("if score before vmfood matches 2")
    c.cmd("scoreboard objectives remove vmfood","difficulty peaceful", "vm admin reset")
    print("PASS hunger charged for two extras only")
    original = config.read_text(encoding="utf-8")
    try:
        check_access_change(c)
        reload_config(c, "max_blocks = 1000\nextended_max = 2000\nradius = 16\n", 1000)
        reload_config(c, "max_blocks = 2001\n", 1000)
        reload_config(c, "radius = 17\n", 1000)
        reload_config(c, "ticket_size = 0\n", 1000)
        reload_config(c, "ticket_size = 33\n", 1000)
        c.messages.clear()
        c.cmd("vm admin status")
        limits = "Player Block Cap: 1000 | Extended Cap: 2000 | Search Radius: 16"
        c.wait(2, lambda: any(limits in msg for msg in c.chat), "retained limits after invalid reloads")
        print("PASS large file caps and atomic rejection of out-of-range limits")
        custom = 'max_blocks = 5\nworlds = ["minecraft:overworld"]\n'
        reload_config(c, custom, 5)
        reload_config(c, "max_blocks = 0\n", 5)
        reload_config(c, 'families = ["minecraft:no_such_block"]\n', 5)
        c.fixture(ore="ancient_debris")
        c.dig()
        c.result("debris stays on after invalid reloads", 3, ore="ancient_debris")
        reload_config(c, 'worlds = ["minecraft:the_nether"]\n', 32)
        c.fixture()
        c.dig()
        c.result("excluded dimension", 1)
        reload_config(c, 'instant = false\ninterval = 20\n', 32)
        c.fixture()
        c.cmd("fill 7 100 8 9 103 8 diamond_ore")
        c.dig()
        c.wait(10.8)
        c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=10]")
        assert any(b"Expired" in m for m in c.messages)
        print("PASS expiry after 200 ticks")
        c.cmd("fill 7 100 8 9 103 8 air")
        c.fixture()
        c.dig()
        c.wait(.3)
        c.cmd("setblock 8 100 8 deepslate_diamond_ore")
        c.wait(1.1)
        c.verify("if block 7 100 8 air if block 8 100 8 deepslate_diamond_ore if block 9 100 8 diamond_ore")
        print("PASS stale replacement in same family")
        c.fixture()
        c.dig()
        c.wait(.3)
        c.close()
        time.sleep(1.25)
        with api["closing"](api["Client"](25579)) as new:
            new.join()
            new.verify("if block 7 100 8 air if block 8 100 8 diamond_ore if block 9 100 8 diamond_ore")
            print("PASS logout stops scheduled work")
            reload_config(new, original, 32)
            new.cmd("vm mode always", "vm limit 2", "vm admin max_blocks 12")
            new.verify("")
    finally:
        config.write_text(original, encoding="utf-8")


def audit(path):
    ops = set()
    last = {}
    extras_per_tick = Counter()
    groups = {}
    positions = {}
    data = path.read_text(errors="replace")
    assert "Plugin Host/ERROR" not in data and "failed in" not in data
    for tick, op, origin, secondary, x, y, z in re.findall(
            r"\[veinguard\] harvest (\d+) (\d+) (\d+) (\w+) (-?\d+) (-?\d+) (-?\d+)", data):
        assert op not in ops
        ops.add(op)
        cells = positions.setdefault(origin, set())
        assert (x, y, z) not in cells, (origin, x, y, z)
        cells.add((x, y, z))
        if secondary == "true":
            assert op != origin and origin in last and int(tick) >= last[origin]
            extras_per_tick[int(tick)] += 1
        else:
            assert origin == op
        last[origin] = int(tick)
        groups.setdefault(origin, []).append(int(tick))
    assert extras_per_tick and max(extras_per_tick.values()) <= 32, extras_per_tick
    if path.name == "live.log":
        fast = next(t for t in groups.values() if len(t) == 16)
        assert fast[0] < fast[1] and fast[-1] - fast[0] < 15, fast
        assert len(set(fast[1:])) < 15, fast
        assert any(len(t)==10 and all(b-a>=20 for a,b in zip(t,t[1:])) for t in groups.values()), groups
        print(f"PASS 15 extras in {fast[-1] - fast[0]} ticks, Normal spacing at least 20 ticks")
    print(f"PASS {len(ops)} unique harvest IDs, {sum(extras_per_tick.values())} linked secondary breaks and tick pacing")


if __name__ == "__main__":
    import sys
    if "--disposable" not in sys.argv or "server-port=25579" not in (fixture / "server.properties").read_text().splitlines():
        raise SystemExit("Requires build/fixture on port 25579 and --disposable")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        extra(player)
    audit(root / "build/live.log")
