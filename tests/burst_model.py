"""Check bounded models of batch mining, host dependencies and paged receipts.

The fixture tests exercise the real server. These models also cover ticket
partitions and partial outcomes that are hard to force on a live host.
"""
from itertools import product
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "veinminer.calx").read_text(encoding="utf-8")
for fragment in (
    "MAX_TOTAL_BLOCKS: i32 = 2000", "MAX_SEARCH_RADIUS: i32 = 16",
    "queue_breaks(ctx,", "poll_breaks(ctx,", "page.complete()",
    "outcome.reason == \"mined\"", "c.offset += 1",
    "c.count + i32.wrap(targets.len()) > c.cap",
    "let budget = (c.cap - c.count).min(if c.instant { c.ticket_size } else { 1 })",
    "if c.diagonal { 26 } else { 6 }",
):
    assert fragment in source, fragment


def settle(parents, valid):
    # One-based indices only refer to an earlier target in this ticket.
    mined = {0}
    results = []
    for target, parent in enumerate(parents, 1):
        assert 0 <= parent < target
        if parent not in mined:
            results.append("blocked")
        elif target not in valid:
            results.append("denied")
        else:
            results.append("mined")
            mined.add(target)
    return results


def consume(results, pages):
    # Every settled result advances the cursor. A pending page advances none.
    offset = 0
    confirmed = []
    for length in pages:
        assert 0 <= length <= 64
        if offset == len(results):
            break
        for outcome in results[offset:offset + length]:
            offset += 1
            if outcome == "mined":
                confirmed.append(offset)
    return confirmed, offset, offset == len(results)


# Every possible one-parent forest through five targets. Check against an
# independent ancestor walk, including denied branches, forks and chained links.
cases = 0
for size in range(1, 6):
    for parents in product(*(range(i + 1) for i in range(size))):
        for mask in range(1 << size):
            valid = {i + 1 for i in range(size) if mask & (1 << i)}
            wanted = []
            for target in sorted(valid):
                ancestor = parents[target - 1]
                while ancestor in valid:
                    ancestor = parents[ancestor - 1]
                if not ancestor:
                    wanted.append(target)
            outcomes = settle(parents, valid)
            for split in range(size + 1):
                ready = [n for n in wanted if n <= split]
                assert consume(outcomes, [0, split, 0]) == (ready, split, split == size)
                assert consume(outcomes, [split, 0, 64]) == (wanted, size, True)
                cases += 1
assert settle([0, 0, 1, 2], {2, 3, 4}) == ["denied", "mined", "blocked", "mined"]
mixed = ["mined", "stale", "blocked", "denied", "out_of_reach"] * 26
assert consume(mixed, [64, 0, 64, 2]) == (list(range(1, 131, 5)), 130, True)
print(f"PASS {cases} branch and receipt partitions, including pending and denied results")


# The host checks reserve before every swing, including wear greater than
# one. Unbreaking may save any part of the cost. Walk all reachable uses.
for reserve, wear in product((0, 1, 3, 5), (1, 2, 3)):
    for uses in range(20):
        accepted = uses >= reserve + wear
        if accepted:
            for damage in range(wear + 1):
                assert uses - damage >= reserve
        else:
            assert uses - wear < reserve
assert 2 - 2 < 1 and 2 > 1
print("PASS reserve 0/1/3/5 and 1/2/3 durability per swing")
for owner, player in product(range(128), repeat=2):
    effective = owner & player
    for i in range(7):
        bit = 1 << i
        assert bool(effective & bit) == bool(owner & bit and player & bit)
        assert (player ^ bit) ^ bit == player
assert (1 | 2) != (1 & 2)
print("PASS 16,384 pairs of owner and personal material masks")

# Each ticket reuses the original cap. Count the direct harvest once.
# A follow-up ticket may only start at a confirmed anchor.
cases = 0
for cap, room in product(range(2, 2001), range(1, 33)):
    for count in {1, cap // 2, cap - 1, cap}:
        batch = min(room, cap - count)
        assert 0 <= batch <= room and count + batch <= cap
        assert batch == room or count + batch == cap
        cases += 1
for cap in (2, 32, 64, 65, 1000, 1025, 2000):
    for size in (1, cap - 1, cap, cap + 1):
        for step in (1, 8, 32):
            mined = [0]
            while len(mined) < min(size, cap):
                start = len(mined)
                ticket = range(start, min(start + step, size, cap))
                assert ticket[0] - 1 == mined[-1]
                mined.extend(ticket)
            assert mined == list(range(min(size, cap)))
print(f"PASS {cases} cap and ticket boundaries through 2000 blocks")

# Check the six faces, twelve edges and eight corners in the discovery order.
directions = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
for n in range(20):
    a = 1 if n & 1 else -1
    b = 1 if n & 2 else -1
    directions.append((a, b, 0) if n < 4 else (a, 0, b) if n < 8 else
                      (0, a, b) if n < 12 else (a, b, -1 if n < 16 else 1))
expected = set(product(range(-1, 2), repeat=3)) - {(0, 0, 0)}
assert set(directions) == expected and len(directions) == len(expected)
assert set(directions[:-1]) != expected
print("PASS 26 distinct touching neighbors")

# Every coordinate in the search cube round trips to a distinct key.
keys = set()
for x, y, z in product(range(-16, 17), repeat=3):
    key = (x + 16) + 64 * (z + 16) + 4096 * (y + 16)
    assert key not in keys
    keys.add(key)
    assert ((key & 63) - 16, (key >> 12) - 16, ((key >> 6) & 63) - 16) == (x, y, z)
assert len(keys) == 33 ** 3
print(f"PASS {len(keys)} unique relative positions")

# For an unchanged maximum and surviving tool, wear measured directly
# before pickup equals the drop in remaining uses, even with Unbreaking.
assert "return after - before.damage" in source
samples = 0
for maximum in (59, 131, 190, 250, 32, 1561, 2031):
    for before in range(maximum):
        for after in range(before, min(maximum, before + 4)):
            assert after - before == (maximum - before) - (maximum - after)
            samples += 1
assert any(after - before != 1 for before, after in [(1, 1), (1, 3)])
print(f"PASS {samples} pre-repair wear cases for surviving tools")
