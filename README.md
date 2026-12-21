<p align="center">
  <img src="art/cover.png" width="760" alt="VeinMiner above an ore cart, with a silver pickaxe striking a turquoise vein beside a lantern-lit lake.">
</p>

# Lux VeinMiner

Sneak and break one diamond ore. VeinMiner follows the diamonds into deepslate, leaves the gold alone and saves the last use of your pickaxe. Release Sneak after the first block, or switch to **Always** for a long mining trip.

**Minecraft Java 26.4.1** · **Calcite API 1.5** · **Version 0.7.1** · **Server-side only**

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

The default limit is **32 blocks including the first**. In 0.7.1, matching blocks must share a face. Calcite checks your current reach on each break. Stay close while the vein clears. Instant requests one extra block at a time as confirmations arrive. Normal adds a configurable delay.

## Install

This source tree targets [Calcite acc7ed48](https://github.com/ellipog/calcite/commit/acc7ed480ae6ff7799f16458ad22f9a99a6490c3) and protocol 779. Players can join with a standard Java client.

1. [Build the plugin](CONTRIBUTING.md#build-the-plugin) to produce `dist/veinminer.calcite`. Stop Calcite and back up the world and plugin data.
2. Copy `veinminer.calcite` to the server’s `plugins/` directory.
3. Merge this entry into `plugins/capabilities.toml`. Keep grants for other plugins intact.

   ```toml
   [plugins.veinminer]
   grant = ["mine_as_player", "protect_mining", "world_write"]
   ```

4. Start Calcite and look for `Lux VeinMiner ready`. Check `/vm status` in game. Operators can open `/vm admin`.

## For server owners

Choose eligible blocks, tools and materials, set separate caps for regular and extended access, or require the optional enchantment. XP drops as orbs by default. **Instant XP** applies Mending before awarding the remainder. Calcite handles the actual breaks, drops, protection checks and tool wear.

- [Installation, permissions and backups](docs/server.md)
- [Configuration defaults and reload behavior](docs/server.md#configuration-and-reloads)
- [Tool restrictions](docs/server.md#tools-and-materials) and [optional enchantment setup](docs/server.md#optional-enchantment)
- [Nine bundled languages and editable messages](lang/README.md)

## Support and development

For an unexpected stop, check your [limit, reach and tool reserve](docs/players.md#when-mining-stops) first. If you can reproduce it, [open an issue](https://github.com/Riqqqque/LuxVeinMiner/issues/new/choose) with the tool, block layout, stop message and server version.

[Build and contribute](CONTRIBUTING.md) · [Run integration tests](tests/README.md) · [Suggest a feature](https://github.com/Riqqqque/LuxVeinMiner/issues/new?template=feature.yml)
