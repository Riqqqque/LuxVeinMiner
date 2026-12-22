"""Optional paired timing check for the prepared, disposable loopback fixture."""
from pathlib import Path
import re
import runpy
import sys

tests = Path(__file__).resolve().parent
log = tests.parent / "build/live.log"
api = runpy.run_path(str(tests / "client.py"))


def trial(c, instant, size):
    c.cmd("vm admin instant " + ("on" if instant else "off"))
    c.fixture()
    top = 101 if size == 6 else 103
    back = 8 if size == 6 else 9
    c.cmd(f"fill 7 100 8 9 {top} {back} diamond_ore")
    c.wait(.2)
    start = log.stat().st_size
    c.dig()
    c.wait(1.0 if size == 6 else 2.35)
    c.verify(f"if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage={size}]")
    records = re.findall(rb"\[veinguard\] harvest (\d+) (\d+) (\d+) (true|false)", log.read_bytes()[start:])
    assert len(records) == size and len({x[1] for x in records}) == size
    assert all(x[2] == records[0][1] for x in records)
    c.cmd("fill 7 100 8 9 103 9 air")
    return int(records[-1][0]) - int(records[0][0])


if __name__ == "__main__":
    if "--disposable" not in sys.argv:
        raise SystemExit("Only for the disposable fixture")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        player.setup()
        player.cmd("vm admin reset", "vm reset", "vm limit 16", "vm mode always", "attribute @s minecraft:block_break_speed base set 1024")
        trial(player, True, 6)
        trial(player, False, 6)
        for n in [6, 16]:
            for order in [[True, False], [False, True]]:
                for enabled in order:
                    print(n, "Instant" if enabled else "Normal", trial(player, enabled, n), "ticks", flush=True)
        player.cmd("vm admin reset", "vm reset")
        player.verify("")
