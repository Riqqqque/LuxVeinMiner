"""Protocol 779 integration checks for VeinMiner on a disposable Calcite server.

Use a fresh, offline, loopback-only flat world with spawn-protection=0. The
fixture player VeinProbe must be an op. Never enable that setup for real users.
Only run in an isolated world. The suite builds a platform, gives tools,
sets a mining-speed attribute for the later cases and clears nearby drops.
"""
import argparse
import runpy
from pathlib import Path
import hashlib
import re
import select
import socket
import struct
import time
import uuid
import zlib
from collections import deque
from contextlib import closing

Reader = runpy.run_path(str(Path(__file__).with_name("chest.py")))["_Reader"]


def chat_runs(packet):
    """Read Calcite literal chat components without losing colors at field boundaries."""
    # Vanilla command translations can include hover data for entities and items.
    if b"\x08\x00\x09translate" in packet:
        return []
    def runs(node, color=None):
        if isinstance(node, str):
            yield node, color
            return
        color = node.get("color", color)
        if node.get("text"):
            yield node["text"], color
        for child in node.get("extra", []):
            yield from runs(child, color)

    return list(runs(Reader(packet).tag()))


def vint(value):
    data = bytearray()
    while value >= 128:
        data.append(value & 127 | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def read_vint(buf, offset=0):
    n = 0
    for shift in range(0, 35, 7):
        if offset >= len(buf):
            return None
        b = buf[offset]
        offset += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, offset
    raise ValueError("invalid packet length")


def string(s):
    b = s.encode()
    return vint(len(b)) + b


def block(pos, material):
    x, y, z = pos
    return f"if block {x} {y} {z} minecraft:{material}"


class Client:
    # IDs and field order from Calcite src/protocol/{ids,login,play}.calx.
    def __init__(self, port, name="VeinProbe", locale="en_us"):
        self.locale = locale
        self.name = name
        self.port = port
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = bytearray()
        self.compression = -1
        self.pending = -1
        self.state = "login"
        self.seq = 0
        self.received_chunks = False
        self.loc = None
        self.alerts = 0
        self.messages = deque(maxlen=40)
        self.marker = 0

    def close(self):
        self.sock.close()

    @property
    def chat(self):
        return ["".join(text for text, _ in chat_runs(packet)) for packet in self.messages]

    def send(self, packet, body=b""):
        data = vint(packet) + body
        if self.compression >= 0:
            if len(data) >= self.compression:
                data = vint(len(data)) + zlib.compress(data)
            else:
                data = b"\0" + data
        self.sock.sendall(vint(len(data)) + data)

    def join(self):
        self.send(0, vint(779) + string("localhost") + struct.pack(">HB", self.port, 2))
        player = uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + self.name).encode()).digest(), version=3)
        self.send(0, string(self.name) + player.bytes)
        self.wait(30, lambda: self.loc is not None and self.received_chunks, "spawn and chunk batch")
        self.send(44)  # player_loaded
        self.wait(.35)

    def receive(self):
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError(f"server closed in {self.state}")
        self.buf.extend(data)
        while True:
            header = read_vint(self.buf)
            if header is None:
                return
            size, i = header
            if not 0 < size <= 2**21:
                raise ValueError(f"invalid frame size {size}")
            if len(self.buf) < i + size:
                return
            payload = bytes(self.buf[i:i+size])
            del self.buf[:i+size]
            if self.compression >= 0:
                n, i = read_vint(payload)
                payload = payload[i:]
                if n:
                    if n > 8 << 20:
                        raise ValueError(f"invalid inflated size {n}")
                    stream = zlib.decompressobj()
                    payload = stream.decompress(payload, n+1)
                    if len(payload) != n or not stream.eof:
                        raise ValueError("truncated packet")
            packet, i = read_vint(payload)
            self.handle(packet, payload[i:])

    def handle(self, packet, body):
        if packet == {"login": 0, "config": 2, "play": 33}[self.state]:
            raise ConnectionError(f"disconnected during {self.state}: {body[:240]!r}")
        if self.state == "login":
            if packet == 1:
                raise RuntimeError("Use an isolated offline loopback test server")
            if packet == 3:
                self.pending = read_vint(body)[0]
            if packet == 2:
                self.send(3)
                if body[-1] & 2:
                    self.compression = self.pending
                self.state = "config"
                self.send(0, string(self.locale) + bytes([3, 0, 1, 127, 1, 0, 0, 0]))
            return
        if self.state == "config":
            if packet == 15:
                self.send(7, vint(1) + string("minecraft") + string("core") + string("26.4.1"))
            elif packet == 3:
                self.send(3)
                self.state = "play"
            elif packet in (4, 5):
                self.send(packet, body)
            return
        if packet == 74:
            tid, i = read_vint(body)
            self.loc = struct.unpack_from(">ddd", body, i)
            self.send(0, vint(tid) + body[i:i+24] + body[i+48:i+56])
        elif packet == 12:
            self.received_chunks = True
            self.send(11, struct.pack(">f", 10.0))
        elif packet in (46, 63):
            self.send(28 if packet == 46 else 45, body)
        elif packet in (90, 125):
            self.messages.append(body)
        elif packet == 120 and struct.pack(">ff", .65, 1.3) in body:
            self.alerts += 1

    def wait(self, seconds, check=None, description=""):
        end = time.monotonic() + seconds
        while (remaining := end-time.monotonic()) > 0:
            if check and check():
                return
            if select.select([self.sock], [], [], remaining)[0]:
                self.receive()
        if check and not check():
            tail = [re.sub(rb"[\x00-\x1f]", b" ", p[:300]) for p in list(self.messages)[-8:]]
            raise AssertionError(f"{description} at {self.loc}, recent messages {tail!r}")

    def cmd(self, *commands):
        for c in commands:
            self.send(7, string(c))

    def verify(self, *conditions):
        # Unique success markers make failed conditions distinct from any
        # earlier message. Check only server-sent system text, no log scraping.
        for condition in conditions:
            self.marker += 1
            expected = f"VM_OK_{self.marker}_END"
            prefix = "execute " + condition + " run " if condition else ""
            self.cmd(prefix + f'tellraw @s "{expected}"')
            marker = b"\x08" + struct.pack(">H", len(expected)) + expected.encode() + b"\x00"
            self.wait(3, lambda: marker in self.messages, condition or "fixture op")

    def dig(self, pos=(7, 100, 8), finish=False):
        x, y, z = pos
        self.seq += 1
        packed = ((x & 0x3ffffff) << 38) | ((z & 0x3ffffff) << 12) | (y & 4095)
        self.send(41, vint(3 if finish else 0) + struct.pack(">QB", packed, 2) + vint(self.seq))
        self.send(13)

    def sneak(self, enabled):
        self.send(43, bytes([32 if enabled else 0]))
        self.send(13)
        self.wait(.15)

    def setup(self):
        self.verify("")
        self.cmd("gamemode survival @s", "tp @s 8.5 100 5.5 0 20")
        self.wait(6, lambda: self.loc == (8.5, 100.0, 5.5), "platform teleport")
        self.cmd("fill 5 99 4 12 99 11 stone", "fill 5 100 4 12 102 11 air")
        self.wait(.3)
        self.cmd("tp @s 8.5 100 5.5 0 20")
        self.wait(.3)
        self.send(31, struct.pack(">dddffB", 8.5, 100., 5.5, 0., 20., 1))
        self.verify("if entity @s[gamemode=survival] if block 8 99 5 stone")

    def fixture(self, tool="diamond_pickaxe", ore="diamond_ore"):
        self.cmd("kill @e[type=item,distance=..8]", "kill @e[type=experience_orb,distance=..8]",
                 "fill 5 100 7 12 101 11 air", f"item replace entity @s weapon.mainhand with minecraft:{tool}",
                 f"fill 7 100 8 9 100 8 minecraft:{ore}")
        self.verify(f"if block 7 100 8 {ore} if block 8 100 8 {ore} if block 9 100 8 {ore}")
        self.wait(.15)

    def result(self, label, mined, *, damage=None, tool="diamond_pickaxe", origin=7, ore="diamond_ore", extra=()):
        self.wait(1.2)
        cells = [block((x, 100, 8), "air" if x < origin + mined else ore) for x in range(origin, origin+3)]
        self.verify(" ".join(cells), *extra)
        if damage is None:
            damage = mined
        self.verify(f"if items entity @s weapon.mainhand minecraft:{tool}[minecraft:damage={damage}]")
        print(f"PASS {label} ({mined} mined, wear {damage})", flush=True)

def exercise(c, veto, race, check_saved, interruptions):
    c.setup()
    if check_saved:
        c.cmd("vm admin status")
        c.wait(.3)
        assert any("Player Block Cap: 12 | Extended Cap: 32" in m for m in c.chat)
        print("PASS saved owner change across restart")
        c.cmd("vm admin reset")
        c.sneak(False)
        c.cmd("attribute @s minecraft:block_break_speed base set 1024")
        c.fixture()
        c.dig()
        c.result("saved always and limit after reconnect", 2)
    c.cmd("vm reset", "attribute @s minecraft:block_break_speed base set 1")
    c.sneak(False)
    c.fixture()
    # Real timed first harvest. The following tests use the same survival mode
    # and block-break action with the speed attribute used in Calcite's quarry.
    c.dig()
    c.wait(1.0)
    c.dig(finish=True)
    c.result("ordinary mining while standing", 1)
    c.cmd("attribute @s minecraft:block_break_speed base set 1024")
    c.sneak(True)
    c.fixture()
    c.cmd("setblock 8 100 8 deepslate_diamond_ore", "setblock 8 100 9 gold_ore",
          "setblock 10 100 9 diamond_ore")
    c.verify("if block 8 100 8 deepslate_diamond_ore if block 10 100 9 diamond_ore")
    c.dig()
    c.result("sneak, mixed family and diagonal, gold untouched", 4,
             extra=["if block 8 100 9 gold_ore if block 10 100 9 air",
                    'if entity @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}]'])
    c.cmd("vm mode off")
    c.fixture()
    c.dig()
    c.result("off while sneaking", 1)
    c.sneak(False)
    c.cmd("vm mode always", "vm limit 2")
    c.fixture()
    c.dig()
    c.result("always and inclusive two-block limit", 2)
    c.cmd("vm limit 16", "vm reserve 3")
    c.fixture("iron_pickaxe[minecraft:damage=245]")
    c.dig()
    c.result("three durability points reserved", 2, tool="iron_pickaxe", damage=247)
    c.cmd("vm reserve 1")
    c.fixture('diamond_pickaxe[minecraft:enchantments={"minecraft:silk_touch":1}]')
    c.dig()
    c.result("silk touch", 3, extra=[
        'if entity @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond_ore"}}]',
        'unless entity @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}]',
        "unless entity @e[type=experience_orb,distance=..8]"])
    c.fixture()
    c.cmd("fill 7 100 8 9 100 8 air", "fill 8 99 5 8 99 6 diamond_ore")
    c.verify("if block 8 99 5 diamond_ore if block 8 99 6 diamond_ore")
    c.dig((8, 99, 6))
    c.wait(1.2)
    c.verify("if block 8 99 5 diamond_ore if block 8 99 6 air",
             "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=1]")
    print("PASS underfoot", flush=True)
    c.cmd("fill 8 99 5 8 99 6 stone")
    if interruptions:
        c.cmd("vm admin instant off")
        interrupt_chains(c)
        c.cmd("vm admin instant on")
    if veto:
        c.fixture()
        c.cmd("fill 7 100 8 8 100 8 air", "fill 9 100 8 11 100 8 diamond_ore")
        c.cmd("setblock 9 101 8 diamond_ore")
        c.verify("if block 10 100 8 diamond_ore if block 11 100 8 diamond_ore")
        c.messages.clear()
        c.dig((9, 100, 8))
        c.wait(2, lambda: "VeinMiner | Blocks Mined: 2 | Break Denied" in c.chat, "vetoed branch")
        c.verify("if block 9 100 8 air if block 9 101 8 air "
                 "if block 10 100 8 diamond_ore if block 11 100 8 diamond_ore",
                 "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=2]")
        print("PASS protected parent blocks its descendant while the independent sibling mines", flush=True)
    if race:
        race_clients(c)
    rewards(c)
    chunk_edge(c)
    chest = runpy.run_path(str(Path(__file__).with_name("chest.py")))
    chest["check_chests"](c)
    chest["check_named_commands"](c)
    c.cmd("vm mode always", "vm limit 2")
    c.verify("")


def rewards(c):
    c.cmd("vm mode always", "vm limit 16", "scoreboard objectives add vmloot dummy")
    for label, pick in [
        ("plain", "diamond_pickaxe"),
        ("Fortune III", 'diamond_pickaxe[minecraft:enchantments={"minecraft:fortune":3}]'),
        ("Unbreaking III", 'diamond_pickaxe[minecraft:enchantments={"minecraft:unbreaking":3}]')
    ]:
        c.cmd("experience set @s 0 levels", "experience set @s 0 points")
        c.fixture(pick)
        c.dig()
        c.wait(1.55)
        c.verify("if block 7 100 8 air if block 8 100 8 air if block 9 100 8 air",
                 "if entity @s[level=1..2]")
        c.cmd("scoreboard players set total vmloot 0",
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] store result score @s vmloot run data get entity @s Item.count',
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] run scoreboard players operation total vmloot += @s vmloot')
        c.verify("if score total vmloot matches " + ("3..12" if label == "Fortune III" else "3"))
        if label == "Unbreaking III":
            c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage~{durability:{min:1558}}]")
        else:
            c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=3]")
        print(f"PASS {label} reward bounds, XP and wear", flush=True)
    c.cmd("scoreboard objectives remove vmloot")


def chunk_edge(c):
    c.cmd("fill 13 99 4 18 99 9 stone", "tp @s 15.5 100 5.5 0 20",
          "item replace entity @s weapon.mainhand with diamond_pickaxe",
          "fill 15 100 8 17 100 8 diamond_ore")
    c.wait(.5)
    c.dig((15, 100, 8))
    c.wait(.9)
    c.verify("if block 15 100 8 air if block 16 100 8 air if block 17 100 8 air",
             "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=3]")
    print("PASS connected vein across loaded chunk edge", flush=True)


def interrupt_chains(c):
    c.cmd("vm mode sneak")
    for speed in ("off", "on"):
        c.cmd("vm admin instant " + speed)
        for hold, release, expected in (("off", True, 3), ("on", False, 3), ("on", True, 1)):
            c.cmd("vm admin hold_sneak " + hold)
            c.sneak(True)
            c.fixture()
            c.messages.clear()
            c.dig()
            if release:
                c.sneak(False)
            c.result(f"instant={speed}, hold_sneak={hold}, release={release}", expected)
            if expected == 1:
                assert any(b"Stopped" in m for m in c.messages), list(c.messages)[-4:]
    c.cmd("vm admin instant off", "vm admin hold_sneak off")
    c.cmd("vm mode always")
    c.fixture()
    c.dig()
    c.send(54, struct.pack(">h", 1))
    c.send(54, struct.pack(">h", 0))
    c.result("slot changed and restored", 1)
    c.fixture()
    c.dig()
    c.cmd("setblock 8 100 8 gold_ore")
    c.wait(1.2)
    c.verify("if block 7 100 8 air if block 8 100 8 gold_ore if block 9 100 8 diamond_ore",
             "if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=1]")
    print("PASS changed target preserved", flush=True)
    c.fixture()
    c.dig()
    c.cmd("vm stop")
    c.result("explicit stop", 1)


def race_clients(c):
    # The two roots share one target. A successful script must observe both
    # manual breaks, one extra break and the exact three diamond drops.
    with closing(Client(c.port, "VeinPeer")) as peer:
        peer.join()
        c.cmd("gamemode survival VeinPeer", "tp VeinPeer 9.5 100 5.5 0 20",
              "attribute VeinPeer minecraft:block_break_speed base set 1024",
              "item replace entity VeinPeer weapon.mainhand with minecraft:diamond_pickaxe")
        peer.wait(4, lambda: peer.loc == (9.5, 100.0, 5.5), "peer teleport")
        runpy.run_path(str(Path(__file__).with_name("chest.py")))["check_regular"](c, peer)
        # Keep the second root available until both clients have swung.
        c.cmd("vm admin instant off", "vm admin interval 8")
        peer.sneak(True)
        c.fixture()
        c.dig()
        peer.dig((9, 100, 8))
        c.wait(1.3)
        c.verify("if block 7 100 8 air if block 8 100 8 air if block 9 100 8 air")
        c.cmd("scoreboard objectives add vmfixture dummy",
              "scoreboard players set wear vmfixture 0")
        for name in (c.name, peer.name):
            c.verify(f"if items entity {name} weapon.mainhand diamond_pickaxe")
            c.cmd(f'execute store result score {name} vmfixture run data get entity {name} SelectedItem.components."minecraft:damage"',
                  f"scoreboard players operation wear vmfixture += {name} vmfixture")
            c.verify(f"if score {name} vmfixture matches 1..2")
        c.verify("if score wear vmfixture matches 3")
        c.cmd("scoreboard players set total vmfixture 0",
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] store result score @s vmfixture run data get entity @s Item.count',
              'execute as @e[type=item,distance=..8,nbt={Item:{id:"minecraft:diamond"}}] run scoreboard players operation total vmfixture += @s vmfixture')
        c.verify("if score total vmfixture matches 3")
        c.cmd("scoreboard objectives remove vmfixture", "vm admin reset")
        print("PASS two players, three blocks, three diamonds", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--disposable", required=True, action="store_true", help="confirm disposable fixture world")
    parser.add_argument("--veto", action="store_true", help="test with protection fixture at (10,100,8)")
    parser.add_argument("--race", action="store_true", help="use second player VeinPeer")
    parser.add_argument("--interruptions", action="store_true", help="release, slot change, replaced target and /vm stop")
    parser.add_argument("--check-saved", action="store_true", help="expect settings saved by previous run")
    args = parser.parse_args()
    with closing(Client(args.port)) as player:
        player.join()
        exercise(player, args.veto, args.race, args.check_saved, args.interruptions)


if __name__ == "__main__":
    main()
