"""Private, visible-only preview checks for the disposable Java 779 fixture."""
from pathlib import Path
import runpy
import struct
import sys

tests = Path(__file__).resolve().parent
fixture = tests.parent / "build/fixture"
messages = runpy.run_path(str(tests / "messages.py"))
api = messages["api"]
expect = messages["expect"]


class Viewer(api["Client"]):
    def __init__(self, *args):
        super().__init__(*args)
        self.markers = []

    def handle(self, packet, body):
        if self.state == "play" and packet == 49:  # level_particles, no particle options
            _, start = api["read_vint"](body)
            if len(body) == start + 52 and body[-2:] == b"\x02\x00":
                x, y, z = struct.unpack_from(">ddd", body, start + 2)
                if 5 < x < 12 and 99 < y < 103 and 5 < z < 11:
                    self.markers.append((x, y, z))
        super().handle(packet, body)


def check(c, peer):
    c.setup()
    c.cmd("vm admin reset", "vm reset", "vm admin preview on", "vm preview off",
          "vm limit 8", "tp VeinPeer 10.5 100 5.5 0 20")
    c.verify("")
    c.fixture()
    c.cmd("item replace entity @s weapon.mainhand with diamond_pickaxe[minecraft:damage=7]",
          "fill 7 100 9 9 100 9 diamond_ore")
    c.verify("if block 8 100 9 diamond_ore")
    c.markers.clear()
    peer.wait(.2)
    peer.markers.clear()
    try:
        expect(c, "vm preview", "Vein Preview | Visible Blocks: 3")
        c.wait(.2)
        assert sorted(int(x) for x, _, _ in c.markers) == [7, 8, 9], c.markers
        assert all(100 < y < 101 and 7.9 < z < 8 for x, y, z in c.markers), c.markers
        c.markers.clear()
        expect(c, "vm preview", "Please wait before previewing again.")
        assert not c.markers
        print("PASS manual preview, cooldown and hidden second layer excluded", flush=True)

        # The fixture's default preview cooldown is 30 ticks.
        c.cmd("setblock 8 100 7 stone")
        c.wait(1.8)
        expect(c, "veinminer preview", "Aim at an exposed, eligible block with a suitable tool.")
        assert not c.markers
        c.cmd("setblock 8 100 7 air", "vm limit 2")
        c.sneak(True)
        c.wait(1.8)
        c.send(46)  # punch with auto preview off
        c.wait(.2)
        assert not c.markers
        c.cmd("vm preview on")
        c.verify("")
        c.send(46)
        c.wait(3, lambda: len(c.markers) >= 2, "sneaking swing preview")
        c.wait(.2)
        assert len(c.markers) == 2 and all(7.9 < z < 8 for _, _, z in c.markers), c.markers
        peer.wait(.25)
        assert not peer.markers, peer.markers
        c.verify(" ".join(f"if block {x} 100 {z} diamond_ore" for z in (8, 9) for x in (7, 8, 9)),
                 "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=7]")
        print("PASS occlusion, opt-in swing, personal cap, private markers and no wear or edits", flush=True)

        c.markers.clear()
        c.cmd("vm admin preview off")
        c.wait(1.8)
        expect(c, "vm preview", "Vein previews are disabled.")
        c.send(46)
        c.wait(.25)
        assert not c.markers
        print("PASS disabled server preview blocks manual and automatic effects", flush=True)
    finally:
        c.sneak(False)
        c.cmd("vm admin preview on", "vm preview off", "vm admin reset", "vm reset",
              "fill 7 100 7 9 100 9 air")
        c.verify("")


if __name__ == "__main__":
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset((fixture / "server.properties").read_text().splitlines()):
        raise SystemExit("Only use on the isolated fixture")
    with api["closing"](Viewer(25579)) as player, api["closing"](Viewer(25579, "VeinPeer")) as peer:
        player.join()
        peer.join()
        check(player, peer)
