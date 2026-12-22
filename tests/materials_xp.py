"""Exercise Mending and material menus on the isolated Java 779 fixture."""
from pathlib import Path
import runpy
import sys

tests = Path(__file__).resolve().parent
api = runpy.run_path(str(tests / "client.py"))
ui = runpy.run_path(str(tests / "chest.py"))
features = runpy.run_path(str(tests / "features.py"))


def walls(c, material):
    # Ordinary orbs can roll off the small platform and fall out of reach.
    c.cmd(*(f"fill {box} {material}" for box in (
        "4 99 3 4 103 12", "13 99 3 13 103 12", "5 99 3 12 103 3", "5 99 12 12 103 12")))
    c.verify("")


def diamond_mending(c, instant_xp):
    walls(c, "barrier")
    try:
        diamond_cases(c, instant_xp)
    finally:
        walls(c, "air")


def diamond_cases(c, instant_xp):
    for speed in ("on", "off"):
        c.cmd("vm admin instant " + speed)
        for damage in (100, 0):
            c.cmd("experience set @s 0 levels", "experience set @s 0 points")
            c.fixture(f'diamond_pickaxe[minecraft:damage={damage},minecraft:enchantments={{"minecraft:mending":1}}]')
            c.cmd("fill 7 100 8 9 100 8 air", "fill 7 100 9 9 100 9 diamond_ore")
            c.verify("if block 7 100 9 diamond_ore")
            c.dig((7, 100, 9))
            c.wait(.75)
            c.verify("if block 7 100 9 air if block 8 100 9 air if block 9 100 9 air")
            if not instant_xp:
                # Walk to bounced orbs only in the ordinary pickup cases.
                # Separate, bouncing orbs may each need a pickup interval.
                for _ in range(12):
                    c.cmd("execute at @e[type=experience_orb,distance=..10,sort=nearest,limit=1] run tp @s ~ 100 ~")
                    c.wait(.55)
                c.cmd("tp @s 8.5 100 5.5 0 20")
                c.wait(.3)
            c.verify("unless entity @e[type=experience_orb,distance=..10]")
            if damage:
                # Each of three diamonds gives 3..7 XP, each point repairs 2.
                c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage~{durability:{min:1476,max:1500}}]",
                         "if entity @s[level=0]")
            else:
                c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage~{durability:{min:1561}}]",
                         "if entity @s[level=1..2]")
            with features["screen"](c, "vm stats last", "Statistics") as menu:
                counts = features["totals"](menu)
                assert counts[:4] == [1, 3, 3, 2] and 9 <= counts[4] <= 21 and counts[5] == 3, counts
            print(f"PASS Mending and pre-repair statistics, instant={speed}, instant_xp={instant_xp}, starting damage={damage}", flush=True)


def early_repair(c):
    # Force a real orb pickup before the second block, while the server
    # still has the original tool snapshot. Only the orb moves.
    c.cmd("vm admin instant off", "vm admin interval 20")
    c.fixture('diamond_pickaxe[minecraft:damage=100,minecraft:enchantments={"minecraft:mending":1}]')
    c.dig()
    c.wait(.15)
    c.verify("if block 7 100 8 air if entity @e[type=experience_orb,distance=..10]")
    c.cmd("tp @e[type=experience_orb,distance=..10] @s")
    c.wait(.4)
    c.verify("if block 8 100 8 diamond_ore if block 9 100 8 diamond_ore",
             "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage~{durability:{min:1462}}]")
    c.wait(2)
    c.verify("if block 8 100 8 air if block 9 100 8 air")
    c.cmd("vm admin interval 2")
    print("PASS ordinary Mending repaired the pick before both paced secondary breaks", flush=True)


def exact_xp(c):
    # Each sculk block awards exactly one XP. Compare the change in XpTotal
    # because resetting levels and progress does not necessarily reset it.
    def row():
        c.fixture("diamond_hoe", "sculk")
        # Keep the player out of natural pickup range during the checks.
        c.cmd("fill 7 100 8 9 100 8 air", "fill 7 100 9 9 100 9 sculk",
              "execute store result score before vmxp run data get entity @s XpTotal")
        c.verify("if block 7 100 9 sculk")

    c.cmd("vm admin instant on", "scoreboard objectives add vmxp dummy")
    row()
    c.cmd("summon minecraft:experience_orb 11.5 100 10.5 {Value:19s,Count:1}")
    other = "@e[type=experience_orb,distance=..10,nbt={Value:19s}]"
    c.verify("if entity " + other)
    c.dig((7, 100, 9))
    c.wait(.3)
    c.verify("if block 7 100 9 air if block 8 100 9 air if block 9 100 9 air",
             "if entity " + other)
    c.cmd("execute store result score earned vmxp run data get entity @s XpTotal",
          "scoreboard players operation earned vmxp -= before vmxp",
          "kill " + other)
    c.verify("if score earned vmxp matches 3", "unless entity @e[type=experience_orb,distance=..10]")
    with features["screen"](c, "vm stats last", "Statistics") as menu:
        assert features["totals"](menu) == [1, 3, 3, 2, 3, 3]
    print("PASS exactly three XP for three sculk, no extra orbs and unrelated XP left alone", flush=True)

    row()
    c.cmd("fill 8 100 9 9 100 9 air")
    c.verify("if block 8 100 9 air")
    c.dig((7, 100, 9))
    c.wait(.15)
    c.cmd("execute store result score after vmxp run data get entity @s XpTotal")
    c.verify("if block 7 100 9 air if entity @e[type=experience_orb,distance=..10,nbt={Value:1s}]",
             "if score after vmxp = before vmxp")
    print("PASS a lone eligible block still drops its ordinary XP orb", flush=True)

    c.cmd("vm mode off")
    row()
    c.dig((7, 100, 9))
    c.wait(.15)
    c.verify("if block 7 100 9 air if block 8 100 9 sculk if block 9 100 9 sculk",
             "if entity @e[type=experience_orb,distance=..10,nbt={Value:1s}]")
    c.cmd("execute store result score after vmxp run data get entity @s XpTotal")
    c.verify("if score after vmxp = before vmxp")
    print("PASS mode Off keeps the direct harvest's normal orb", flush=True)

    c.cmd("vm mode always", "vm admin instant_xp off")
    row()
    c.dig((7, 100, 9))
    c.wait(.3)
    c.cmd("execute store result score after vmxp run data get entity @s XpTotal")
    c.verify("if block 7 100 9 air if block 8 100 9 air if block 9 100 9 air",
             "if entity @e[type=experience_orb,distance=..10,nbt={Value:1s}]",
             "if score after vmxp = before vmxp")
    print("PASS switching instant_xp off restores ordinary orbs for a vein", flush=True)


def mending(c):
    c.setup()
    c.cmd("vm admin reset", "vm reset", "vm mode always",
          "attribute @s minecraft:block_break_speed base set 1024")
    c.sneak(False)
    try:
        diamond_mending(c, False)
        early_repair(c)
        c.cmd("vm admin instant_xp on")
        diamond_mending(c, True)
        exact_xp(c)
    finally:
        c.cmd("vm reset", "vm admin reset", "scoreboard objectives remove vmxp")
        c.verify("")


def menus(c):
    menu = ui["_Screen"](c)
    c.handle = menu.handle
    personal, admin = "Your Tools", "Server Tools"
    try:
        c.cmd("vm admin tools")
        menu.expect(admin)
        menu.check(10, "Pickaxes - All")
        menu.click(10, "Pickaxes")
        menu.check(4, "Pickaxes")
        menu.click(34, "Pickaxes")
        menu.check(10, "Wooden - OFF")
        menu.click(21, "Pickaxes")
        menu.check(21, "Diamond - ON")
        menu.click(36, admin)
        menu.check(10, "Pickaxes - Custom")
        menu.click(36, "Server Settings")
        menu.click(36, "VeinMiner")
        menu.click(22, personal)
        menu.click(10, "Pickaxes")
        menu.check(10, "Wooden - Locked")
        menu.unchanged(10)
        menu.check(21, "Diamond - ON")
        menu.click(21, "Pickaxes")
        menu.check(21, "Diamond - OFF")
        menu.click(28, "Pickaxes")
        menu.check(10, "Wooden - Locked")
        menu.check(21, "Diamond - ON")
        menu.click(36, personal)
        menu.click(36, "VeinMiner")
        c.send(19, ui["_vint"](menu.window))
        c.wait(.25)
        assert ui["suggestions"](c, "/vm pickaxes d") == {"/vm pickaxes diamond"}
        assert not ui["suggestions"](c, "/vm pickaxes i")
        assert ui["suggestions"](c, "/vm admin axes iron,d") == {"/vm admin axes iron,diamond"}
        c.cmd("vm admin pickaxes diamond,diamond", "vm admin pickaxes tin")
        c.wait(.3)
        assert not ui["suggestions"](c, "/vm pickaxes i")
        print("PASS material selectors, server locks, personal restrictions, invalid edits and completions", flush=True)
    finally:
        c.handle = menu.forward
        c.cmd("vm reset", "vm admin reset")
        c.verify("")


def config_materials(c):
    advanced = runpy.run_path(str(tests / "advanced.py"))
    original = advanced["config"].read_text(encoding="utf-8")

    def expect_delivery(value):
        c.messages.clear()
        c.cmd("vm admin status")
        label = f"Instant XP: {value}"
        c.wait(2, lambda: any(label in message for message in c.chat), "XP delivery setting")

    try:
        rules = 'axes = "copper,iron,diamond"\npickaxes = "diamond"\nswords = "off"\ninstant_xp = true\n'
        advanced["reload_config"](c, rules, 32)
        expect_delivery("ON")
        c.cmd("vm admin instant_xp off")
        c.verify("")
        advanced["reload_config"](c, rules, 32)
        expect_delivery("OFF")
        c.cmd("vm admin reset")
        c.verify("")
        expect_delivery("ON")
        print("PASS file sets Instant XP, command survives reload and reset restores file", flush=True)
        assert ui["suggestions"](c, "/vm axes ") == {
            "/vm axes " + x for x in ("off", "all", "copper", "iron", "diamond")
        }
        assert ui["suggestions"](c, "/vm pickaxes ") == {
            "/vm pickaxes " + x for x in ("off", "all", "diamond")
        }
        print("PASS live multi-material file and diamond-only player options", flush=True)
        advanced["reload_config"](c, 'axes = "tin"\n', 32)
        assert ui["suggestions"](c, "/vm axes i") == {"/vm axes iron"}
        assert not ui["suggestions"](c, "/vm axes w")
        print("PASS invalid material file retained previous restrictions", flush=True)
    finally:
        advanced["reload_config"](c, original, 32)
        c.cmd("vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    props = (tests.parent / "build/fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Only use on the isolated test fixture")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        mending(player)
        menus(player)
        config_materials(player)
