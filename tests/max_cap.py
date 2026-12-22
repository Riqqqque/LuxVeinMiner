"""Optional 64-block multi-ticket stats check on the dedicated disposable fixture."""
from pathlib import Path
import runpy
import sys

tests = Path(__file__).resolve().parent
api = runpy.run_path(str(tests / "client.py"))


def check(c):
    c.setup()
    c.cmd("vm admin reset", "vm reset", "vm admin max_blocks 64", "vm limit 64", "attribute @s minecraft:block_break_speed base set 1024")
    try:
        c.sneak(True)
        c.fixture()
        c.cmd("fill 6 100 6 9 103 9 diamond_ore")
        c.verify("if block 6 103 9 diamond_ore")
        c.messages.clear()
        c.dig((7, 100, 6))
        c.sneak(False)
        c.wait(5, lambda: "VeinMiner | Blocks Mined: 64 | Limit Reached" in c.chat, "64-block receipt")
        assert any(api["chat_runs"](m) == [("VeinMiner", "aqua"), (" | ", "gray"),
                   ("Blocks Mined: ", "aqua"), ("64", "green"), (" | ", "gray"),
                   ("Limit Reached", "green")] for m in c.messages)
        c.verify("if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage=64] if block 6 103 9 air")
        print("PASS owner cap 64, released sneak, all 64 linked blocks including first and 64 wear")
        features = runpy.run_path(str(tests / "features.py"))
        with features["screen"](c, "vm stats last", "Statistics") as menu:
            counts = features["totals"](menu)
            assert counts[:4] == [1, 64, 64, 63] and 192 <= counts[4] <= 448 and counts[5] == 64, counts
        print("PASS last vein includes every confirmed batch at cap 64")
    finally:
        c.cmd("fill 6 100 6 9 103 9 air", "vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    props = (tests.parent / "build/fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Requires the offline loopback fixture and --disposable")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        check(player)
