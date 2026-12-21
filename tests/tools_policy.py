"""Tool policy checks for the disposable Java 779 fixture in tests/run.py."""
from pathlib import Path
import runpy
import sys


TESTS = Path(__file__).resolve().parent
BUILD = TESTS.parent / "build"
api = runpy.run_path(str(TESTS / "client.py"))
MATERIALS = ("wooden", "stone", "copper", "iron", "golden", "diamond", "netherite")


def harvest(c, tool, block, count, label, *, enchanted=False):
    c.fixture(tool, block)
    if enchanted:
        c.cmd("enchant @s veinminer:vein_miner 1")
        c.verify('if data entity @s SelectedItem.components."minecraft:enchantments"."veinminer:vein_miner"')
    c.dig()
    cost = 2 if tool.endswith("_sword") else 1
    c.result(label, count, tool=tool, ore=block, damage=cost * count)


def reload_unchanged(c):
    # Wait for this specific reload before testing the persisted policies.
    log = BUILD / "live.log"
    offset = log.stat().st_size

    def loaded():
        with log.open("rb") as f:
            f.seek(offset)
            return b"[veinminer] Lux VeinMiner ready." in f.read()

    c.cmd("calcite plugin reload veinminer")
    c.wait(8, loaded, "unchanged policy reload")


def check(c):
    c.setup()
    try:
        c.cmd("vm admin reset", "vm reset", "vm mode always",
              "attribute @s minecraft:block_break_speed base set 1024")
        c.sneak(False)
        for material in MATERIALS:
            harvest(c, material + "_axe", "oak_log", 3, material + " axe")
        c.fixture("diamond_axe", "oak_log")
        c.cmd("setblock 8 101 8 birch_log")
        c.verify("if block 8 101 8 birch_log")
        c.dig()
        c.result("adjacent birch excluded from oak vein", 3, tool="diamond_axe",
                 ore="oak_log", extra=["if block 8 101 8 birch_log"])

        harvest(c, "diamond_shovel", "dirt", 3, "shovel on dirt")
        harvest(c, "diamond_pickaxe", "dirt", 1, "wrong tool on hand-harvestable dirt")
        harvest(c, "iron_hoe", "hay_block", 3, "hoe on hay")
        harvest(c, "diamond_sword", "cobweb", 3, "sword uses two durability per cobweb")

        # Four durability remain. One swing leaves two, insufficient to pay
        # for a second swing while keeping the one-point default reserve.
        c.fixture("diamond_sword[minecraft:damage=1557]", "cobweb")
        c.dig()
        c.result("sword reserve blocks linked break", 1, tool="diamond_sword",
                 ore="cobweb", damage=1559)
        c.dig((8, 100, 8))
        c.wait(.45)
        c.verify("if block 8 100 8 cobweb if block 9 100 8 cobweb "
                 "if items entity @s weapon.mainhand diamond_sword[minecraft:damage=1559]")
        print("PASS sword reserve blocks next manual swing at two durability", flush=True)

        c.cmd("vm admin pickaxes diamond", "vm pickaxes all")
        harvest(c, "iron_pickaxe", "coal_ore", 1, "personal all cannot lift diamond-only rule")
        harvest(c, "diamond_pickaxe", "coal_ore", 3, "diamond pickaxe allowed")
        c.cmd("vm admin axes copper,iron,diamond", "vm axes iron,netherite")
        harvest(c, "iron_axe", "oak_log", 3, "intersection allows iron")
        harvest(c, "copper_axe", "oak_log", 1, "personal list excludes copper")
        harvest(c, "netherite_axe", "oak_log", 1, "server list excludes netherite")
        c.cmd("vm axes all")
        harvest(c, "copper_axe", "oak_log", 3, "player restores server-approved copper")
        c.cmd("vm axes off")
        harvest(c, "iron_axe", "oak_log", 1, "player disables all axes")
        c.cmd("vm axes iron", "vm admin shovels off")
        harvest(c, "diamond_shovel", "dirt", 1, "server disables all shovels")
        reload_unchanged(c)
        harvest(c, "iron_axe", "oak_log", 3, "allowed material survives reload")
        harvest(c, "copper_axe", "oak_log", 1, "personal restriction survives reload")
        harvest(c, "diamond_shovel", "dirt", 1, "server restriction survives reload")

        c.cmd("vm admin axes all", "vm axes all", "vm admin enchant on")
        harvest(c, "diamond_axe", "oak_log", 1, "unenchanted axe blocked")
        harvest(c, "diamond_axe", "oak_log", 3, "enchanted axe allowed", enchanted=True)
    finally:
        c.cmd("vm admin reset", "vm reset", "attribute @s minecraft:block_break_speed base set 1",
              "fill 5 100 7 12 101 11 air")
        c.verify("")


if __name__ == "__main__":
    props = (BUILD / "fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Requires the offline loopback fixture and --disposable")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        check(player)
