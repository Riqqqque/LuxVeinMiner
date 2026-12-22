"""Guard the public name, player-facing defaults and compatibility identifiers."""
from pathlib import Path
import json
import runpy
from tempfile import TemporaryDirectory
import sys
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def check(folder, archive=None):
    manifest = (folder / "plugin.toml").read_bytes()
    meta = tomllib.loads(manifest.decode())
    package = tomllib.loads((folder / "calx.toml").read_text("utf8"))["package"]
    assert meta["id"] == package["name"] == "veinminer"
    assert meta["name"] == "Lux VeinMiner"
    assert meta["version"] == package["version"]
    source = (folder / "veinminer.calx").read_text("utf8")
    assert f'@plugin(id: "veinminer", name: "Lux VeinMiner", version: "{meta["version"]}")' in source
    assert "pub struct LuxVeinMiner {" in source
    assert all("Lux" not in line or any(marker in line for marker in
               ("@plugin(", "pub struct LuxVeinMiner", "Lux VeinMiner ready.")) for line in source.splitlines())
    settings = tomllib.loads((folder / "lang/settings.toml").read_text("utf8"))
    assert settings["display_name"] == "VeinMiner"
    for locale in settings["locales"]:
        language = (folder / "lang" / (locale + ".toml")).read_text("utf8")
        assert "Lux VeinMiner" not in language
        assert "%name%" in tomllib.loads(language)["help_title"]
    with TemporaryDirectory() as temp:
        runpy.run_path(str(folder / "tools/build.py"))["languages"](Path(temp) / "bundled.calx")
    data = folder / "datapack/veinminer/data"
    enchant = json.loads((data / "veinminer/enchantment/vein_miner.json").read_text("utf8"))
    assert len(set(enchant["supported_items"])) == 35
    tag = json.loads((data / "minecraft/tags/enchantment/in_enchanting_table.json").read_text("utf8"))
    assert not tag["replace"] and "veinminer:vein_miner" in tag["values"]
    if archive:
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            packaged = tomllib.loads(z.read("plugin.toml").decode())
            listing = packaged.pop("directory", None)
            assert packaged == meta
            if listing is not None:
                for field in ("description_file", "translations_file"):
                    name = listing[field]
                    assert z.read(name) == (folder / "store" / name).read_bytes()
            assert z.read("plugin.wasm").startswith(b"\x00asm")
            for path in data.rglob("*.json"):
                assert z.read(path.relative_to(data.parent).as_posix()) == path.read_bytes()
    print("PASS Lux VeinMiner", meta["version"], "with VeinMiner defaults in", len(settings["locales"]), "locales")


if __name__ == "__main__":
    check(ROOT, sys.argv[1] if len(sys.argv) > 1 else None)
