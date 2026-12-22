"""Exercise the packaged plugin on a prepared, disposable loopback fixture."""
import argparse
from pathlib import Path
import runpy
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1] / "build"
FIXTURE = BASE / "fixture"


def suite(client, logname, *options):
    live = BASE / "live.log"
    with live.open("wb") as log:
        host = subprocess.Popen([BASE / "stock08/calcite.exe"], cwd=FIXTURE, stdin=subprocess.PIPE,
                                stdout=log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        try:
            for _ in range(300):
                time.sleep(.1)
                if host.poll() is not None:
                    raise RuntimeError("Calcite exited during startup")
                msg = live.read_text(errors="replace")
                if "Plugin Host/ERROR" in msg:
                    raise RuntimeError("Fixture plugin failed to load")
                if "[veinminer] Lux VeinMiner ready" in msg and "Loaded plugin veinguard " in msg:
                    break
            else:
                raise RuntimeError("Fixture startup timeout")
            subprocess.run([sys.executable, "-I", "-B", "-u", Path(__file__).with_name(client),
                            "--disposable", *options], check=True, timeout=180)
        finally:
            if host.poll() is None:
                host.stdin.write(b"stop\n")
                host.stdin.flush()
                host.wait(timeout=40)
            (BASE / logname).write_bytes(live.read_bytes())
    if host.returncode:
        raise RuntimeError("Calcite stopped abnormally")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disposable", required=True, action="store_true")
    extras = ("batches", "enchant", "features", "languages", "materials_xp", "max_cap", "pacing", "preview", "tools_policy",
              "stock_safety", "stock_regression", "stock_large")
    parser.add_argument("--suite", choices=("core", *extras), default="core")
    parser.add_argument("--size", type=int, choices=(32, 1000, 2000), help="Run one stock_large shape")
    args = parser.parse_args()
    if args.size and args.suite != "stock_large":
        parser.error("--size requires --suite stock_large")
    cfg = (FIXTURE / "server.properties").read_text().splitlines()
    if not {"server-ip=127.0.0.1", "server-port=25579", "online-mode=false"}.issubset(cfg):
        raise SystemExit("Expected the local disposable test fixture on port 25579")
    if args.suite != "core":
        suite(args.suite + ".py", args.suite + "-server.log", *(["--size", str(args.size)] if args.size else []))
        if args.suite == "features":
            suite("features.py", "restore-server.log", "--restore")
        sys.exit(0)
    suite("advanced.py", "advanced-server.log")
    suite("client.py", "final-server.log", "--port", "25579", "--check-saved",
          "--veto", "--race", "--interruptions")
    runpy.run_path(str(Path(__file__).with_name("advanced.py")))["audit"](BASE / "final-server.log")
    suite("messages.py", "messages-server.log")
