# Contributing to Lux VeinMiner

For a bug, start with the smallest layout that reproduces it. Two ores that touch only at a corner and two that share a face have different results in 0.7.1. Include the exact tool and enchantments, what you did, the count you expected and what appeared above the hotbar. Search [existing issues](https://github.com/Riqqqque/LuxVeinMiner/issues) before opening a new one.

Keep player identifiers, addresses, access keys, entire logs and world saves out of public reports. Trim screenshots to the relevant controls and redact names. For an idea, describe the player or operator problem and how you would check the result.

## Build the plugin

Use Git, Python 3.11 or newer, [Calx](https://calxlang.com/guide/install/) and LLVM's `wasm-ld` on your PATH. The tested compiler revision is `a0c585549dca`. Use the matching [Calcite build instructions](https://github.com/ellipog/calcite/blob/acc7ed480ae6ff7799f16458ad22f9a99a6490c3/docs/guide/start.md#build-calcite) and its Wasmtime sidecar for the test server.

From a directory with room for both checkouts, build the pinned server and plugin. These commands use Windows PowerShell. On Linux, omit `.exe` and use `python3` if needed.

```powershell
git clone https://github.com/Riqqqque/LuxVeinMiner.git
git clone https://github.com/ellipog/calcite.git
cd calcite
git checkout --detach acc7ed480ae6ff7799f16458ad22f9a99a6490c3
calx build --release src/calcite.calx -o server/calcite.exe
cd ../LuxVeinMiner
python tools/build.py ../calcite ../calcite/server/calcite.exe
python -I -B tests/branding.py dist/veinminer.calcite
```

`tools/build.py` exports the pinned SDK from Git to a temporary directory, checks formatting and types, validates language keys and placeholders, then packs and reopens the archive. The output is `dist/veinminer.calcite`. It includes the portable Wasm plugin, enchantment data and a native library on Windows or Linux x64 builds. The native target requires x86-64-v2. See the [operator guide](docs/server.md) for installation.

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
| Artwork | `art/draw.py` uses Pillow. Check the small icon and cropped banner, then update `art/alt.json` if needed. |

Keep pull requests focused. Preserve the `veinminer` ID, existing save data, permission names and command aliases. Mining changes must use Calcite’s player break checks and count only confirmed operations. Check that denials, stale blocks and two players mining the same target cannot award duplicate drops.
