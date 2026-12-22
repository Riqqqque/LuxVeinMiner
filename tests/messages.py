"""Check the command text received by real Java clients on the disposable fixture."""
from pathlib import Path
import runpy
import sys

tests = Path(__file__).resolve().parent
api = runpy.run_path(str(tests / "client.py"))


def expect(client, command, *parts, status=False):
    # Keep consecutive commands in separate client budget windows.
    client.wait(.1)
    client.messages.clear()
    client.cmd(command)
    client.wait(3, lambda: all(any(part in m for m in client.chat) for part in parts),
                command)
    assert not any(mark in m for m in client.messages for mark in ("\u00b7".encode(), "\u2502".encode())), command
    if status:
        for packet in client.messages:
            runs = api["chat_runs"](packet)
            text = "".join(value for value, _ in runs)
            if not any(part in text for part in parts):
                continue
            expected = []
            for line in text.splitlines():
                for index, field in enumerate(line.split(" | ")):
                    if index:
                        expected.append((" | ", "gray"))
                    label, value = field.split(": ", 1)
                    expected.extend([(label + ": ", "aqua"), (value, "red" if value == "OFF" else "green")])
            assert [(v.rstrip("\n"), color) for v, color in runs] == expected, (command, runs)
            assert b"bold" not in packet, command


def check_help(client, command, *parts):
    expect(client, command, *parts)
    packet = next(m for m, text in zip(client.messages, client.chat) if parts[0] in text)
    runs = [(s.rstrip("\n"), color) for s, color in api["chat_runs"](packet) if s.strip()]
    assert (" | ", "gray") in runs and b"bold" not in packet
    for value, color in runs:
        if value.endswith(": ") or value == "VeinMiner Commands":
            assert color == "aqua", (command, value, color)
        elif value in (" | ", " or ", ", ", " or a list such as "):
            assert color == "gray", (command, value, color)
        else:
            assert color == "green" and " | " not in value and ": " not in value, (command, value, color)
    if "Server Settings: /vm admin <key>" in parts[0]:
        assert ("/vm admin <key> <value>", "green") in runs
        assert ("worlds <list>", "green") in runs
    else:
        assert ("/vm", "green") in runs and ("/veinminer", "green") in runs
        assert ("/vm mode <sneak|always|off>", "green") in runs
        assert ("/vm feedback <on|off>", "green") in runs


def assert_command_links(packet, expected):
    # Check actual Java system chat components, including inherited click targets.
    reader = api["Reader"](packet)
    root = reader.tag()
    assert reader.take(1) == b"\x00" and reader.offset == len(packet), "unexpected overlay"
    actual = []

    def visit(node, color=None):
        if isinstance(node, str):
            return
        color = node.get("color", color)
        if "click_event" in node:
            action = node["click_event"]
            assert set(action) == {"action", "command"} and action["action"] == "suggest_command", action
            assert color == "green" and not node.get("extra"), node
            actual.append((node["text"], action["command"]))
        for child in node.get("extra", []):
            visit(child, color)

    visit(root)
    assert actual == expected, (actual, expected)


def check_help_links(client, command, *, cap, admin, owner=False, languages=True):
    """Exercise either alias and its ordinary or privileged command surface."""
    if owner:
        assert admin
        expected = [("/vm admin <key> <value>", "/vm admin ")]
        expected.extend((k, "/vm admin " + k) for k in ("status", "tools", "reset", "help"))
        expected.extend((k, f"/vm admin {k} ") for k in ("pickaxes", "axes", "shovels", "hoes", "swords"))
        expected.extend((k, "/vm admin axes " + k) for k in ("all", "off", "iron,diamond"))
        expected.extend((k, f"/vm admin {k} ") for k in (
            "enabled", "instant", "instant_xp", "hold_sneak", "hunger", "enchant",
            "ancient_debris", "sound", "feedback", "footing"))
        expected.extend((k, "/vm admin instant_xp " + k) for k in ("on", "off"))
        expected.append(("/vm admin instant_xp on", "/vm admin instant_xp on"))
        expected.extend((k, f"/vm admin {k} ") for k in (
            "max_blocks", "extended_max", "interval", "radius", "reserve", "hunger_cost"))
        expected.extend([("world <name>", "/vm admin world "), ("worlds <list>", "/vm admin worlds "), ("family", "/vm admin family "),
                         ("add", "/vm admin add "), ("remove <ids>", "/vm admin remove ")])
        expected.extend([("/vm admin features", "/vm admin features"), ("/vm admin preset", "/vm admin preset")])
    else:
        expected = [
            ("/vm", "/vm "), ("/veinminer", "/veinminer "),
            ("/vm mode <sneak|always|off>", "/vm mode "), ("/vm toggle", "/vm toggle"),
            (f"/vm limit 2-{cap}", "/vm limit "), ("/vm reserve <0|1|3|5>", "/vm reserve "),
            ("/vm footing <on|off>", "/vm footing "), ("/vm feedback <on|off>", "/vm feedback "),
            ("/vm tools", "/vm tools"), ("/vm axes iron,diamond", "/vm axes iron,diamond"),
            ("/vm stop", "/vm stop"), ("/vm status", "/vm status"), ("/vm reset", "/vm reset"),
            ("/vm options", "/vm options"), ("/vm language", "/vm language"),
            ("/vm stats", "/vm stats"), ("/vm preview", "/vm preview"), ("/vm sounds <on|off>", "/vm sounds "),
        ]
        if not languages:
            expected.remove(("/vm language", "/vm language"))
        if admin:
            expected.extend([("/vm admin", "/vm admin "), ("/vm suggest", "/vm suggest")])
    marker = expected[0][0]
    expect(client, command, marker)
    packet = next(m for m, text in zip(client.messages, client.chat) if marker in text)
    assert_command_links(packet, expected)
    if not admin:
        assert not any(b"/vm admin" in m or b"/vm suggest" in m for m in client.messages)


def check_suggestion_link(client, command, block_id):
    target = "/vm admin add " + block_id
    expect(client, command, target)
    packet = next(m for m, text in zip(client.messages, client.chat) if target in text)
    assert_command_links(packet, [(target, target)])


def check(c):
    c.cmd("vm admin reset", "vm reset")
    c.verify("")
    try:
        for alias in ("vm", "veinminer"):
            expect(c, alias + " status",
                   "Mode: Sneak | Limit: 32 | Reserve: 1 | Footing: ON | Feedback: ON | Server Cap: 32", status=True)
            check_help(c, alias + " help", "Mode: /vm mode <sneak|always|off> | Toggle: /vm toggle",
                   "Block Limit: /vm limit 2-32 | Reserve:",
                   "Server Settings: /vm admin | Suggest a Block: /vm suggest")
            check_help(c, alias + " admin help", "Server Settings: /vm admin <key> <value>",
                   "Toggle Values: on or off | Example: /vm admin instant_xp on")
            expect(c, alias + " admin status",
                   "Vein Mining: ON | Break Speed: Instant | Hold Sneak: OFF",
                   "Player Block Cap: 32 | Extended Cap: 32 | Search Radius: 16",
                   "Hunger Cost: OFF | Blocks per Point: 4 | Instant XP: OFF",
                   "Worlds: All | Excluded Worlds: None", "Enabled Families: 60 | Revision:", status=True)
            check_help_links(c, alias + " help", cap=32, admin=True)
            check_help_links(c, alias + " admin help", cap=32, admin=True, owner=True)
        check_help_links(c, "vm help extra", cap=32, admin=True)
        check_help_links(c, "vm admin help extra", cap=32, admin=True, owner=True)
        print("PASS help offers editable command suggestions and never runs commands", flush=True)
        print("PASS both aliases, player and admin help, status labels and separators", flush=True)
        check_help(c, "vm help extra", "VeinMiner Commands | /vm or /veinminer")
        check_help(c, "vm admin help extra", "Server Settings: /vm admin <key> <value>")
        print("PASS aqua headings and green command syntax on both usage fallbacks", flush=True)

        expect(c, "vm mode always", "Mode: Always | Limit: 32", status=True)
        expect(c, "vm toggle", "Mode: OFF | Limit: 32", status=True)
        expect(c, "vm reserve 0", "Reserve: OFF | Footing: ON", status=True)
        expect(c, "vm feedback off", "Feedback: OFF | Server Cap: 32", status=True)
        expect(c, "vm stop", "Current Vein: Stopped | Mode: OFF", status=True)
        expect(c, "vm admin max_blocks 9", "Player Block Cap: 9 | Extended Cap: 32", status=True)
        expect(c, "vm status", "Limit: 9 | Reserve: OFF", "Server Cap: 9", status=True)
        expect(c, "vm reserve 2", "Reserve Options: 0, 1, 3, 5 | Server Minimum: 0", status=True)
        for invalid in ("interval 0", "radius 17", "max_blocks 2001", "extended_max 2001"):
            expect(c, "vm admin " + invalid, "Block Caps: 2–2000 | Radius: 1–16 | Interval: 1–20")
        expect(c, "vm admin status", "Player Block Cap: 9 | Extended Cap: 32 | Search Radius: 16", status=True)
        expect(c, "vm admin extended_max 2000", "Extended Cap: 2000", status=True)
        expect(c, "vm admin max_blocks 1000", "Player Block Cap: 1000 | Extended Cap: 2000", status=True)
        expect(c, "vm limit 1000", "Limit: 1000", "Server Cap: 1000", status=True)
        expect(c, "vm limit 1001", "Choose 2 to 1000 blocks.")
        expect(c, "vm admin max_blocks 9", "Player Block Cap: 9 | Extended Cap: 2000", status=True)
        expect(c, "vm status", "Limit: 9", "Server Cap: 9", status=True)
        print("PASS live limits, stop, OFF values and validation feedback", flush=True)

        expect(c, "vm admin axes iron,diamond", "Pickaxes: All | Axes: Iron, Diamond | Shovels: All", status=True)
        expect(c, "vm axes off", "Axes: OFF | Shovels: All | Hoes: All | Swords: All", status=True)
        c.cmd("item replace entity @s weapon.mainhand with emerald_ore")
        c.verify("")
        expect(c, "vm suggest", "Candidate Family: minecraft:emerald_ore | Add After Review: /vm admin add minecraft:emerald_ore", status=True)
        for alias in ("vm", "veinminer"):
            check_suggestion_link(c, alias + " suggest", "minecraft:emerald_ore")
        print("PASS readable material lists and exact block IDs and commands", flush=True)

        with api["closing"](api["Client"](25579, "VeinPeer")) as guest:
            guest.join()
            for alias in ("vm", "veinminer"):
                expect(guest, alias + " status", "Server Cap: 9", status=True)
                check_help_links(guest, alias + " help", cap=9, admin=False)
                check_help(guest, alias + " help", "Block Limit: /vm limit 2-9")
                assert not any(b"/vm admin" in m or b"/vm suggest" in m for m in guest.messages)
                expect(guest, alias + " admin status", "Requires veinminer.admin.")
                assert not any(b"Extended Cap:" in m for m in guest.messages)
        print("PASS ordinary player help, cap and denied administrator commands", flush=True)
    finally:
        c.cmd("vm admin reset", "vm reset")
        c.verify("")


if __name__ == "__main__":
    props = (tests.parent / "build/fixture/server.properties").read_text().splitlines()
    if "--disposable" not in sys.argv or not {
        "server-ip=127.0.0.1", "online-mode=false", "server-port=25579"
    }.issubset(props):
        raise SystemExit("Only use the isolated test fixture")
    with api["closing"](api["Client"](25579)) as player:
        player.join()
        check(player)
