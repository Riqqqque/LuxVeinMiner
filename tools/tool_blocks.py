"""Rebuild the exact vanilla tool membership lists from a local 26.4.1 server jar."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1])
if hashlib.sha1(path.read_bytes()).hexdigest() != "20079a472e74225dc17f924ae69eb7710b372f58":
    raise ValueError("Expected the official Java 26.4.1 server jar")
with zipfile.ZipFile(path) as bundle:
    raw = bundle.read("META-INF/versions/26.4.1/server-26.4.1.jar")
jar = zipfile.ZipFile(io.BytesIO(raw))


def tag(name):
    ids = set()
    for value in json.loads(jar.read("data/minecraft/tags/block/" + name + ".json"))["values"]:
        target = value.replace("minecraft:", "")
        ids.update(tag(target[1:]) if target.startswith("#") else [target])
    return ids


groups = [tag("mineable/" + kind) for kind in ["pickaxe", "axe", "shovel", "hoe"]]
groups.append(tag("sword_efficient") | tag("sword_instantly_mines") | {"cobweb"})
assert list(map(len, groups)) == [563, 304, 40, 33, 28]
lines = [
    "// From Java 26.4.1 block tags and the vanilla sword component. See tools/tool_blocks.py.",
    "// The pinned host does not implement id_in_tag. Match whole IDs only.",
    "module tool_blocks", "",
    "pub fn accepts_tool(kind: i32, id: String) -> bool {",
    '    if not id.starts_with("minecraft:") or id.contains(",") { return false }',
    '    let key = id[10..id.len()]',
    '    let target = ",{key},"',
    '    return match kind {',
]
for index, group in enumerate(groups):
    lines.append(f'        {index} => String(",{",".join(sorted(group))},").contains(target),')
lines.extend(["        _ => false,", "    }", "}"])
(root / "tool_blocks.calx").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
