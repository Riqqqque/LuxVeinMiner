# Integration fixture

These tests make real survival breaks through a protocol 779 client. They modify a disposable world, run operator commands, reload config and change player inventory. Keep the fixture separate from any world you care about.

The package build also runs `tests/mining.calx` with the plugin source in a temporary module. This checks configuration bounds, menu cycling, coordinate packing, neighbor order and simulated receipts without starting a server. No test entry point goes into the release.

## Windows fixture layout

- Use a Windows x64 Calcite executable at `build/stock08/calcite.exe` from f2e78580 or a later commit. The reload tests use `/plugin reload`, which older builds lack. Upstream’s `ci-server-release.exe` also works. Set `CALCITE_CI_ROLE=server` in the environment first, or it runs as a test suite. Supply its matching Wasmtime sidecar, vanilla data and a clean working directory.
- Use a fresh `build/fixture/` working directory with a flat world, peaceful difficulty, `server-ip=127.0.0.1`, `server-port=25579`, `online-mode=false`, `enforce-secure-profile=false`, `spawn-protection=0`, `command-spam-threshold-seconds=1000`, `network-compression-threshold=-1` and space for two players. Keep auto-update, RCON and query off. Set `heartbeat=false` and `chunk-workers=1` in calcite.properties.
- Give the offline test identity VeinProbe level 4 on this fixture only. Its offline UUID is `7bc772a7-dead-3b04-994d-cd42b2518e42`. VeinPeer stays unprivileged. VeinAccess temporarily receives the plugin-only owner grant to test revocation on the fixture.
- Put the assembled `veinminer.calcite` in the fixture's plugins directory and use its default config. The sandbox fixture uses `plugins/veinminer/data/` copied from the archive's data directory for enchantment tests. The trusted Windows native test uses the bundled copy alone.
- Compile `fixtures/veinguard.calx` as a separate test plugin against the same full SDK. It needs the same dependency and unsafe-module allowlist as the root calx.toml with the package name changed to veinguard. The Windows command is `calx build --release --plugin --plugin-interrupt --safe-only --cpu x86-64-v2 veinguard.calx -o veinguard.dll`. Install this local test DLL and `fixtures/veinguard.toml` only on the fixture. It vetoes (10, 100, 8) and logs successful operations. The host requires the mining grant for that listener even though the fixture never submits a break.
- In the fixture only, use these grants in `plugins/capabilities.toml`.

```toml
[plugins.veinminer]
grant = ["mine_as_player", "mine_from_origin", "protect_mining", "world_write"]
tick-budget-ms = 25
[plugins.veinguard]
grant = ["protect_mining", "mine_as_player"]
```

## Run

From the project root, run `python -I -B tests/run.py --disposable` with the fixture stopped. The runner starts and stops only its own child processes. The first run also checks owner access removal after a rejected file, file reset and valid reload. It tests policy, reloads, stale blocks, timeout and disconnect, then saves a two-block preference. The second verifies it after restart, exercises mining, Shift release at both speeds, both chests, title and lore formatting, reset confirmation, stale clicks, non-admin caps, alias denial and tab replacement ranges, and audits unique operations and tick spacing in both speed modes. The final session checks status, help, permissions, tools, invalid input and exact label formatting for both aliases. It decodes the chat components and checks the colors of labels, values, toggles and separators. See `build/advanced-server.log`, `build/final-server.log` and `build/messages-server.log`.

The first timed harvest uses the ordinary break speed. Later tests raise the survival speed attribute to isolate chaining. Reward checks cover drop counts, XP level bounds, tool wear and Silk Touch exclusions. Random enchantment checks cover legal bounds, not a distribution study. Server logs are local and should stay outside source control.

## Optional suites

Run a single suite from the project root with the same stopped fixture. For example, to check XP delivery and Mending, run

```sh
python -I -B tests/run.py --disposable --suite materials_xp
```

| Suite | Checks |
| --- | --- |
| `languages` | Nine client locales, regional fallback, custom names, literal text and invalid edits |
| `tools_policy` | Tool classes, material restrictions, axe enchanting and sword durability |
| `enchant` | Turning Require Enchantment off and on: held, stored, boxed and dropped items lose and regain Vein Miner with their other data unchanged |
| `materials_xp` | Menu navigation, Mending, XP isolation and repairs between breaks |
| `preview` | Occlusion, cooldowns and player-only markers |
| `features` | Preferences, presets, language pages and statistics, including a second session after restart |
| `batches` | Dense veins, preview swings, branch ordering and movement with or without the origin grant |
| `max_cap` | A 64-block multi-ticket vein, including tool damage and stats |
| `pacing` | Server ticks between first and last harvest in both speed modes |
| `stock_safety` | Diagonal ores, protection, stale bridges, tool changes, reserve, simultaneous players and walking away |
| `stock_regression` | Player and operator access, help, XP delivery, ordinary orb pickup and Mending |
| `stock_large` | Unique harvest IDs, tool uses, stats and client block updates for 32, 1,000 and 2,000 coal ores |

Use `--suite stock_large --size 32` to select one size. The 1,000 and 2,000 cases are stress tests. They require the full requested harvest to finish inside Calcite’s original 200-tick window. A configured cap alone cannot guarantee that. At the default `ticket_size = 8` they stop at 801 blocks, so expect both to fail unless you raise the ticket size and tick budget. Keep the fixture’s tick budget and ticket size with any timing results.

Run `--suite batches` first with the grants above. To check ordinary reach, stop the fixture and remove only `mine_from_origin` from the VeinMiner grants. Run the same suite again, then restore the grant before other suites. The test reads the fixture’s capabilities file and checks the exact blocks, durability and feedback expected in each mode.

Start each suite with the current default block families and language files. Logs go to `build/`. Keep them local. The fixture scripts change blocks and player inventories.

On a real Java client, verify that a green command fills the input without running it. Check that options, page arrows and Back leave the pointer in place. Repeat as an ordinary player and confirm Server Settings is absent.
