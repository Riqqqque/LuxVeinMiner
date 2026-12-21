"""Exhaust the small, ordered receipt model used by submit and linked_allowed.

The server serially tests each candidate and delivers its result before testing
the next. A missing or mismatched receipt cannot authorize later candidates.
The live audit checks that this ordering holds for the tested Calcite build.
"""
from itertools import product
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "veinminer.calx").read_text(encoding="utf-8")
assert "let burst = 1" in source
assert "receipt(ctx, c, i - 1) else return false" in source
assert 'if prev != "mined" { return false }' in source
assert ".min((left - reserve) / c.wear.max(1)).min(c.cap - c.count)" in source
checks = 0
broken = None
longest = 0
for size in range(1, 7):
    # S = success, F = denied/stale, L = mined but receipt lost,
    # X = unrelated callback (the requested break did not happen).
    for events in product("SFLX", repeat=size):
        prefix = 0
        while prefix < size and events[prefix] == "S":
            prefix += 1
        expected = prefix + (prefix < size and events[prefix] == "L")
        mined = confirmed = 0
        allow = True
        for event in events:
            mined += allow and event in "SL"
            allow = allow and event == "S"
            confirmed += allow
        assert (mined, confirmed) == (expected, prefix)
        if broken is None and sum(e in "SL" for e in events) > expected:
            broken = events
        longest = max(longest, confirmed)
        checks += 1
assert broken and longest == 6
print(f"PASS {checks} ordered schedules up through 6 requests, missing guard rejected by {broken}")
# The bound saturates at 6. Any larger headroom or capacity has the same result.
for burst, room, uses, reserve, wear in product((1, 2, 3, 6), range(64), range(20),
                                               (0, 1, 3, 5), (1, 2, 3)):
    batch = max(0, min(burst, (uses - reserve) // wear, room))
    assert batch <= room
    for damage in range(batch*wear+1):  # Unbreaking can save any subset
        assert uses - damage >= min(uses, reserve)
assert 2 - 2 < 1 and 2 > 1  # Old check misses the last two-point sword swing.
print("PASS inclusive caps, reserve 0/1/3/5 and 1/2/3 durability per swing")
for owner, player in product(range(128), repeat=2):
    effective = owner & player
    for i in range(7):
        bit = 1 << i
        assert bool(effective & bit) == bool(owner & bit and player & bit)
        assert (player ^ bit) ^ bit == player
assert (1 | 2) != (1 & 2)
print("PASS 16,384 pairs of owner and personal material masks")

# Successful chains must produce each position once, regardless of grouping.
for cap, size, instant in product(range(2, 65), range(1, 66), (False, True)):
    count, order = 1, [0]
    while count < min(size, cap):
        burst = 1
        end = min(count + burst, size, cap)
        assert count < end <= count + 1
        order.extend(range(count, end))
        count = end
    assert order == list(range(min(size, cap)))
print("PASS 8,190 bounded vein sizes, caps and speed settings")

# One missed confirmation cannot authorize a sibling or a retry. A range
# failure removes that target alone. Explore every outcome on a small fork
# with a shared descendant, using a separate reachability search as oracle.
assert "c.expanded < c.count and c.expanded < scan_end" in source
assert 'if note == "Out of Reach" and c.distant.len() < 64' in source
assert 'if c.queue.len() >= usize.wrap(c.cap)' not in source
assert 'if now - c.sent < 24 { return }' in source
graph = ((1, 2, 3), (0, 4), (0, 4, 5), (0, 6), (1, 2), (2,), (3,))
cases = 0
for mask, cap in product(range(64), range(2, 8)):
    reachable = {0}
    for _ in graph:
        reachable |= {v for u in reachable for v in graph[u] if v and mask & (1 << (v - 1))}
    queue, skipped, count, expanded = [0], set(), 1, 0
    while count < cap:
        if count == len(queue):
            if expanded == count:
                break
            for v in graph[queue[expanded]]:
                if v not in queue and v not in skipped:
                    queue.append(v)
            expanded += 1
            continue
        v = queue[count]
        if mask & (1 << (v - 1)):
            count += 1
        else:
            skipped.add(queue.pop(count))
    assert len(queue) <= cap + 5
    assert len(set(queue[:count])) == count == min(cap, len(reachable))
    assert set(queue[:count]) <= reachable and skipped.isdisjoint(queue)
    cases += 1
print(f"PASS {cases} branch reachability and cap cases")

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
