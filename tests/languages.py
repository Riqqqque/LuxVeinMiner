"""Check real Java 779 locale, suggestions, custom text, reload and menu routing."""
from pathlib import Path
import runpy
import sys
import tomllib

tests = Path(__file__).resolve().parent
base = tests.parent / "build"
fixture = base / "fixture"
folder = fixture / "plugins/veinminer/files/lang"
msg = runpy.run_path(str(tests / "messages.py"))
api = msg["api"]
ui = runpy.run_path(str(tests / "chest.py"))
expect = msg["expect"]


def reload_language(c):
    log = base / "live.log"
    start = log.stat().st_size
    c.cmd("plugin reload veinminer")
    c.wait(10, lambda: b"Language scan complete" in log.read_bytes()[start:], "language reload")
    c.wait(.15)
    return log.read_bytes()[start:]


def menu_check(c, title, mode, label, toggle=False, catalog=None, wrapped=False):
    menu = ui["_Screen"](c)
    c.handle = menu.handle
    try:
        c.cmd("vm")
        c.wait(4, lambda: menu.cells and menu.cells[4], "localized menu")
        assert menu.title == title, (menu.title, title)
        assert menu.cells[11][0] == mode, (menu.cells[11], mode)
        assert menu.cells[4][0] == label, (menu.cells[4], label)
        if catalog:
            menu.click(44, catalog["options"])
            lore = menu.cells[10][1]
            lines = lore[1:lore.index("", 1)]
            descriptions = []
            for line in lines:
                if line.startswith("• "):
                    descriptions.append(line[2:])
                else:
                    assert line.startswith("  ") and len(line.strip()) > 1, lore
                    descriptions[-1] += line[2:]
            expected = [catalog["auto_hint"], catalog["manual_hint"].replace("%command%", "/vm preview")]
            assert [x.replace(" ", "") for x in descriptions] == [x.replace(" ", "") for x in expected], lore
            assert any("/vm preview" in x for x in lines), lore
            if wrapped:
                assert len(lines) == 4 and lines[1].startswith("  ") and lines[3].startswith("  "), lore
                assert len(lines[3].split()) >= 2, lore
        if toggle:
            old = menu.state
            menu._pickup(11, 0, old)
            c.wait(3, lambda: menu.state != old and menu.cells[11][0] != mode, "renamed mode click")
            assert menu.opens == 1 and menu.cells[11][0].endswith(" - Always")
            for slot, header in [(33, "Mine Controls"), (25, "Block Families")]:
                state = menu.state
                menu._pickup(slot, 0, state)
                c.wait(3, lambda: menu.state != state and menu.cells[4][0] == header, header)
            assert menu.opens == 1 and menu.cells[10][0] == "Black Gold - ON"
        c.send(19, ui["_vint"](menu.window))
        c.wait(.15)
    finally:
        c.handle = menu.forward


def check(c):
    c.wait(5, lambda: b"Language scan complete" in (base / "live.log").read_bytes(), "initial language scan")
    c.cmd("vm admin reset", "vm reset", "vm admin max_blocks 11", "vm limit 7")
    c.verify("")
    settings, en = folder / "settings.toml", folder / "en_us.toml"
    original = {p: p.read_bytes() for p in [settings, en]}
    try:
        codes = tomllib.loads(settings.read_text(encoding="utf8"))["locales"]
        for code in codes + ["es_mx", "zz_zz"]:
            base_code = {"es_mx": "es_es", "zz_zz": "en_us"}.get(code, code)
            data = tomllib.loads((folder / f"{base_code}.toml").read_text(encoding="utf8"))
            with api["closing"](api["Client"](25579, "VeinPeer", locale=code)) as peer:
                peer.join()
                peer.cmd("vm reset")
                peer.wait(.2)
                expect(peer, "vm help", data["help_title"].replace("%name%", "VeinMiner"),
                       data["mode"] + ": /vm mode <sneak|always|off>")
                expect(peer, "vm status", data["mode"] + ": " + data["sneak"])
                expect(peer, "vm feedback off", data["feedback"] + ": " + data["off"])
                assert (data["off"], "red") in api["chat_runs"](peer.messages[-1])
                menu_check(peer, "VeinMiner", data["mode"] + " - " + data["sneak"], "VeinMiner", catalog=data)
                expect(c, "vm status", "Limit: 7", "Server Cap: 11")
            print("PASS Java locale", code, flush=True)
        settings.write_text('auto_detect = false\nlocales = ["en_us"]\n', encoding="utf8")
        en.write_text('auto_hint = "スニーク中に道具を振ると、周囲にある露出した鉱石ブロックの場所を表示します。"\n'
                      'manual_hint = "Use %command% to mark exposed blocks without changing your automatic preview settings."\n',
                      encoding="utf8")
        reload_language(c)
        custom = dict(options="Preferences", **tomllib.loads(en.read_text(encoding="utf8")))
        menu_check(c, "VeinMiner", "Mode - Sneak", "VeinMiner", catalog=custom, wrapped=True)
        print("PASS balanced custom lore with unspaced text and an intact command", flush=True)
        settings.write_text('display_name = "The Copper Mine"\nauto_detect = false\nlocales = ["en_us"]\n', encoding="utf8")
        en.write_text('help_title = "%name% Guide"\nmode = "Work Style"\nchest_title = "The Tool Room"\n'
                      'block_minecraft_coal_ore = "Black Gold"\nserver_settings = "Mine Controls"\n'
                      'menu_heading = "Mine Together"\nfeedback = "<red>Notice"\n', encoding="utf8")
        reload_language(c)
        msg["check_help_links"](c, "vm help", cap=11, admin=True, languages=False)
        expect(c, "vm help", "The Copper Mine Guide", "Work Style: /vm mode", "<red>Notice: /vm feedback")
        expect(c, "vm status", "Work Style: Sneak", "Limit: 7", "Server Cap: 11")
        assert ("<red>Notice: ", "aqua") in api["chat_runs"](c.messages[-1])
        menu_check(c, "The Tool Room", "Work Style - Sneak", "Mine Together", True)
        expect(c, "vm status", "Work Style: Always")
        print("PASS spaces, literal markup, custom title, renamed slot routing and saved overrides", flush=True)
        en.write_text('mode = "Bad"\nlimit_count = "missing tokens"\n', encoding="utf8")
        assert b"Ignoring invalid" in reload_language(c)
        expect(c, "vm status", "Work Style: Always", "Limit: 7")
        print("PASS rejected broken placeholders, retained previous language and preferences", flush=True)
        en.write_bytes(original[en])
        settings.write_text('auto_detect = false\ndefault_locale = "es_es"\nlocales = ["en_us","es_es"]\n', encoding="utf8")
        reload_language(c)
        es = tomllib.loads((folder / "es_es.toml").read_text(encoding="utf8"))
        expect(c, "vm status", es["mode"] + ": " + es["always"])
        path = folder / "es_es.toml"
        original[path] = path.read_bytes()
        edited = original[path].decode("utf8").replace(f'mode = "{es["mode"]}"', 'mode = "Estilo"', 1)
        assert edited.encode("utf8") != original[path]
        path.write_bytes(edited.encode("utf8"))
        reload_language(c)
        expect(c, "vm status", "Estilo: " + es["always"])
        path.write_bytes(original[path])
        reload_language(c)
        expect(c, "vm status", es["mode"] + ": " + es["always"])
        print("PASS edited one line of a shipped translation, then restored the shipped file", flush=True)
        settings.write_text('locales = ["en_us","../world"]\n', encoding="utf8")
        assert b"Keeping previous language settings" in reload_language(c)
        expect(c, "vm status", es["mode"] + ": " + es["always"])
        print("PASS server language override and rejected invalid locale path", flush=True)
    finally:
        for path, data in original.items():
            path.write_bytes(data)
        reload_language(c)
        c.cmd("vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset((fixture / "server.properties").read_text().splitlines()):
        raise SystemExit("Only use on the isolated fixture")
    with api["closing"](api["Client"](25579)) as c:
        c.join()
        check(c)
