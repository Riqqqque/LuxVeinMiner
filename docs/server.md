# Running Lux VeinMiner

[Home](../README.md) · [Player commands](players.md#command-reference) · [Build instructions](../CONTRIBUTING.md#build-the-plugin)

## Installation

Stop the server and back up your world and plugin data. Use Minecraft Java 26.4.1, protocol 779, and [Calcite acc7ed48](https://github.com/ellipog/calcite/commit/acc7ed480ae6ff7799f16458ad22f9a99a6490c3) with plugin API 1.5.

Use the matching Calcite build and Wasmtime sidecar. Copy [the built archive](../CONTRIBUTING.md#build-the-plugin) from `dist/veinminer.calcite` to the server’s `plugins/` directory. The bundle contains a manifest and the portable Wasm plugin. Merge this explicit grant into `plugins/capabilities.toml` before starting the server.

```toml
[plugins.veinminer]
grant = ["mine_as_player", "protect_mining", "world_write"]
```

The two mining grants are mandatory, including for trusted plugins. Virtual chest slots and food changes use world_write. Calcite can deny mining if a protection handler repeatedly faults. Check the logs before opening a server to players.

Start Calcite and look for **Lux VeinMiner ready** in the server log. Join in survival, type `/vm status`, then test two touching ores with a suitable pickaxe. Keep the test fixture off production servers.

## Permissions

Player permission `veinminer.use` defaults to everyone. `veinminer.admin` defaults to operators and enables server controls and the held-block suggestion command. Grant `veinminer.extended` to a group to use the separate `extended_max` cap. It defaults to nobody.

A server owner can additionally set one lowercase `owner_uuid` in the file on an authenticated server. This grants only VeinMiner administration. This independent grant also works when a permission provider denies the node. Leave it blank on offline servers and when a permissions plugin should have sole control. Access to player commands still requires veinminer.use.

## Optional enchantment

By default everyone with permission can use VeinMiner without an enchantment. The archive contains its enchantment and the additive enchanting-table tag. No player download or world datapack install is needed.

- A **trusted native runtime** on a platform included in the archive loads the embedded data at server startup. The Windows x64 build contains Wasm and a Windows x64 native library. Choosing native trust gives the plugin access to the server process. Review the plugin before making that decision.
- For **sandboxed Wasm**, ordinary mining works with the bundle and grants alone. To make the enchantment available, copy the archive's `data/` folder to `plugins/veinminer/data/` once before startup. Do not duplicate these definitions in the world's datapacks.
- Keep the data installed while enchanted tools exist. Removing a registry entry can prevent existing items from decoding. The gameplay switch changes the requirement immediately. It does not remove the enchantment from the registry or the randomized table pool. Test a compatible tool with `/enchant @s veinminer:vein_miner 1` as an operator.

## Bedrock

Bedrock forms use the optional Bedrock Identity `bedrock_ui` service. That integration requires Bridge, Identity, and an explicit UI allowlist entry for veinminer. Forms are offered only when both verified and available flags are present. Java or unknown sessions use the chest. Commands remain available. The forms path has not been verified on a physical Bedrock client.

## Configuration and reloads

Edit the generated `plugins/veinminer/config.toml`. Reload with `/calcite plugin reload veinminer` as a level-four operator, or restart your test server. The owner chest and commands modify the same saved server rules immediately. Calcite permits writing file defaults only at load. In-game edits survive restarts and reloads while the file is unchanged. Editing the file, even its comments, and reloading replaces the saved overrides after validation. Use `/vm admin reset` or the confirmation screen to restore the last valid file. Look for the ready message in the server log. Rules take effect only after validation. If VeinMiner rejects the settings during reload, it keeps the previous mining rules and drops the file-only admin grant until a valid file loads. Without valid rules, mining stays disabled.

| Key | Default and range |
| --- | --- |
| `enabled`, `instant` | Both true. Turning the plugin off also turns off reserve protection. |
| `instant_xp` | False. Collect vein XP immediately with Mending when enabled. |
| `hold_sneak` | False. Require continued sneaking in Sneak mode when enabled. Always mode is unaffected. |
| `hunger`, `hunger_cost` | False, 4. Charge one food point per 1–16 confirmed extra breaks. Vanilla exhaustion still applies. |
| `enchant`, `ancient_debris` | Both false. Require the enchantment or allow debris. |
| `reserve`, `sound` | Owner minimum 0, plus an audible warning by default. |
| `feedback`, `footing` | Allow personal summaries by default. Force footing protection only if enabled. Reserve alerts stay visible. |
| `excluded_worlds`, `disabled` | Empty lists. Exclude dimensions or exact family strings. |
| `max_blocks`, `extended_max` | 32 each, inclusive, 2–64. The extended permission selects `extended_max` directly, even when it is lower than `max_blocks`. |
| `interval` | Normal mode uses 2 ticks between requests, 1–20 |
| `radius` | 6 blocks from the origin, 1–6. The server also checks player reach. |
| `worlds` | `["*"]` for all, or dimension names such as `["minecraft:overworld"]` |
| `families` | Up to 64 groups of 1–16 comma-separated block IDs. No spaces or repeated IDs. |

Use `/vm admin status` for the live values and `/vm admin help` for syntax. For example, `/vm admin hold_sneak on`, `/vm admin instant off`, `/vm admin interval 4`, `/vm admin hunger on`, `/vm admin max_blocks 24` or `/vm admin enchant on`. For a world list use `/vm admin worlds minecraft:overworld,minecraft:the_nether` or `/vm admin worlds *`. Setting a new list clears exclusions. The owner chest toggles the current dimension.

Use `/vm admin add <ids>`, `/vm admin remove <ids>` or `/vm admin family <ids>` for a comma-separated group. The family command toggles an existing group. The chest lists the groups and lets you enable or disable them. Type custom IDs in a command or the file.

The default ore families pair regular and deepslate coal, copper, iron, gold, diamond, lapis, redstone and emerald. Nether gold and quartz are separate families. A custom `families` array replaces the list. Review custom entries carefully. For example, `["minecraft:diamond_ore,minecraft:deepslate_diamond_ore"]` enables only diamonds. Keep ancient debris out of that array and use its dedicated switch.

## Tools and materials

Open **My Tools** in `/vm` for personal preferences. The server administrator uses **Tool Settings** in `/vm admin`. Pick a category, then choose any combination of the seven materials. Enable All and Disable All apply to that category. A locked material stays unavailable even if a player asks for it by command. Personal choices persist, and become effective only while the server permits them.

Use `pickaxes`, `axes`, `shovels`, `hoes` or `swords` as the setting name. Each accepts `all`, `off` or a comma-separated list. Supported materials are `wooden`, `stone`, `copper`, `iron`, `golden`, `diamond` and `netherite`. For example, `/vm admin pickaxes diamond` restricts pickaxes to diamond, `/vm admin axes copper,iron,diamond` permits three axe materials and `/vm axes off` disables axe chaining for just you.

All five classes start enabled on a fresh installation. To allow only diamond pickaxes, set these values in `plugins/veinminer/config.toml`.

```toml
pickaxes = "diamond"
axes = "off"
shovels = "off"
hoes = "off"
swords = "off"
```

Fresh configs include 60 families. Examples include ores, logs and Nether stems, dirt and clay, leaves and hay, cobwebs and bamboo. Different tree species stay separate. Chaining follows shared faces within the configured radius, mining reach and cap, including matching blocks placed by a player. Check your builds before enabling large groups. A server upgrading with an explicit `families` list retains that list. Add new groups deliberately, for example `/vm admin add minecraft:oak_log`.

Tool suitability uses Java 26.4.1 vanilla block tags and the sword's cobweb rule for every member of a family. Calcite still checks drops, tier and reach. This build of API 1.5 does not implement live tag lookup, so pack changes to those tags are outside this snapshot. Regenerate it with `python tools/tool_blocks.py <official-26.4.1-server.jar>`.

## XP and Mending

By default, XP drops as ordinary orbs. Toggle **Instant XP** on the second page of Server Settings to collect XP immediately, at either break speed. Calcite applies Mending first and awards the remaining XP. VeinMiner asks for this on the first harvest when it finds a connected vein, then on committed breaks matching its pending targets. A lone block, an ineligible start and unrelated orbs keep normal behavior. If Calcite cannot route the XP it leaves ordinary drops in place.

## Optional server features

Open **Server Settings → Next Page → Feature Settings**. The same controls accept `/vm admin <key> <value>`. Use Tab for choices. For example, `/vm admin completion on` enables the completion chime and `/vm admin preview_limit 8` limits visible markers. The sample bell in Preferences plays a warning tone on left click and a completion tone on right click.

Edit [features.toml](../features.toml) in `plugins/veinminer/files/` and reload with `/calcite plugin reload veinminer`. A changed, valid file replaces feature overrides. An unchanged file preserves in-game changes. A rejected edit retains the previous settings. Use `/vm admin features reset` to review a restore of those defaults separately from mining rules.

| Keys | Values |
| --- | --- |
| `languages`, `statistics`, `preview`, `presets`, `completion` | Use on/off in commands and true/false in TOML. Completion starts off. |
| `preview_limit`, `preview_cooldown` | 1–16 markers, 10–200 ticks. Defaults are 12 and 30. |
| `particle` | Choose happy_villager, end_rod, crit, glow or wax_on with the `minecraft:` prefix. |
| `warning_tone`, `finish_tone` | Registered sound IDs. The chest cycles through six choices. |
| `volume`, `pitch` | 0–100% and 50–200%. Personal volume scales server volume. The Reserve Sound rule still controls warnings. |

Customize the three profile tables at the bottom of the file. Selecting a profile or typing `/vm admin preset hardcore` opens a review. Only confirmation changes the player and extended caps, speed, interval, hunger, food efficiency, minimum reserve and Instant XP. Tool policies, permissions, allowed worlds and personal settings stay saved. Editing a profile does not apply it automatically.

## Backups and recovery

Calcite saves server rules and optional features in `plugins-data/veinminer/global.dat`. Preferences, hunger progress and lifetime totals live in `plugins-data/veinminer/players/` by player UUID. The records participate in world saves and recovery. No database setup or credentials are required. Branding and language changes leave these records and the plugin ID alone.

For a consistent backup, stop the server cleanly and copy the world, `plugins-data/veinminer/`, `plugins/veinminer/` and the installed plugin bundle together. Keep permissions and capability grants with the server backup. Restore matching files together while stopped. Avoid editing the binary records.

If an upgrade fails, shut down the server, restore the matching bundle, world, data and configuration from your backup, then restart and check `/vm status` before reopening the server.
