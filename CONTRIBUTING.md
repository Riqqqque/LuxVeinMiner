# Contributing to Lux VeinMiner

For a bug, start with the smallest layout that reproduces it. For a diagonal mining issue, give the relative positions of the blocks and say whether you walked away. Include the server’s search radius and whether it granted `mine_from_origin`. Tell us which tool and enchantments you used, the count you expected and what appeared above the hotbar. Search [existing issues](https://github.com/Riqqqque/LuxVeinMiner/issues) before opening a new one.

Keep player identifiers, addresses, access keys, entire logs and world saves out of public reports. Trim screenshots to the relevant controls and redact names. For an idea, describe the player or operator problem and how you would check the result.

## Build the plugin

Use Git, Python 3.11 or newer, [Calx](https://calxlang.com/guide/install/) and LLVM's `wasm-ld` on your PATH. The pinned server specifies a minimum compiler revision of `a0c585549dca`. Use the matching [Calcite build instructions](https://github.com/ellipog/calcite/blob/f2745aea894762857d184b3581dc98bcad87c323/docs/guide/start.md#build-calcite) and its Wasmtime sidecar for the test server.

From a directory with room for both checkouts, build the pinned server and plugin. These commands use Windows PowerShell. On Linux, omit `.exe` and use `python3` if needed.

```powershell
git clone https://github.com/Riqqqque/LuxVeinMiner.git
git clone https://github.com/ellipog/calcite.git
cd calcite
git checkout --detach f2745aea894762857d184b3581dc98bcad87c323
calx build --release src/calcite.calx -o server/calcite.exe
cd ../LuxVeinMiner
python tools/build.py ../calcite ../calcite/server/calcite.exe
python -I -B tests/branding.py dist/veinminer.calcite
```

`tools/build.py` exports the pinned SDK from Git to a temporary directory, runs the compiled mining checks, checks formatting and types, validates language keys and placeholders, then packs and reopens the archive. The output is `dist/veinminer.calcite`. It includes the portable Wasm plugin, enchantment data and a native library on Windows or Linux x64 builds. The native target requires x86-64-v2. See the [operator guide](docs/server.md) for installation.

If Git cannot resolve the SDK tree, make sure the Calcite checkout includes the full pinned commit. A source ZIP lacks the Git objects the builder reads. If Calx is outside PATH, pass `--calx` with an absolute path to the compiler.

## Check a change

Run these checks from the plugin root with Python 3.11 or newer. They use the standard library and need no server.

```sh
python -I -B tests/branding.py
python -I -B tests/burst_model.py
python -I -B tests/update_languages.py
```

For gameplay changes, also build the package and run the relevant [disposable server tests](tests/README.md). Include the exact commands and results in your pull request. Explain anything you could not test.

## Where to work

| Change | Files and checks |
| --- | --- |
| Mining, permissions or menus | `veinminer.calx`, [survival fixture](tests/README.md) |
| Translation | [Language guide](lang/README.md), matching locale TOML, packaging and language tests |
| Feature defaults | `features.toml`, [server guide](docs/server.md), feature suite |
| Tool suitability | Regenerate `tool_blocks.calx` with `tools/tool_blocks.py` and a local official Java 26.4.1 server JAR. Keep the JAR out of Git. |
| Artwork | `art/draw.py` uses Pillow and Bricolage Grotesque. Set `CALCITE_FONTS` to `site/src/app/fonts` in a Calcite checkout. Check the small icon and cropped banner, then update `art/alt.json` if needed. |

Keep pull requests focused. Preserve the `veinminer` ID, existing save data, permission names and command aliases.

For mining changes, follow [Calcite’s API 1.6 event guide](https://github.com/ellipog/calcite/blob/f2745aea894762857d184b3581dc98bcad87c323/docs/plugins/events.md). Start only from a direct harvest. Queue exact block states with `queue_breaks` and poll the returned ticket with `poll_breaks`. Advance the offset for every returned outcome and count only matching `mined` results. An empty page can mean the work is still pending. Never retry a submitted block because a result is missing.

Check that a denied or changed block cannot connect a branch to more ore. Test a separate branch, two players racing for a block, tool changes, and an ordinary walk away from the vein. Teleporting cancels origin reach and tests a different case.
