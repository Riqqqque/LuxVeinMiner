"""Survival coal batch checks on the isolated Java 779 fixture."""
import argparse
from collections import Counter
from contextlib import closing
from itertools import product
from pathlib import Path
import re
import runpy
import struct
import time

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "build"
LOG = LAB / "live.log"
PORT = 25579
SIZES = (32, 1000, 2000)
features = runpy.run_path(str(ROOT / "tests/features.py"))
api = features["api"]
vint = api["read_vint"]


def shape(size):
    # Translate the host's plugin_bigcoal cases above the fixture platform.
    # Reflect the 2000-block cluster vertically so the origin is overhead.
    if size == 2000:
        first, last, root = (1, 104, 1), (13, 115, 13), (7, 104, 7)
        holes = [((1, 110, 12), (1, 110, 13)), ((12, 115, 1), (13, 115, 13))]
    else:
        first = root = (5, 104, 4)
        last = (14, 113, 13) if size == 1000 else (8, 105, 7)
        holes = []
    def volume(a, b):
        return product(*(range(lo, hi + 1) for lo, hi in zip(a, b)))
    cells = set(volume(first, last))
    for a, b in holes:
        cells.difference_update(volume(a, b))
    assert len(cells) == size and root in cells
    assert all(sum((v - r)**2 for v, r in zip(pos, root)) <= 16**2 for pos in cells)
    return first, last, root, holes, cells


def updates(packet, body):
    # Protocol 779. All observed fixture coordinates are positive.
    if packet == 9:  # block_update
        v = int.from_bytes(body[:8], "big")
        yield (v >> 38, v & 4095, (v >> 12) & 0x3ffffff), vint(body, 8)[0]
    elif packet == 87:  # section_blocks_update
        v = int.from_bytes(body[:8], "big")
        x, y, z = v >> 42, v & 0xfffff, (v >> 20) & 0x3fffff
        count, i = vint(body, 8)
        assert 0 <= count <= 4096
        for _ in range(count):
            # Encoded as VarLong, but vanilla state IDs plus 12 bits fit a VarInt.
            entry, i = vint(body, i)
            yield (x*16 + ((entry >> 8) & 15), y*16 + (entry & 15), z*16 + ((entry >> 4) & 15)), entry >> 12
        assert i == len(body)


class Probe(api["Client"]):
    recording = False

    def begin(self, cells):
        self.cells = cells
        self.final = {}
        self.times = {}
        self.start = time.monotonic()
        self.recording = True

    def handle(self, packet, body):
        if self.recording and self.state == "play" and packet in (9, 87):
            elapsed = time.monotonic() - self.start
            for pos, state in updates(packet, body):
                if pos in self.cells:
                    self.final[pos] = state
                    if state == 0:
                        self.times.setdefault(pos, elapsed)
        super().handle(packet, body)


def audit(log, root, cells):
    rows = re.findall(r"\[veinguard\] harvest (\d+) (\d+) (\d+) (true|false) (-?\d+) (-?\d+) (-?\d+)", log)
    assert len(rows) == len(cells), f"logged {len(rows)} of {len(cells)} harvests"
    assert not any(s in log for s in ("Plugin Host/ERROR", "over its time budget", "PLUGIN DISABLED"))
    origin = rows[0][1]
    seen, ops, ticks = set(), set(), []
    for i, (tick, op, parent, secondary, x, y, z) in enumerate(rows):
        pos = (int(x), int(y), int(z))
        assert pos in cells and pos not in seen and op not in ops, (op, pos)
        assert parent == origin and (secondary == "true") == (i != 0)
        assert i or pos == root
        seen.add(pos)
        ops.add(op)
        ticks.append(int(tick))
    per_tick = Counter(ticks[1:])
    elapsed = ticks[-1] - ticks[0]
    assert ticks == sorted(ticks) and 0 < elapsed <= 200, elapsed
    assert max(per_tick.values()) <= 32, per_tick
    return elapsed, len(per_tick), max(per_tick.values())


def xyz(pos):
    return " ".join(map(str, pos))


def trial(c, size):
    first, last, root, holes, cells = shape(size)
    tool = "netherite_pickaxe" if size == 2000 else "diamond_pickaxe"
    here = (root[0] + .5, 100., root[2] + .5)
    box = f"{xyz(first)} {xyz(last)}"
    for cmd in ("vm admin reset", "vm reset", "vm stats on", "vm admin instant_xp on"):
        c.cmd(cmd)
        c.wait(.13)
    c.verify("")
    for cmd in (f"vm admin extended_max {size}", f"vm admin max_blocks {size}", "vm admin radius 16"):
        c.cmd(cmd)
        c.wait(.13)
    c.verify("")
    c.messages.clear()
    c.cmd(f"vm limit {size}")
    c.wait(.13)
    c.cmd("vm status")
    c.wait(3, lambda: any(f"Limit: {size} |" in line and f"Server Cap: {size}" in line for line in c.chat),
           "server and personal limits")
    c.cmd(f"tp @s {xyz(here)} 0 -90")
    c.wait(4, lambda: c.loc == here, "position below the origin")
    c.wait(.2)
    c.send(31, struct.pack(">dddffB", *here, 0., -90., 1))
    c.send(13)
    c.cmd(f"item replace entity @s weapon.mainhand with minecraft:{tool}",
          "scoreboard objectives add vm08ore minecraft.mined:minecraft.coal_ore",
          f"scoreboard objectives add vm08tool minecraft.used:minecraft.{tool}",
          f"fill {box} coal_ore", *(f"fill {xyz(a)} {xyz(b)} air" for a, b in holes))
    c.verify(f"if block {xyz(root)} coal_ore if items entity @s weapon.mainhand minecraft:{tool}")
    c.sneak(True)
    c.messages.clear()
    offset = LOG.stat().st_size
    print(f"READY {size} coal, {tool}, origin {root}", flush=True)
    c.begin(cells)
    c.dig(root)
    c.wait(18, lambda: any("Blocks Mined:" in line for line in c.chat), "chain feedback")
    receipt = next(line for line in c.chat if "Blocks Mined:" in line)
    print(f"{receipt} at {(time.monotonic() - c.start)*1000:.0f} ms", flush=True)
    assert f"Blocks Mined: {size} |" in receipt and receipt.endswith(("Limit Reached", "Complete")), receipt
    c.sneak(False)
    # Compare every block, including the omitted cells, with an empty volume.
    c.verify(f"if blocks {box} 1 132 1 all",
             f"if items entity @s weapon.mainhand minecraft:{tool}[minecraft:damage={size}]",
             f"if score @s vm08ore matches {size} if score @s vm08tool matches {size}")
    c.recording = False
    with LOG.open("rb") as log:
        log.seek(offset)
        elapsed, active, peak = audit(log.read().decode(errors="replace"), root, cells)
    print(f"SERVER {size} coal in {elapsed} ticks after the direct break, "
          f"{active} active secondary ticks, peak {peak} extras/tick", flush=True)
    missing = [p for p in cells if c.final.get(p) != 0]
    assert not missing, (len(missing), missing[:6])
    print(f"CLIENT {size} positions cleared, first/last air updates "
          f"{min(c.times.values())*1000:.0f}/{max(c.times.values())*1000:.0f} ms after dig", flush=True)
    with features["screen"](c, "vm stats last", "Statistics") as menu:
        counts = features["totals"](menu)
        assert counts[:4] == [1, size, size, size - 1] and counts[5] == size, counts
        assert 0 <= counts[4] <= 2 * size and not any("Unmeasured" in s for s in menu.cells[24][1]), counts
    print(f"PASS {size} unique coal harvests, {size} uses, {counts[4]} XP recorded", flush=True)


def cleanup(c):
    c.recording = False
    c.cmd("vm stop", "scoreboard objectives remove vm08ore", "scoreboard objectives remove vm08tool",
          "kill @e[type=item,distance=..24]", "kill @e[type=experience_orb,distance=..24]",
          "fill 1 104 1 14 115 13 air", "vm admin reset", "vm reset")
    c.verify("")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disposable", action="store_true", required=True)
    parser.add_argument("--size", type=int, choices=SIZES)
    args = parser.parse_args()
    props = (LAB / "fixture/server.properties").read_text().splitlines()
    if not {"server-ip=127.0.0.1", "server-port=25579", "online-mode=false"}.issubset(props):
        raise SystemExit("Requires the disposable loopback fixture")
    with closing(Probe(PORT)) as player:
        player.join()
        player.setup()
        player.send(13)
        player.cmd("attribute @s minecraft:block_break_speed base set 1024", "fill 1 132 1 14 143 13 air")
        cleanup(player)
        try:
            for n in (args.size,) if args.size else SIZES:
                try:
                    trial(player, n)
                finally:
                    cleanup(player)
        finally:
            player.cmd("attribute @s minecraft:block_break_speed base reset", "tp @s 8.5 100 5.5 0 20")
            player.verify("")
