# Running Lux VeinMiner

[Home](../README.md) · [Player commands](players.md#command-reference) · [Build instructions](../CONTRIBUTING.md#build-the-plugin)

## Installation

Stop the server and back up your world and plugin data. Lux VeinMiner 0.8.0 targets Minecraft Java 26.4.1, protocol 779, and [Calcite f2745aea](https://github.com/ellipog/calcite/commit/f2745aea894762857d184b3581dc98bcad87c323). It is tested on [nightly-2026-12-22](https://github.com/ellipog/calcite/releases/tag/nightly-2026-12-22). Use that nightly or a later one. The nightly from December 21, 2026 (b612bf9) and earlier builds refuse to load the plugin.

The quickest way to install is `/plugin install veinminer` from the [Calcite plugin store](https://calcitemc.com/plugins/veinminer). To install your own build, copy [the built archive](../CONTRIBUTING.md#build-the-plugin) from `dist/veinminer.calcite` to the server’s `plugins/` directory. The bundle contains a manifest and the portable Wasm plugin. Merge this entry into `plugins/capabilities.toml` before starting the server.

```toml
[plugins.veinminer]
grant = ["mine_as_player", "mine_from_origin", "protect_mining", "world_write"]
tick-budget-ms = 25
```

`tick-budget-ms = 25` lets VeinMiner ride out short pauses on a busy server. Grant `mine_as_player` for the extra breaks and `protect_mining` for the tool reserve. Virtual chest slots and food changes use `world_write`. `mine_from_origin` lets players walk away. To keep ordinary reach checks, remove it from `grant` and add `deny = ["mine_from_origin"]`. Newer Calcite builds grant requested capabilities by default, so leaving it out is not enough. With `require-trusted-plugins=true`, the mining grants must be listed even for trusted plugins. Restart Calcite after changing capabilities.

On an upgrade, keep your existing data and configuration. Check `/vm admin status` after starting the server. An older six-block search radius still limits discovery even with the new grant. Use `/vm admin radius 16` to expand it. Review your block families before increasing the radius or caps, especially around player builds.

Start Calcite and look for **Lux VeinMiner ready** in the server log. Join in survival, type `/vm status`, then test two touching ores with a suitable pickaxe. Keep the test fixture off production servers.

## Permissions

Player permission `veinminer.use` defaults to everyone. `veinminer.admin` defaults to operators and enables server controls and the held-block suggestion command. Grant `veinminer.extended` to a group to use the separate `extended_max` cap. It defaults to nobody.

A server owner can additionally set one lowercase `owner_uuid` in the file on an authenticated server. This grants only VeinMiner administration. This independent grant also works when a permission provider denies the node. Leave it blank on offline servers and when a permissions plugin should have sole control. Access to player commands still requires veinminer.use.

## Optional enchantment

By default everyone with permission can use VeinMiner without an enchantment. The archive contains its enchantment and the additive enchanting-table tag. No player download or world datapack install is needed.

- A **trusted native runtime** on a platform included in the archive loads the embedded data at server startup. The Windows x64 build contains Wasm and a Windows x64 native library. Choosing native trust gives the plugin access to the server process. Review the plugin before making that decision.
- For **sandboxed Wasm**, ordinary mining works with the bundle and grants alone. To make the enchantment available, copy the archive's `data/` folder to `plugins/veinminer/data/` once before startup. Do not duplicate these definitions in the world's datapacks.
- Keep the data installed while enchanted tools exist. Removing a registry entry can prevent existing items from decoding. `/vm admin enchant` changes the requirement immediately. It does not remove the enchantment from the registry or the randomized table pool. Test a compatible tool with `/enchant @s veinminer:vein_miner 1` as an operator.

### Turning the requirement on and off

Turning `enchant` off hides the Vein Miner enchantment on items. Turning it on brings it back with the same level. The level is kept in the item's own custom data under `veinminer:hidden`, so it follows the item through chests, trades and restarts. Other enchantments and item data stay the same.

- Online players' inventories change within about a second. Players who were away change when they join.
- Items stored in chests, barrels, ender chests and other containers change after a player takes them out and closes the container. Shulker boxes and bundles change with everything inside them. Dropped items change when picked up.
- Items on display, such as in item frames or on armor stands, keep the enchantment until a player takes them.
- The enchanting table can still offer Vein Miner while the requirement is off. The enchantment is then hidden once the table is closed. For servers that never use it, leave out the `data/` folder.
- Merging tools or books in an anvil can lose a hidden enchantment on the item that is used up.
- Turn the requirement on and let players collect their items before removing the plugin. Without it, hidden enchantments stay hidden.

## Bedrock

Bedrock forms use the optional Bedrock Identity `bedrock_ui` service. That integration requires Bridge, Identity, and an explicit UI allowlist entry for veinminer. Forms are offered only when both verified and available flags are present. Java or unknown sessions use the chest. Commands remain available. The forms path has not been verified on a physical Bedrock client.

## Configuration and reloads

Edit the generated `plugins/veinminer/config.toml`. Reload with `/plugin reload veinminer` as a level-four operator (`/calcite plugin reload veinminer` on older builds), or restart your test server. The owner chest and commands modify the same saved server rules immediately. Calcite permits writing file defaults only at load. In-game edits survive restarts and reloads while the file is unchanged. Editing the file, even its comments, and reloading replaces the saved overrides after validation. Use `/vm admin reset` or the confirmation screen to restore the last valid file. Look for the ready message in the server log. Rules take effect only after validation. If VeinMiner rejects the settings during reload, it keeps the previous mining rules and drops the file-only admin grant until a valid file loads. Without valid rules, mining stays disabled.

| Key | Default and range |
| --- | --- |
| `enabled`, `instant` | Both true. Turning the plugin off also turns off reserve protection. |
| `instant_xp` | False. Collect vein XP immediately with Mending when enabled. |
| `hold_sneak` | False. Require continued sneaking in Sneak mode when enabled. Always mode is unaffected. |
| `hunger`, `hunger_cost` | False, 4. Charge one food point per 1–16 confirmed extra breaks. Vanilla exhaustion still applies. |
| `enchant` | False. Require the enchantment. Off [hides it on items](#turning-the-requirement-on-and-off). |
| `ancient_debris` | True. Mine ancient debris as its own family. |
| `reserve`, `sound` | Owner minimum 0, plus an audible warning by default. |
| `feedback`, `footing` | Allow personal summaries by default. Force footing protection only if enabled. Reserve alerts stay visible. |
| `excluded_worlds`, `disabled` | Empty lists. Exclude dimensions or exact family strings. |
| `max_blocks`, `extended_max` | Both default to 32. Choose 2–2,000 including the first break. [Large veins](#limits-and-break-speed) can run out of time before they reach a high cap. The extended permission selects `extended_max` directly, even when it is lower than `max_blocks`. |
| `interval` | Normal mode waits at least 2 ticks between requests by default. Choose 1–20 ticks. |
| `ticket_size` | File only. Defaults to 8. Choose 1–32 extra blocks per Instant batch. This controls how much work the plugin submits at once. |
| `radius` | 16 by default. Choose 1–16 blocks measured from the center of the first block in three dimensions. |
| `worlds` | `["*"]` for all, or dimension names such as `["minecraft:overworld"]`. In game, use the Worlds page under Server Settings, `/vm admin worlds`, or toggle one with `/vm admin world minecraft:the_nether`. The page lists the three vanilla dimensions, configured worlds and custom ones players have visited. |
| `families` | Up to 64 groups of 1–16 comma-separated block IDs. No spaces or repeated IDs. |

Use `/vm admin status` for the live values and `/vm admin help` for syntax. For example, `/vm admin hold_sneak on`, `/vm admin instant off`, `/vm admin interval 4`, `/vm admin hunger on`, `/vm admin max_blocks 24` or `/vm admin enchant on`. For a world list use `/vm admin worlds minecraft:overworld,minecraft:the_nether` or `/vm admin worlds *`. Setting a new list clears exclusions. The owner chest toggles the current dimension.

Use `/vm admin add <ids>`, `/vm admin remove <ids>` or `/vm admin family <ids>` for a comma-separated group. The family command toggles an existing group. The chest lists the groups and lets you enable or disable them. Type custom IDs in a command or the file.

The default ore families pair regular and deepslate coal, copper, iron, gold, diamond, lapis, redstone and emerald. Nether gold, nether quartz and ancient debris are separate families. A custom `families` array replaces the list. Review custom entries carefully. For example, `["minecraft:diamond_ore,minecraft:deepslate_diamond_ore"]` enables only diamonds. Keep ancient debris out of that array. Turn it off with `ancient_debris = false` or `/vm admin ancient_debris off`. Configs written by older versions keep their saved `false` until you change it.

## Limits and break speed

The server cap sets the highest value a player can choose. To allow 64 blocks for regular players and 1,000 for a group, run `/vm admin max_blocks 64` and `/vm admin extended_max 1000`. Grant the group `veinminer.extended` through your permissions provider. A member can then run `/vm limit 1000`. Increasing a cap leaves existing personal limits unchanged.

**Instant** queues several targets together. **Normal** sends one target at a time with a delay. Both use [Calcite’s ordered mining batches](https://github.com/ellipog/calcite/blob/f2745aea894762857d184b3581dc98bcad87c323/docs/plugins/events.md). Calcite processes up to 32 requested breaks per tick across all players and plugins. It rotates through players and can queue up to 2,048 batch targets per player and 4,096 total. Those are shared server limits. A 32-block vein can span several ticks.

VeinMiner waits for each batch to settle before it submits another. With the default `ticket_size` of 8, a compact 32-block vein took 7 ticks in testing, and no vein can pass about 800 blocks in the available time.

To clear veins faster, set `ticket_size = 16` in `config.toml`. This finished a 32-block vein in 3 ticks even at Calcite’s default 10 ms plugin budget. Use 32 only with the recommended `tick-budget-ms = 25`. At 10 ms, a 32-block vein stopped early with **Break Denied**.

With that budget, 32 per batch cleared a 32-block vein on the next tick. A 1,000-block vein finished with 16 per batch, while 32 sometimes left a few blocks behind. No tested setup finished 2,000 blocks. Results depend on your hardware, other plugins and other players mining, so test on your own server before raising player caps.

Calcite also limits each plugin call in real time, to four times its budget and at least 50 ms. A short pause of a busy server counts too. The recommended `tick-budget-ms = 25` in `plugins/capabilities.toml` allows 100 ms. It is an upper limit, so VeinMiner uses no more time than it needs. A longer pause can still stop VeinMiner, and mining stays blocked while its protection check is unavailable. If a pause stops it, run `/plugin reload veinminer`. If the server log says `PLUGIN DISABLED: veinminer`, free up CPU time, then restart.

The first direct harvest starts a 200-tick window. Walking away can leave the vein running with `mine_from_origin`, but extra breaks never move the center or reset the timer. Teleporting interrupts the vein. A high cap such as 2,000 may exceed the available time or tool durability. Start with a small test and check the hotbar message and `/vm stats last` before raising limits.

Calcite checks each block’s state, tool, reach, region and protections. A protected or changed block cannot connect the vein to more ore. Other branches can continue. If you see **Break Denied**, check protection rules and the server log for failed checks.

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

Fresh configs include 60 families. Examples include ores, logs and Nether stems, dirt and clay, leaves and hay, cobwebs and bamboo. Different tree species stay separate. Pickaxes can follow any of the 26 neighbors touching by face, edge or corner. Other tools follow the six neighbors sharing a face. Both rules include matching blocks placed by players. Servers with an explicit `families` list retain that list on upgrade. Add new groups deliberately, for example `/vm admin add minecraft:oak_log`.

Tool suitability uses a snapshot of Java 26.4.1 vanilla block tags and the sword's cobweb rule for every member of a family. Pack changes to those tags do not alter the snapshot. Regenerate it with `python tools/tool_blocks.py <official-26.4.1-server.jar>`.

## XP and Mending

By default, XP drops as ordinary orbs. Toggle **Instant XP** on the second page of Server Settings to collect XP immediately, at either break speed. Calcite applies Mending first and awards the remaining XP. VeinMiner asks for this on the first harvest when it finds a connected vein, then on committed breaks matching its pending targets. A lone block, an ineligible start and unrelated orbs keep normal behavior. If Calcite cannot route the XP it leaves ordinary drops in place.

## Optional server features

Open **Server Settings → Next Page → Feature Settings**. The same controls accept `/vm admin <key> <value>`. Use Tab for choices. For example, `/vm admin completion on` enables the completion chime and `/vm admin preview_limit 8` limits visible markers. The sample bell in Preferences plays a warning tone on left click and a completion tone on right click.

Edit [features.toml](../features.toml) in `plugins/veinminer/files/` and reload with `/plugin reload veinminer`. A changed, valid file replaces feature overrides. An unchanged file preserves in-game changes. A rejected edit retains the previous settings. Use `/vm admin features reset` to review a restore of those defaults separately from mining rules.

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
