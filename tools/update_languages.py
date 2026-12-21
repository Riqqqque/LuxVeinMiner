"""Append missing bundled translations without rewriting server wording or settings."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import tomllib


def updates(folder):
    source = Path(__file__).resolve().parents[1] / "lang"
    if not (folder / "settings.toml").is_file():
        raise ValueError("Expected the installed plugins/veinminer/files/lang directory")
    for path in sorted(source.glob("*.toml")):
        dest = folder / path.name
        if path.name == "settings.toml" or not dest.is_file() or dest.is_symlink():
            continue
        original = dest.read_bytes()
        text = original.decode("utf8")
        existing = tomllib.loads(text)
        defaults = tomllib.loads(path.read_text("utf8"))
        missing = [key for key in defaults if key not in existing]
        if not missing:
            continue
        lines = ["", "", "# Added by the VeinMiner language update"]
        lines += [f"{k} = {json.dumps(defaults[k], ensure_ascii=False)}" for k in missing]
        newline = "\r\n" if "\r\n" in text else "\n"
        revised = text + newline.join(lines + [""])
        if tomllib.loads(revised) != defaults | existing or len(revised.encode()) > 49152:
            raise ValueError(f"Review {path.name} manually before updating")
        yield dest, original, revised.encode(), len(missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--apply", action="store_true", help="Write changes. Default is a dry run.")
    args = parser.parse_args()
    changes = list(updates(args.folder))
    for dest, original, revised, count in changes:
        print(f"{dest.name} +{count} keys")
        if args.apply:
            with NamedTemporaryFile(dir=dest.parent, delete=False) as stream:
                tmp = Path(stream.name)
                stream.write(revised)
            try:
                if dest.read_bytes() != original:
                    raise ValueError(f"{dest.name} changed during the update")
                tmp.replace(dest)
            finally:
                tmp.unlink(missing_ok=True)
    print(f"{len(changes)} files {'updated' if args.apply else 'would change'}")


if __name__ == "__main__":
    main()
