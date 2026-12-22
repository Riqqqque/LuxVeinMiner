<p align="center">
  <img src="art/cover.png" width="760" alt="Lux VeinMiner. A miner in a lantern-lit tunnel strikes ore and the connected vein lights up gold.">
</p>

# Lux VeinMiner

Sneak and break one diamond ore. VeinMiner follows the diamonds into deepslate, leaves the gold alone and saves the last use of your pickaxe. Release Sneak after the first block, or switch to **Always** for a long mining trip.

**Minecraft Java 26.4.1** · **Calcite API 1.6** · **Version 0.8.0** · **Server-side only**

[Install](#install) · [Player guide](docs/players.md) · [Server settings](docs/server.md) · [Languages](lang/README.md) · [Report a bug](https://github.com/Riqqqque/LuxVeinMiner/issues/new/choose)

## Try it in survival

1. Hold a suitable tool and aim at an exposed ore. Run `/vm preview` to mark the visible part of the vein. Only you see the particles.
2. Sneak and mine the first block. Watch the hotbar for the count and the reason mining stopped.
3. Open `/vm stats last` to see the blocks, XP and tool wear for that vein. Use `/vm` to change your settings.

| Want to… | Try |
| --- | --- |
| Mine without holding Shift | `/vm mode always` |
| Leave a little ore for someone else | `/vm limit 8` |
| Keep three uses on a favorite pickaxe | `/vm reserve 3` |
| Mine ores but leave trees alone | `/vm axes off` |
| Cancel only the current vein | `/vm stop` |
| Follow your Minecraft language again | `/vm language auto` |

The default limit is **32 blocks including the first**. Pickaxes follow matching blocks through faces, edges and corners. Other tools follow shared faces. With the grants below, you can walk away after the first break and let the vein finish within 16 blocks of where it started.

**Instant** queues groups of blocks for later ticks. **Normal** spaces individual breaks apart. The server shares its mining budget across players, so even a 32-block vein can take several ticks.

## Install

Lux VeinMiner is on the [Calcite plugin store](https://calcitemc.com/plugins/veinminer). Players can join with a standard Java client.

1. Run `/plugin install veinminer` from the console or as an owner.
2. Merge this entry into `plugins/capabilities.toml`. Keep grants for other plugins intact.

   ```toml
   [plugins.veinminer]
   grant = ["mine_as_player", "mine_from_origin", "protect_mining", "world_write"]
   tick-budget-ms = 25
   ```

3. Restart Calcite and look for `Lux VeinMiner ready`. Check `/vm status` in game. Operators can open `/vm admin`.

To install your own build, [build the plugin](CONTRIBUTING.md#build-the-plugin) and copy `dist/veinminer.calcite` to `plugins/` while the server is stopped. This source targets [Calcite f2745aea](https://github.com/ellipog/calcite/commit/f2745aea894762857d184b3581dc98bcad87c323), protocol 779, and is tested on [nightly-2026-12-22](https://github.com/ellipog/calcite/releases/tag/nightly-2026-12-22). Back up your world and plugin data before an upgrade.

## For server owners

Choose eligible blocks, tools and materials, set [separate block caps](docs/server.md#limits-and-break-speed) for regular and extended access, or require the optional enchantment. XP drops as orbs by default. **Instant XP** applies Mending before awarding the remainder. Calcite handles the actual breaks, drops, protection checks and tool wear.

- [Installation, permissions and backups](docs/server.md)
- [Configuration defaults and reload behavior](docs/server.md#configuration-and-reloads)
- [Tool restrictions](docs/server.md#tools-and-materials) and [optional enchantment setup](docs/server.md#optional-enchantment)
- [Nine bundled languages and editable messages](lang/README.md)

## Support and development

For an unexpected stop, check your [limit, reach and tool reserve](docs/players.md#when-mining-stops) first. If you can reproduce it, [open an issue](https://github.com/Riqqqque/LuxVeinMiner/issues/new/choose) with the tool, block layout, stop message and server version.

[Build and contribute](CONTRIBUTING.md) · [Run integration tests](tests/README.md) · [Suggest a feature](https://github.com/Riqqqque/LuxVeinMiner/issues/new?template=feature.yml)
