"""Exercise real 26.4.1 chest packets with an already-joined fixture operator."""
import struct

GRID = (10, 12, 14, 16, 19, 21, 23, 25, 28, 30, 32, 34)


def _vint(n):
    data = bytearray()
    while n >= 128:
        data.append(128 | (n & 127))
        n >>= 7
    data.append(n)
    return bytes(data)


class _Reader:
    """Decode the five-row menu's own slots, ignoring unrelated player stacks."""
    def __init__(self, body):
        self.body = body
        self.offset = 0

    def take(self, n):
        start = self.offset
        self.offset += n
        if n < 0 or self.offset > len(self.body):
            raise ValueError("truncated menu packet")
        return self.body[start:self.offset]

    def var(self):
        n = 0
        for i in range(5):
            b = self.take(1)[0]
            n |= (b & 127) << (7 * i)
            if b < 128:
                return n
        raise ValueError("oversized menu VarInt")

    def string(self):
        return self.take(int.from_bytes(self.take(2), "big")).decode()

    def tag(self, kind=None, depth=0):
        if depth > 12:
            raise ValueError("nested menu text")
        if kind is None:
            kind = self.take(1)[0]
        if kind == 10:
            fields = {}
            while child := self.take(1)[0]:
                key = self.string()
                fields[key] = self.tag(child, depth+1)
            return fields
        if kind == 8:
            return self.string()
        if kind in (1, 2, 3, 4):
            return int.from_bytes(self.take(1 << (kind-1)), "big", signed=True)
        if kind == 9:
            node, count = struct.unpack(">Bi", self.take(5))
            if not 0 <= count <= 256:
                raise ValueError("oversized menu text list")
            return [self.tag(node, depth+1) for _ in range(count)]
        raise ValueError(f"unexpected menu NBT {kind} at {self.offset}")

    def cell(self, slot):
        count = self.var()
        if count == 0:
            return None
        item, added, removed = self.var(), self.var(), self.var()
        assert count == 1 and item > 0 and not removed, (slot, count, item, removed)
        # The host tracks view ownership. All border panes, including
        # slot zero, should need only the hidden-tooltip component.
        frame = slot < 9 or slot >= 36 or slot % 9 in (0, 8)
        if slot == 0 or (frame and added == 1):
            assert added == 1 and self.var() == 18, (slot, added)
            assert self.take(3) == b"\x01\x01\x00", "visible frame tooltip"
            return None
        # Java 779 data_component_type IDs. Hiding the whole tooltip would
        # also erase the custom name and lore.
        assert added in (2, 3), (slot, added)
        name = None
        lore = []
        hidden = set()
        for _ in range(added):
            component = self.var()
            if component == 6:  # custom_name
                name = self.tag()
            elif component == 11:  # lore
                length = self.var()
                assert 0 < length <= 20, (slot, length)
                for _ in range(length):
                    line = self.tag()
                    extra = line.get("extra", [])
                    rendered = line["text"] + "".join(span["text"] for span in extra)
                    if "/vm " in rendered:
                        assert len(extra) == 2 and extra[0]["color"] == "green", line
                        assert extra[0]["text"] in ("/vm toggle", "/vm stop", "/vm help", "/vm limit",
                                                   "/vm admin help", "/vm admin add", "/vm admin max_blocks",
                                                   "/vm admin extended_max", "/vm preview"), line
                        assert extra[1]["color"] == line["color"], line
                    lore.append(rendered)
            elif component == 18:  # tooltip_display
                assert self.take(2) == b"\x01\x00", "button tooltip disabled"
                count = self.var()
                assert 0 < count < 100
                hidden = {self.var() for _ in range(count)}
                assert len(hidden) == count
            else:
                raise AssertionError((slot, component))
        assert name and name["text"] and name.get("bold") and lore, (slot, name, lore)
        label = name["text"].split(" - ")[0]
        expected = {"Break Speed": {72}, "Hold Sneak": {16, 48, 59},
                    "Tool Reserve": {75}, "Minimum Reserve": {75},
                    "Require Enchantment": {46}}
        assert not {6, 11} & hidden, (label, hidden)
        # Protocol 779 item IDs. Check navigation icons as well as their labels.
        if slot == 36:
            assert item == 1032, (label, item)  # arrow
        elif label in ("Next Page", "Previous Page"):
            assert item == 1468, (label, item)  # spectral_arrow
        if "Proposed Settings" in lore:
            assert not hidden, (label, hidden)  # preset summary uses plain paper
        elif label in expected:
            assert hidden == expected[label], (label, hidden)
        if label in ("Mode", "Block Limit", "Food Efficiency"):
            assert not hidden, (label, hidden)
        return name["text"], lore


class _Screen:
    def __init__(self, client):
        self.client = client
        self.forward = client.handle
        self.window = None
        self.title = ""
        self.cells = []
        self.state = 0
        self.opens = self.contents = 0

    def handle(self, packet, body):
        self.forward(packet, body)
        read = _Reader(body)
        if packet == 61:  # open_screen
            self.opens += 1
            self.window = read.var()
            menu_type = read.var()
            title = read.tag()
            self.title = title if isinstance(title, str) else title["text"]
            assert self.window and menu_type == 4, (self.title, menu_type)
            self.cells = []
        elif packet == 18 and read.var() == self.window:
            self.window = None
            self.cells = []
        elif packet == 19 and read.var() == self.window:  # container_set_content
            self.state = read.var()
            self.contents += 1
            count = read.var()
            assert count == 45 + 36, (self.title, count)
            self.cells = [read.cell(i) for i in range(45)]
        elif packet == 21 and read.var() == self.window:  # container_set_slot
            self.state = read.var()
            slot, = struct.unpack(">h", read.take(2))
            if self.cells and 0 <= slot < 45:
                self.cells[slot] = read.cell(slot)

    def expect(self, header):
        self.client.wait(4, lambda: self.cells and self.cells[4], header)
        assert self.title == "VeinMiner" and self.opens == 1
        self.check(4, header)

    def _pickup(self, slot, button, state):
        # PICKUP with an empty predicted slot map and empty hashed cursor,
        # as in Calcite's src/test/cal_1447.calx.
        self.client.send(18, _vint(self.window) + _vint(state) + struct.pack(">hbBBB", slot, button, 0, 0, 0))

    def click(self, slot, header, button=0):
        assert self.cells[slot], (slot, self.title)
        old, opens, state = self.window, self.opens, self.state
        cells = self.cells.copy()
        self._pickup(slot, button, state)
        # A new open_screen recenters the cursor even if the window ID is reused.
        self.client.wait(4, lambda: self.opens != opens or self.window != old or
                         (self.state != state and self.cells != cells),
                         f"{header} slot {slot} in-place edit")
        assert (self.window, self.opens, self.title) == (old, opens, "VeinMiner"), (
            slot, old, self.window, self.opens, header)
        self.check(4, header)

    def unchanged(self, slot, stale_state=None):
        old, opens, contents = self.window, self.opens, self.contents
        cells = self.cells.copy()
        if stale_state is not None:
            assert stale_state != self.state
        self._pickup(slot, 0, self.state if stale_state is None else stale_state)
        self.client.wait(2, lambda: self.contents > contents, "current window resync")
        self.client.wait(.15)
        assert (self.window, self.opens) == (old, opens), (slot, old, self.window, self.opens)
        assert self.cells == cells, (slot, "unexpected edit on resync")

    def check(self, slot, name, value=None):
        cell = self.cells[slot]
        assert cell and cell[0] == name, (slot, name, cell)
        if value is not None:
            assert cell[1][0] == value, (slot, value, cell)
        return cell[1]

    def spaced(self, page, pages, back):
        for row in (9, 18, 27):
            for col in (2, 4, 6):
                assert self.cells[row + col] is None, (self.title, page, row + col)
        self.check(36, back)
        if page > 1:
            self.check(42, "Previous Page")
        else:
            assert self.cells[42] is None
        if page < pages:
            self.check(44, "Next Page")
        else:
            assert self.cells[44] is None


def suggestions(c, line):
    """Check what a 779 client would insert, including the replacement range."""
    forward = c.handle
    replies = []
    request = getattr(c, "_suggest_id", 0) + 1
    c._suggest_id = request

    def handle(packet, body):
        forward(packet, body)
        if packet != 16:
            return
        r = _Reader(body)
        if r.var() != request:
            return
        start, length, count = r.var(), r.var(), r.var()
        assert start + length <= len(line) and count <= 100, (start, length, count)
        options = set()
        for _ in range(count):
            word = r.take(r.var()).decode()
            assert r.take(1) == b"\0"
            options.add(line[:start] + word + line[start+length:])
        replies.append(options)

    c.handle = handle
    try:
        payload = line.encode()
        c.send(15, _vint(request) + _vint(len(payload)) + payload)
        c.wait(3, lambda: bool(replies), f"tab {line!r}")
        return replies[0]
    finally:
        c.handle = forward


def check_regular(c, peer):
    """Test permissions and the effective regular cap on a real second client."""
    menu = _Screen(peer)
    peer.handle = menu.handle
    try:
        c.cmd("vm admin max_blocks 4")
        c.verify("")
        peer.cmd("vm reset", "vm help", "vm limit 5", "vm")
        menu.expect("VeinMiner")
        menu.check(33, "Quick Commands")
        menu.check(12, "Block Limit", "- 4 of 4 Blocks.")
        assert any(b"Choose 2 to 4 blocks." in m for m in peer.messages)
        assert any(b"limit 2-4" in m and b"admin" not in m for m in peer.messages)
        menu.click(12, "VeinMiner")
        menu.check(12, "Block Limit", "- 2 of 4 Blocks.")
        menu.click(12, "VeinMiner", button=1)
        menu.check(12, "Block Limit", "- 4 of 4 Blocks.")
        menu.unchanged(33)
        menu.click(22, "Your Tools")
        menu.click(10, "Pickaxes")
        menu.click(36, "Your Tools")
        menu.click(36, "VeinMiner")
        menu.check(33, "Quick Commands")
        peer.send(19, _vint(menu.window))
        # Calcite drops commands past this player's share of the plugin tick budget.
        for command in ("vm admin instant off", "veinminer admin max_blocks 64", "vm suggest"):
            peer.cmd(command)
            peer.wait(.1)
        peer.wait(3, lambda: sum(b"Requires veinminer.admin" in m for m in peer.messages) >= 3,
                  "three admin command denials")
        for alias in ("vm", "veinminer"):
            root = f"/{alias} "
            opts = suggestions(peer, root)
            assert root+"mode" in opts and not {root+"admin", root+"suggest"} & opts, opts
            assert not suggestions(peer, root+"admin ")
            assert suggestions(peer, root+"limit ") == {root+f"limit {n}" for n in range(2, 5)}
        print("PASS regular player cap, menu, direct and alias denial, hidden admin completions", flush=True)
    finally:
        peer.handle = menu.forward
        c.cmd("vm admin reset")
        c.verify("")
        peer.cmd("vm reset")
    assert "/vm limit 32" in suggestions(peer, "/vm limit ")


def check_families(menu):
    blocks = "Block Families"
    count = int(menu.check(25, "Block Families")[0].split()[1])
    assert 24 < count <= 64, count
    pages = (count + 11) // 12
    menu.click(25, blocks)
    seen = set()
    for page in range(1, pages + 1):
        menu.check(4, "Block Families", f"Page {page} of {pages}")
        menu.spaced(page, pages, "Server Settings")
        n = min(12, count - len(seen))
        for slot in GRID[:n]:
            cell = menu.cells[slot]
            assert cell and cell[0] not in seen, (page, slot, cell)
            seen.add(cell[0])
        assert all(menu.cells[slot] is None for slot in GRID[n:])
        if page == 1:
            menu.check(10, "Coal Ore - ON")
            menu.click(10, blocks)
            menu.check(10, "Coal Ore - OFF")
            menu.click(10, blocks)
            menu.check(10, "Coal Ore - ON")
        if page == 2:
            # A click on the same slot of another page must update its own family.
            label, state = menu.cells[10][0].rsplit(" - ", 1)
            assert state in ("ON", "OFF")
            menu.click(10, blocks)
            menu.check(10, label + (" - OFF" if state == "ON" else " - ON"))
            menu.click(10, blocks)
            menu.check(10, f"{label} - {state}")
        if page < pages:
            menu.click(44, blocks)
    assert len(seen) == count
    for page in range(pages - 1, 0, -1):
        menu.click(42, blocks)
        menu.check(4, "Block Families", f"Page {page} of {pages}")
    menu.check(10, "Coal Ore - ON")
    menu.click(36, "Server Settings")
    menu.check(4, "Server Settings", "Page 1 of 2")
    print(f"PASS {count} unique families over {pages} spaced pages and page-local toggles", flush=True)


def check_worlds(menu):
    c, server, worlds = menu.client, "Server Settings", "Worlds"
    menu.check(34, "Worlds", "")
    menu.click(34, worlds)
    header = menu.check(4, "Worlds", "Page 1 of 1")
    assert "• New worlds start ON." in header, header
    menu.spaced(1, 1, server)
    names = ("Overworld", "The Nether", "The End")
    for slot, name in zip(GRID, names):
        lore = menu.check(slot, name + " - ON")
        assert any("Current World" in row for row in lore) == (name == "Overworld"), lore
    assert all(menu.cells[slot] is None for slot in GRID[3:])
    # Turn one world off without touching the others or the current one.
    menu.click(12, worlds)
    menu.check(12, "The Nether - OFF")
    menu.check(10, "Overworld - ON")
    c.cmd("vm admin status")
    c.wait(.3)
    assert any("Excluded Worlds: minecraft:the_nether" in msg for msg in c.chat), c.chat
    menu.click(12, worlds)
    menu.check(12, "The Nether - ON")
    menu.click(36, server)
    print("PASS worlds page toggles each world and marks the current one", flush=True)


def check_named_commands(c):
    """Commands named in menus must open or print what the text promises."""
    # Let the budget spent by the last test's commands recover first.
    c.wait(1)
    menu = _Screen(c)
    c.handle = menu.handle
    try:
        for command, header in (("vm admin worlds", "Worlds"), ("vm admin world", "Worlds"),
                                ("vm admin family", "Block Families"), ("vm admin", "Server Settings")):
            before = menu.opens
            c.cmd(command)
            c.wait(4, lambda: menu.opens > before and menu.cells and menu.cells[4], command)
            menu.check(4, header)
            c.send(19, _vint(menu.window))
            menu.window = None
            c.wait(.2)
        for command, promise in (("vm admin help", "Server Settings: /vm admin <key> <value>"),
                                 ("vm help", "Mode: /vm mode"), ("vm admin status", "Worlds: All")):
            c.messages.clear()
            c.cmd(command)
            c.wait(4, lambda: any(promise in msg for msg in c.chat), command)
        c.wait(.25)
        assert {"/vm admin world minecraft:the_nether", "/vm admin world minecraft:the_end"} <= suggestions(c, "/vm admin world ")
        c.messages.clear()
        c.cmd("vm admin world minecraft:nowhere")
        c.wait(4, lambda: any("Unknown world minecraft:nowhere." in msg for msg in c.chat), "unknown world")
        # The current world really stops and starts chaining.
        c.setup()
        # One at a time: the host drops commands past the player's budget.
        c.wait(.3)
        c.cmd("vm mode always")
        c.wait(.3)
        c.cmd("vm admin world minecraft:overworld")
        c.wait(.3)
        c.fixture()
        c.dig()
        c.result("world turned off", 1)
        c.cmd("vm admin world minecraft:overworld")
        c.wait(.3)
        c.fixture()
        c.dig()
        c.result("world turned back on", 3)
        print("PASS commands named in menus do what the text says", flush=True)
    finally:
        c.handle = menu.forward
        c.cmd("vm admin reset", "vm reset")
        c.verify("")


def check_chests(c):
    """Requires default server rules, an idle player and veinminer.admin."""
    personal, server = "VeinMiner", "Server Settings"
    menu = _Screen(c)
    c.handle = menu.handle
    try:
        c.cmd("vm reset", "vm")
        menu.expect(personal)
        mode = menu.check(11, "Mode - Sneak")
        assert mode == ["", "• Sneak - Sneak to start a vein.", "• Always - Mine without sneaking.",
                        "• Off - Mine one block at a time.", "", "Left / Right Click to Cycle"], mode
        menu.check(12, "Block Limit", "- 32 of 32 Blocks.")
        menu.check(13, "Tool Reserve", "- 1 Use.")
        footing = menu.check(14, "Footing - ON")
        assert " ".join(footing[1:-2]) == "Keeps the vein from removing the block beneath your feet.", footing
        assert all(len(row.split()) > 1 for row in footing[1:-2]), footing
        feedback = menu.check(15, "Mining Feedback - ON")
        assert feedback[0] == feedback[-2] == "" and feedback[-1] == "Click to Toggle"
        assert feedback[1:-2] == ["Shows a count and stop reason above your hotbar."]
        previous = menu.state
        menu.click(15, personal)
        menu.check(15, "Mining Feedback - OFF")
        menu.unchanged(15, stale_state=previous)
        menu.click(15, personal)
        menu.check(15, "Mining Feedback - ON")
        print("PASS same-window updates reject stale client state and accept the next click", flush=True)
        assert menu.check(29, "Restore Defaults")[-1] == "Click to Reset"
        stop = menu.check(31, "Stop Mining", "Current Vein Only")
        assert "• Your mode stays the same." in stop and "• A queued break can still finish." in stop
        assert stop[-1] == "Click to stop this vein."
        menu.check(33, "Server Settings")
        menu.unchanged(4)
        menu.unchanged(29)
        menu.unchanged(31)
        print("PASS header, unchanged reset and stop keep the window open", flush=True)
        for value in ("Always", "OFF", "Sneak"):
            menu.click(11, personal)
            assert menu.check(11, "Mode - " + value)[0] == ""
        menu.click(13, personal, button=1)
        menu.check(13, "Tool Reserve - OFF", "")
        menu.click(13, personal)
        menu.check(13, "Tool Reserve", "- 1 Use.")
        print("PASS player chest, item lore, mode cycle and reserve off/on", flush=True)
        personal_cells = menu.cells.copy()
        previous = menu.state
        menu.click(33, server)
        menu.unchanged(12, stale_state=previous)
        menu.check(4, "Server Settings", "Page 1 of 2")
        menu.spaced(1, 2, "Personal Settings")
        assert all(menu.cells[slot] for slot in GRID)
        menu.check(10, "Vein Mining - ON")
        menu.check(16, "Search Radius", "- 16 Blocks.")
        menu.check(19, "Player Block Cap", "- 32 Blocks.")
        menu.check(21, "Extended Cap", "- 32 Blocks.")
        # Large ranges use common totals. Wrap at the upper bound in both directions.
        menu.click(21, server)
        menu.check(21, "Extended Cap", "- 40 Blocks.")
        menu.click(21, server, button=1)
        menu.check(21, "Extended Cap", "- 32 Blocks.")
        menu.check(12, "Break Speed - Instant", "")
        menu.unchanged(11)
        for value in ("Normal", "Instant"):
            menu.click(12, server)
            menu.check(12, "Break Speed - " + value, "")
        menu.check(25, "Block Families")
        menu.click(44, server)
        menu.check(4, "Server Settings", "Page 2 of 2")
        menu.spaced(2, 2, "Personal Settings")
        menu.check(12, "Food Efficiency", "- 4 Blocks per Point.")
        menu.check(16, "Instant XP - OFF", "")
        menu.click(16, server)
        menu.check(16, "Instant XP - ON", "")
        menu.click(16, server)
        menu.check(16, "Instant XP - OFF", "")
        menu.check(19, "Minimum Reserve - OFF", "")
        menu.click(19, server)
        menu.check(19, "Minimum Reserve", "- 1 Use.")
        menu.click(19, server, button=1)
        menu.check(19, "Minimum Reserve - OFF", "")
        print("PASS inline choices, separate quantities and hidden vanilla item details", flush=True)
        menu.click(42, server)
        menu.check(28, "Hold Sneak - OFF")
        menu.click(28, server)
        menu.check(28, "Hold Sneak - ON")
        menu.click(36, personal)
        assert "• Sneak - Hold sneak while mining." in menu.check(11, "Mode - Sneak")
        menu.click(33, server)
        menu.click(28, server)
        # Separate the GUI click burst from a fresh chat-completion request.
        # Calcite charges both to the same per-player tick allowance.
        c.wait(.25)
        assert "/vm admin" in suggestions(c, "/vm ")
        assert suggestions(c, "/veinminer a") == {"/veinminer admin", "/veinminer axes"}
        assert {"/vm admin max_blocks", "/vm admin instant_xp"} <= suggestions(c, "/vm admin ")
        assert suggestions(c, "/vm admin instant_xp ") == {"/vm admin instant_xp on", "/vm admin instant_xp off"}
        assert suggestions(c, "/vm admin ho") == {"/vm admin hold_sneak", "/vm admin hoes"}
        assert suggestions(c, "/vm admin hold_sneak ") == {"/vm admin hold_sneak on", "/vm admin hold_sneak off"}
        for key in ("max_blocks", "extended_max"):
            command = "/vm admin " + key + " "
            assert {command + "1000", command + "2000"} <= suggestions(c, command)
            # The upper bound stops 2001-2009. Vanilla omits a suggestion that
            # already matches the typed text, so complete it from a prefix.
            assert suggestions(c, command + "200") == {command + "2000"}
            assert not suggestions(c, command + "2001")
        assert "/vm admin radius 16" in suggestions(c, "/vm admin radius ")
        print("PASS live owner suggestions, aliases, cap boundaries, toggles and Sneak lore", flush=True)
        c.cmd("vm admin max_blocks 12")
        c.wait(.2)
        # Old snapshot must refresh without toggling the requested speed.
        menu.click(12, server)
        menu.check(12, "Break Speed - Instant", "")
        menu.check(19, "Player Block Cap", "- 12 Blocks.")
        menu.click(19, server)
        menu.check(19, "Player Block Cap", "- 13 Blocks.")
        c.cmd("vm admin status")
        c.wait(4, lambda: any("Player Block Cap: 13 | Extended Cap: 32" in msg for msg in c.chat), "changed cap in status")
        c.cmd("vm admin extended_max 2000")
        c.wait(.2)
        menu.click(21, server)  # refresh the stale menu
        menu.check(21, "Extended Cap", "- 2000 Blocks.")
        menu.click(21, server)
        menu.check(21, "Extended Cap", "- 2 Blocks.")
        menu.click(21, server, button=1)
        menu.check(21, "Extended Cap", "- 2000 Blocks.")
        check_worlds(menu)
        print("PASS stale click rejected, command/menu sync and world exclusion", flush=True)
        check_families(menu)
        menu.click(44, server)
        menu.click(25, "Restore File Settings?")
        assert {i for i, cell in enumerate(menu.cells) if cell} == {4, 20, 24, 36}
        menu.click(20, server)
        menu.click(25, "Restore File Settings?")
        menu.click(36, server)
        menu.click(25, "Restore File Settings?")
        menu.click(24, server)
        menu.check(4, "Server Settings", "Page 2 of 2")
        menu.click(42, server)
        menu.check(19, "Player Block Cap", "- 32 Blocks.")
        menu.click(36, personal)
        menu.check(11, "Mode - Sneak")
        assert menu.cells == personal_cells
        for entry, scope, back in ((22, "Your Tools", personal), (23, "Server Tools", server)):
            if back == server:
                menu.click(33, server)
            menu.click(entry, scope)
            root_cells = menu.cells.copy()
            for slot, kind in zip(GRID, ("Pickaxes", "Axes", "Shovels", "Hoes", "Swords")):
                menu.click(slot, kind)
                menu.click(36, scope)
                assert menu.cells == root_cells
            menu.click(36, back)
            if back == server:
                menu.click(36, personal)
            assert menu.cells == personal_cells
        print("PASS one window through all personal and server tool pages and Back", flush=True)
        print("PASS spaced owner pages, Instant/Normal toggle, restore and back", flush=True)
    finally:
        c.handle = menu.forward
        if menu.window:
            c.send(19, _vint(menu.window))
        c.cmd("vm reset")
        c.verify("")
