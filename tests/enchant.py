"""Turning the requirement off hides the enchantment everywhere. On brings it back."""
from pathlib import Path
import runpy
import struct
import sys

BUILD = Path(__file__).resolve().parent.parent / "build"
api = runpy.run_path(str(Path(__file__).with_name("client.py")))
vint = api["vint"]
MINER = '"veinminer:vein_miner"'
LEVELS = f'components."minecraft:enchantments".{MINER}'
STORED = f'components."minecraft:stored_enchantments".{MINER}'
MARK = 'components."minecraft:custom_data"."veinminer:hidden"'
CELL = 'components."minecraft:container"[{slot:4}].item.'
CHEST = (8, 100, 8)
TOOL = f"diamond_pickaxe[enchantments={{{MINER}:1}}]"


class Player(api["Client"]):
    window = None

    def handle(self, packet, body):
        super().handle(packet, body)
        if self.state == "play" and packet == 61:  # open_screen
            self.window = api["read_vint"](body)[0]

    def use(self, pos=CHEST):
        x, y, z = pos
        self.seq += 1
        self.window = None
        packed = ((x & 0x3ffffff) << 38) | ((z & 0x3ffffff) << 12) | (y & 4095)
        self.send(66, vint(0) + struct.pack(">Q", packed) + vint(2) + struct.pack(">fffBB", .5, .5, 0., 0, 0) + vint(self.seq))
        self.send(13)
        self.wait(4, lambda: self.window is not None, "container opened")
        self.wait(.2)

    def shut(self):
        self.send(19, vint(self.window))
        self.send(13)
        ticks(self, 28)

    def slot(self, n):
        self.send(54, struct.pack(">h", n))
        self.send(13)
        self.wait(.2)


def shown(path, field=LEVELS):
    return [f"if data {path}.{field}", f"unless data {path}.{MARK}"]


def hidden(path, field=LEVELS):
    return [f"unless data {path}.{field}", f"if data {path}.{MARK}"]


def bag(slot, name="@s"):
    return f"entity {name} Inventory[{{Slot:{slot}b}}]"


def ticks(c, count):
    """Wait in server ticks, so a slow PC only makes the test slower."""
    c.cmd("scoreboard objectives add vmclock dummy",
          "execute store result score start vmclock run time query gametime")
    for _ in range(200):
        c.wait(.1)
        c.messages.clear()
        c.cmd("execute store result score now vmclock run time query gametime",
              "scoreboard players operation now vmclock -= start vmclock",
              f'execute if score now vmclock matches {count}.. run tellraw @s "VM_TICKS"')
        c.wait(.1)
        if any("VM_TICKS" in msg for msg in c.chat):
            c.chat.clear()
            return
    raise AssertionError("server ticks stalled")


def switch(c, state):
    c.cmd("vm admin enchant " + state)
    ticks(c, 32)


def exact(c, kept):
    """Compare whole components, so a lost or changed one fails."""
    data = '"other:key":5'
    levels = '"minecraft:unbreaking":3'
    if kept:
        levels += f",{MINER}:1"
    else:
        data += ',"veinminer:hidden":{enchantments:1}'
    c.verify(f"if items entity @s hotbar.0 diamond_pickaxe[damage=7,enchantments={{{levels}}},custom_data={{{data}}}]")


def check(c):
    c.setup()
    x, y, z = CHEST
    box = f"block {x} {y} {z} Items[{{Slot:%db}}]"
    try:
        c.cmd("vm admin reset", "vm reset", "vm mode always", "clear @s", "clear VeinPeer")
        switch(c, "on")
        c.cmd(f'item replace entity @s hotbar.0 with diamond_pickaxe[damage=7,enchantments={{"minecraft:unbreaking":3,{MINER}:1}},custom_data={{"other:key":5}}]',
              'item replace entity @s hotbar.1 with diamond_pickaxe[enchantments={"minecraft:unbreaking":2}]',
              f"item replace entity @s weapon.offhand with {TOOL}",
              f"item replace entity @s inventory.5 with enchanted_book[stored_enchantments={{{MINER}:1}}]",
              f'item replace entity @s inventory.26 with shulker_box[container=[{{slot:4,item:{{id:"minecraft:iron_axe",count:1,components:{{"minecraft:enchantments":{{{MINER}:1}}}}}}}}]]',
              f"item replace entity @s enderchest.3 with {TOOL}")
        c.wait(.4)
        exact(c, True)
        plain = 'if items entity @s hotbar.1 diamond_pickaxe[enchantments={"minecraft:unbreaking":2}]'
        c.verify(plain, *shown(bag(14), STORED), *shown(bag(35), CELL + LEVELS), "if data entity @s equipment.offhand." + LEVELS)
        for _ in range(2):
            switch(c, "off")
            exact(c, False)
            c.verify(plain, *hidden(bag(14), STORED), *hidden("entity @s equipment.offhand"),
                     f"unless data {bag(35)}.{CELL}{LEVELS}", f"if data {bag(35)}.{CELL}{MARK}",
                     "if items entity @s inventory.5 enchanted_book")
            switch(c, "on")
            exact(c, True)
            c.verify(plain, *shown(bag(14), STORED), *shown("entity @s equipment.offhand"), *shown(bag(35), CELL + LEVELS))
        print("PASS inventory, offhand, book and shulker restored exactly, twice", flush=True)

        # Stored items change once a player has them. The container itself is left alone.
        full = "if data " + box % 26 + "." + LEVELS
        take = f"item replace entity @s hotbar.5 from block {x} {y} {z} container.13"
        c.cmd(f"setblock {x} {y} {z} chest")
        for slot in range(27):
            c.cmd(f"item replace block {x} {y} {z} container.{slot} with {TOOL}")
            if slot % 6 == 5:
                c.wait(.15)
        c.wait(.4)
        switch(c, "off")
        c.use()
        c.cmd(take)
        c.shut()
        c.verify(*hidden(bag(5)), full)
        c.cmd(f"item replace block {x} {y} {z} container.13 from entity @s hotbar.5", "item replace entity @s hotbar.5 with air")
        c.wait(.2)
        switch(c, "on")
        c.verify(*hidden(box % 13))
        c.use()
        c.cmd(take)
        c.shut()
        c.verify(*shown(bag(5)), full)
        # Switch while the chest is open, then close it.
        c.use()
        switch(c, "off")
        c.shut()
        c.verify(*hidden(bag(5)))
        c.cmd(f"setblock {x} {y} {z} ender_chest")
        c.wait(.3)
        c.use()
        c.cmd("item replace entity @s hotbar.5 from entity @s enderchest.3")
        c.shut()
        c.verify(*hidden(bag(5)))
        switch(c, "on")
        c.verify(*shown(bag(5)))
        print("PASS items from a full chest and an ender chest change once taken out", flush=True)

        switch(c, "off")
        c.cmd(f"setblock {x} {y} {z} air", "clear @s",
              f'summon item 8.5 100 5.5 {{Item:{{id:"minecraft:diamond_pickaxe",count:1,components:{{"minecraft:enchantments":{{{MINER}:1}}}}}}}}')
        c.wait(2)
        c.verify(*hidden(bag(0)))
        print("PASS a picked up tool changes", flush=True)

        c.cmd("plugin reload veinminer")
        c.wait(3)
        c.verify(*hidden(bag(0)))
        c.cmd("vm mode always")
        c.fixture()
        c.dig()
        c.result("requirement off, plain tool", 3)
        c.cmd("clear @s", f"item replace entity @s hotbar.0 with {TOOL}", f"item replace entity @s hotbar.2 with {TOOL}")
        c.wait(.3)
        c.slot(2)
        c.verify(*hidden("entity @s SelectedItem"))
        c.slot(0)
        c.verify(*hidden("entity @s SelectedItem"))
        switch(c, "on")
        c.verify(*(shown(bag(0)) + shown(bag(2))))
        c.cmd("fill 7 100 8 9 100 8 diamond_ore")
        c.wait(.3)
        c.dig()
        c.result("restored tool starts a vein", 3)
        print("PASS reload, hotbar change and a restored tool that mines", flush=True)

        # Someone who was away catches up when they return.
        with api["closing"](Player(25579, "VeinPeer")) as peer:
            peer.join()
            c.cmd(f"item replace entity VeinPeer inventory.20 with {TOOL}")
            c.wait(.4)
            c.verify(*shown(bag(29, "VeinPeer")))
        c.wait(.6)
        switch(c, "off")
        for state, expected in (("on", hidden), (None, shown)):
            with api["closing"](Player(25579, "VeinPeer")) as peer:
                peer.join()
                c.wait(1.8)
                c.verify(*expected(bag(29, "VeinPeer")))
            c.wait(.6)
            if state:
                switch(c, state)
        with api["closing"](Player(25579, "VeinPeer")) as peer:
            peer.join()
            c.wait(.5)
            switch(c, "off")
            c.verify(*hidden(bag(29, "VeinPeer")))
            switch(c, "on")
            c.verify(*shown(bag(29, "VeinPeer")))
            c.cmd("clear VeinPeer")
            c.wait(.2)
        print("PASS other online players and players who were away", flush=True)
    finally:
        c.cmd("clear @s", f"setblock {x} {y} {z} air", "vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    props = (BUILD / "fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Requires the offline loopback fixture and --disposable")
    with api["closing"](Player(25579)) as player:
        player.join()
        check(player)
