"""Verify the public name on chat and menus, caps and existing XP behavior."""
from contextlib import closing
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "build"
PORT = 25579
regression = runpy.run_path(str(ROOT / "tests/materials_xp.py"))
ui = regression["ui"]
Client = regression["api"]["Client"]


def check(owner):
    owner.setup()
    owner.send(13)
    owner.cmd("vm admin reset", "vm reset")
    owner.verify("")
    owner.messages.clear()
    owner.cmd("vm help")
    owner.wait(.4)
    assert any("VeinMiner Commands" in line for line in owner.chat), owner.chat
    assert all("Lux VeinMiner" not in line for line in owner.chat)
    with regression["features"]["screen"](owner, "vm", "VeinMiner") as menu:
        menu.check(33, "Server Settings")
    with closing(Client(PORT, "VeinPeer")) as peer:
        peer.join()
        ui["check_regular"](owner, peer)
    print("PASS default chat and menu names and owner button", flush=True)
    try:
        regression["mending"](owner)
    finally:
        owner.cmd("attribute @s minecraft:block_break_speed base reset")
        owner.verify("")


if __name__ == "__main__":
    props = (LAB / "fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Requires the disposable loopback fixture")
    with closing(Client(PORT)) as player:
        player.join()
        check(player)
