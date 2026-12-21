"""Build a portable, server-only Lux VeinMiner archive from the pinned Calcite SDK."""
import argparse
import io
import json
import re
import tomllib
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "acc7ed480ae6ff7799f16458ad22f9a99a6490c3"
SDK = "02eb04e59e6f8546a441d4346f46d17c2dc3f6b8"


def languages(dest, root=ROOT):
    """Validate and embed editable defaults for both plugin runtimes."""
    folder = root / "lang"
    settings = (folder / "settings.toml").read_text(encoding="utf-8")
    locales = tomllib.loads(settings)["locales"]
    source = {code: (folder / f"{code}.toml").read_text(encoding="utf-8") for code in locales}
    english = tomllib.loads(source["en_us"])
    quote = lambda v: json.dumps(v, ensure_ascii=False)
    lines = ["module bundled", "", "pub fn template(code: String) -> String {", "    return match code {"]
    for code, raw in source.items():
        catalog = tomllib.loads(raw)
        if catalog.keys() != english.keys():
            raise ValueError(f"{code} language keys differ: {catalog.keys() ^ english.keys()}")
        for key, text in catalog.items():
            tokens = lambda v: sorted(re.findall(r"%[a-z_]+%", v))
            if (not text.strip() or len(text.encode()) > 320 or tokens(text) != tokens(english[key])
                    or any(c in text for c in "\r\n§{}")):
                raise ValueError(f"Check {code}.{key}")
        lines.append(f'        "{code}" => String({quote(raw)}),')
    features = (root / "features.toml").read_text(encoding="utf-8")
    tomllib.loads(features)
    lines += [f'        "features" => String({quote(features)}),',
              f'        "settings" => String({quote(settings)}),', '        _ => String(),', '    }', '}',
              '', 'pub fn english(key: String) -> String {', '    return match key {']
    lines += [f'        "{key}" => String({quote(value)}),' for key, value in english.items()]
    lines += ['        _ => String(),', '    }', '}']
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(repo, server, calx):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    tree = git("rev-parse", PIN + ":plugins/sdk").decode().strip()
    if tree != SDK:
        raise RuntimeError("Unexpected SDK tree")
    base = ROOT / "build"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as work:
        temp = Path(work)
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", tree))) as archive:
            archive.extractall(temp / "sdk")
        src = temp / "src"
        src.mkdir()
        languages(src / "bundled.calx")
        bundle = temp / "veinminer"
        bundle.mkdir()
        for name in ["calx.toml", "veinminer.calx", "tool_blocks.calx"]:
            shutil.copyfile(ROOT / name, src / name)
        shutil.copyfile(ROOT / "plugin.toml", bundle / "plugin.toml")
        module = bundle / "plugin.wasm"
        for args in (["fmt", "--check", "veinminer.calx"], ["check", "veinminer.calx"],
                     ["build", "--release", "--target", "wasm32", "--safe-only",
                      "veinminer.calx", "-o", str(module)]):
            subprocess.run([calx, *args], cwd=src, check=True)
        names = ["plugin.toml", "plugin.wasm",
                 "data/veinminer/enchantment/vein_miner.json",
                 "data/minecraft/tags/enchantment/in_enchanting_table.json"]
        for name in names[2:]:
            dest = bundle / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "datapack/veinminer" / name, dest)
        # Calcite only auto-loads embedded data for a trusted native runtime.
        # Compile outside the bundle so symbols and import libraries stay local.
        if platform.machine().lower() in ("amd64", "x86_64") and platform.system() in ("Windows", "Linux"):
            target = "windows-x64.dll" if platform.system() == "Windows" else "linux-x64.so"
            native = temp / target
            subprocess.run([calx, "build", "--release", "--plugin", "--plugin-interrupt",
                            "--safe-only", "--cpu", "x86-64-v2", "veinminer.calx",
                            "-o", str(native)], cwd=src, check=True)
            (bundle / "native").mkdir()
            shutil.copyfile(native, bundle / "native" / target)
            names.append("native/" + target)
        subprocess.run([server, "--pack-plugin", bundle.name], cwd=temp, check=True)
        output = temp / "veinminer.calcite"
        with zipfile.ZipFile(output) as packed:
            if sorted(packed.namelist()) != sorted(names) or any(
                    packed.read(name) != (bundle / name).read_bytes() for name in names):
                raise RuntimeError("Unexpected archive contents")
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        shutil.copyfile(output, dist / output.name)
        print(dist / output.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Local Calcite Git checkout with the pinned commit")
    parser.add_argument("server", type=Path, help="Matching Calcite executable")
    parser.add_argument("--calx", default="calx")
    args = parser.parse_args()
    build(args.repo.resolve(), args.server.resolve(), args.calx)
