"""Exercise the optional controls and verify UUID storage across a fixture restart."""
from contextlib import contextmanager
from pathlib import Path
import json
import runpy
import struct
import sys
import tomllib

tests = Path(__file__).resolve().parent
base = tests.parent / "build"
fixture = base / "fixture"
api = runpy.run_path(str(tests / "client.py"))
ui = runpy.run_path(str(tests / "chest.py"))
es = tomllib.loads((tests.parent / "lang/es_es.toml").read_text("utf8"))


def paced(c, *commands):
    # Calcite gives one player a quarter of the plugin tick budget per tick.
    # Commands past it fail, so send setup the way a player would.
    for command in commands:
        c.cmd(command)
        c.wait(.06)
    c.verify("")


@contextmanager
def screen(c, command, header):
    menu = ui["_Screen"](c)
    c.handle = menu.handle
    try:
        c.cmd(command)
        menu.expect(header)
        yield menu
    finally:
        if menu.window:
            c.send(19, ui["_vint"](menu.window))
            c.wait(.12)
        c.handle = menu.forward


def totals(menu):
    return [int(menu.check(slot, title)[0].strip("- .")) for slot, title in zip(
        (11, 13, 15, 20, 22, 24), ("Veins Mined", "Total Blocks", "Largest Vein",
                                   "Extra Blocks", "XP Generated", "Durability Used"))]


def sounds(c):
    forward = c.handle
    samples = []

    def listen(packet, body):
        forward(packet, body)
        if packet == 120 and struct.pack(">ff", .2, .85) in body:
            samples.append(body)

    c.handle = listen
    try:
        paced(c, "vm admin volume 40", "vm volume 50", "vm admin pitch 85",
              "vm admin warning_tone minecraft:block.note_block.harp",
              "vm admin finish_tone minecraft:block.note_block.bell")
        with screen(c, "vm options", "Preferences") as menu:
            assert menu.check(10, "Auto Preview - OFF") == [
                "", "• Sneak and swing to mark exposed blocks.", "• Use /vm preview to preview once.",
                "", "Click to Toggle"]
            menu.check(14, "Personal Volume", "- 50%.")
            for button in (0, 1):
                menu._pickup(31, button, menu.state)
                c.wait(2, lambda: len(samples) == button + 1, "scaled sound sample")
                c.wait(.1)
            assert samples[0][:2] != samples[1][:2], "both tones used the same sound"
            menu.click(12, "Preferences")
            menu._pickup(31, 0, menu.state)
            c.wait(.2)
            assert len(samples) == 2
        print("PASS two custom tones, pitch, combined personal/server volume and mute")
    finally:
        c.handle = forward
        paced(c, "vm admin volume 65", "vm volume 100", "vm admin pitch 130", "vm sounds on",
              "vm admin warning_tone minecraft:block.note_block.pling",
              "vm admin finish_tone minecraft:entity.experience_orb.pickup")


def check(c):
    c.setup()
    paced(c, "vm admin languages on", "vm language auto", "vm admin statistics on",
          "vm admin presets on", "vm admin completion on", "vm admin reset",
          "vm reset", "vm stats on", "vm mode always", "attribute @s minecraft:block_break_speed base set 1024")
    c.verify("")
    sounds(c)
    c.fixture()
    before = c.alerts
    c.dig()
    c.result("vein with tracking and chime", 3)
    assert c.alerts == before + 1, (before, c.alerts)
    with screen(c, "vm stats session", "Statistics") as menu:
        values = totals(menu)
        assert values[:4] == [1, 3, 3, 2] and 9 <= values[4] <= 21 and values[5] == 3, (values, menu.cells[24])
        menu.click(31, "Statistics")
        assert totals(menu) == values
        menu.click(31, "Statistics")
        life = totals(menu)
        menu.click(31, "Statistics", 1)
        assert totals(menu) == values
    print("PASS six metrics, actual wear, XP, three ranges and reverse navigation")
    c.fixture('diamond_pickaxe[minecraft:enchantments={"minecraft:unbreaking":3}]')
    c.dig()
    c.wait(.8)
    with screen(c, "vm stats last", "Statistics") as menu:
        counts = totals(menu)
        assert counts[:4] == [1, 3, 3, 2] and 0 <= counts[5] <= 3, counts
        assert not any("Unmeasured" in line for line in menu.cells[24][1])
    c.verify(f"if items entity @s weapon.mainhand diamond_pickaxe[minecraft:damage={counts[5]}]")
    with screen(c, "vm stats", "Statistics") as menu:
        updated = totals(menu)
        for i in (0, 1, 3, 4, 5):
            assert updated[i] == life[i] + counts[i]
        life = updated
    print("PASS actual Unbreaking wear equals recorded damage and lifetime increment")
    with screen(c, "vm", "VeinMiner") as menu:
        menu.click(25, "Statistics")
        assert totals(menu) == life
        menu.click(36, "VeinMiner")
        menu.click(44, "Preferences")
        menu.click(12, "Preferences")
        menu.check(12, "Mining Sounds - OFF")
        menu.click(16, "Preferences")
        menu.check(16, "Track Statistics - OFF")
        menu.click(14, "Preferences", 1)
        menu.check(14, "Personal Volume", "- 95%.")
    c.fixture()
    before = c.alerts
    c.dig()
    c.result("muted and tracking paused", 3)
    assert before == c.alerts
    with screen(c, "vm statistics", "Statistics") as menu:
        assert totals(menu) == life
    print("PASS opt-out leaves saved totals intact and mutes the completion chime")
    c.cmd("vm reset", "vm stats on", "vm admin completion off")
    with screen(c, "vm admin features", "Feature Settings") as menu:
        menu.click(10, "Feature Settings")
        menu.check(10, "Statistics - OFF")
        menu.click(40, "Restore Feature Defaults")
        menu.click(20, "Feature Settings")
        menu.check(10, "Statistics - OFF")
        menu.click(40, "Restore Feature Defaults")
        menu.click(24, "Feature Settings")
        menu.check(10, "Statistics - ON")
    assert "/vm admin features reset" in ui["suggestions"](c, "/vm admin features ")
    c.cmd("vm admin languages off", "vm admin statistics off", "vm admin presets off")
    c.verify("")
    with screen(c, "vm", "VeinMiner") as menu:
        menu.unchanged(19)
        menu.unchanged(25)
    assert not {"/vm stats", "/vm language"} & ui["suggestions"](c, "/vm ")
    assert "/vm admin preset" not in ui["suggestions"](c, "/vm admin ")
    with screen(c, "vm admin features reset", "Restore Feature Defaults") as menu:
        menu.click(24, "Feature Settings")
    print("PASS disabled pages, filtered suggestions and separate feature reset")
    with screen(c, "vm admin preset", "Server Presets") as menu:
        menu.click(22, "Apply Preset - Hardcore")
        menu.click(30, "Server Presets")
    with screen(c, "vm", "VeinMiner") as menu:
        menu.check(12, "Block Limit", "- 32 of 32 Blocks.")
        menu.click(33, "Server Settings")
        menu.click(44, "Server Settings")
        menu.click(30, "Server Presets")
        menu.click(22, "Apply Preset - Hardcore")
        menu.click(32, "Server Settings")
        menu.check(12, "Break Speed - Normal")
    c.cmd("vm admin status")
    c.wait(.3)
    assert any("Player Block Cap: 8 | Extended Cap: 12" in text for text in c.chat)
    c.cmd("vm admin reset")
    print("PASS feature switches, preset cancel, confirmation and rule changes")
    with api["closing"](api["Client"](25579, "VeinPeer", locale="es_mx")) as peer:
        peer.join()
        peer.cmd("vm language auto")
        with screen(peer, "vm language", es["language"]) as menu:
            menu.check(10, es["client_language"], es["language_name"])
            menu.click(12, "Language")
            menu.click(10, es["language"])
            menu.click(12, "Language")
            menu.click(36, "VeinMiner")
            menu.check(33, "Quick Commands")
        assert "/vm admin" not in ui["suggestions"](peer, "/vm ")
        peer.cmd("vm admin preset hardcore", "vm admin features", "vm admin statistics off")
        peer.wait(.3)
        with screen(peer, "vm stats session", "Statistics") as menu:
            assert totals(menu) == [0]*6
        peer.cmd("vm language auto")
        peer.wait(.15)
    print("PASS automatic regional fallback, manual language, client reset and role isolation")
    with screen(c, "vm", "VeinMiner") as menu:
        menu.click(19, "Language")
        menu.click(14, es["language"])
    (base/"saved07.txt").write_text(str(life))


def restore(c):
    with screen(c, "vm language", es["language"]) as menu:
        menu.click(10, "Language")
    with screen(c, "vm stats", "Statistics") as menu:
        assert str(totals(menu)) == (base/"saved07.txt").read_text()
        menu.click(31, "Statistics")
        assert totals(menu) == [0]*6
    print("PASS persisted language, exact lifetime totals and empty new session")
    directory = fixture / "plugins/veinminer/files"
    settings = directory / "lang/settings.toml"
    features = directory / "features.toml"
    originals = {path: path.read_bytes() for path in (settings, features)}
    added = []
    reload_plugin = runpy.run_path(str(tests / "languages.py"))["reload_language"]
    try:
        names = ["en_us"]
        for i in range(1, 24):
            name = f"test_{i}"
            path = directory / "lang" / (name + ".toml")
            with path.open("x", encoding="utf8") as output:
                added.append(path)
                output.write(f'language_name = "Test {i}"\n')
            names.append(name)
        settings.write_text("locales = " + json.dumps(names), encoding="utf8")
        features.write_text('volume = 35\n[hardcore]\nmax_blocks = 7\nextended_max = 9\n', encoding="utf8")
        assert b"Feature settings ready" in reload_plugin(c)
        with screen(c, "vm language", "Language") as menu:
            menu.click(44, "Language")
            menu.click(44, "Language")
            menu.check(14, "Test 23")
            assert not menu.cells[44]
            menu.click(14, "Language")
            menu.click(42, "Language")
            menu.click(10, "Language")
        print("PASS 24 locales over three pages, last entry selectable, Back and automatic reset")
        with screen(c, "vm admin preset hardcore", "Apply Preset - Hardcore") as menu:
            menu.check(10, "Player Block Cap", "- 7 Blocks.")
            menu.check(12, "Extended Cap", "- 9 Blocks.")
        features.write_text("volume = 101\n", encoding="utf8")
        assert b"Keeping previous feature settings" in reload_plugin(c)
        with screen(c, "vm admin features", "Feature Settings") as menu:
            menu.check(32, "Volume", "- 35%.")
        print("PASS editable profiles and retained valid features after malformed reload")
    finally:
        for path, data in originals.items():
            path.write_bytes(data)
        for path in added:
            path.unlink()
        reload_plugin(c)


if __name__ == "__main__":
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset((fixture/"server.properties").read_text().splitlines()):
        raise SystemExit("Only run on the local disposable fixture")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        (restore if "--restore" in sys.argv else check)(player)
