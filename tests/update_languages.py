"""Check that updates add keys without rewriting customized wording."""
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    originals = {}
    for path in (root / "lang").glob("*.toml"):
        text = b'# Keep this comment\r\nmode = "My Mode"\r\n'
        if path.name == "settings.toml":
            text = b'display_name = "The Copper Mine"\n'
        originals[path.name] = text
        (folder / path.name).write_bytes(text)
    custom = folder / "fr_ca.toml"
    custom.write_bytes(b'language_name = "Sample"')
    run = [sys.executable, "-I", "-B", root / "tools/update_languages.py", folder]
    assert b"9 files would change" in subprocess.check_output(run)
    assert all((folder / name).read_bytes() == data for name, data in originals.items())
    assert b"9 files updated" in subprocess.check_output(run + ["--apply"])
    for name, data in originals.items():
        revised = (folder / name).read_bytes()
        if name == "settings.toml":
            assert revised == data
            continue
        assert revised.startswith(data)
        expected = tomllib.loads((root / "lang" / name).read_text("utf8"))
        expected["mode"] = "My Mode"
        assert tomllib.loads(revised.decode()) == expected
    assert custom.read_bytes() == b'language_name = "Sample"'
    assert b"0 files updated" in subprocess.check_output(run + ["--apply"])
print("PASS dry run, comments, custom text, settings, nine complete catalogs and repeat upgrade")
