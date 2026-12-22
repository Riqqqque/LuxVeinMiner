# Playing Lux VeinMiner

[Home](../README.md) · [Server configuration](server.md) · [Languages](../lang/README.md)

## Your first vein

Sneak and break an ore with a suitable pickaxe. Matching ore can touch on a face, an edge or just a corner. A diamond ore can lead to deepslate diamond ore, but a gold block in between cannot connect them. Axes, shovels, hoes and swords need a shared face between blocks.

**Sneak** is the default. Release Shift after the first break unless the server requires **Hold Sneak**. Choose **Always** to start without crouching or **OFF** to stop starting veins.

You can walk away if the server allows mining from the original block. Each extra block must still fall within the configured radius of that first block, up to 16 blocks. Keep the same tool selected. Teleporting interrupts the vein.

**Instant** sends groups of blocks to Calcite, which processes them on later ticks. **Normal** requests one block per interval. Use `/vm stop` to interrupt this vein while keeping your current mode. Blocks already broken stay mined.

The first block counts toward the default of 32. Existing server caps and personal limits stay in effect until edited. Tool reserve defaults to one durability point. Swords can cost two points per block, so a reserve of one can stop a sword with two left. At the threshold you get a hotbar warning and a chime. The reserve protects the held tool from manual survival mining too, even on stone or with mode Off. Repair the tool, switch tools or explicitly set reserve to zero if the server allows it. Footing protection covers the supporting block, with no guarantee against gravel or flowing lava.

## Command reference

| Command | Effect |
| --- | --- |
| `/vm` or `/veinminer` | Open the chest. Hover for explanations. Left or right click to cycle. |
| `/vm status`, `/vm help` | Show saved settings and server cap, or command usage. |
| `/vm language`, `/vm language es_es`, `/vm language auto` | Open the language picker, choose Spanish, or follow Minecraft again. |
| `/vm stats`, `/vm stats session`, `/vm stats last` | Inspect lifetime totals, this session or the latest vein. |
| `/vm stats on\|off` | Resume or pause personal tracking. Saved totals stay intact. |
| `/vm options` | Open Preferences for previews, sounds, volume and tracking. |
| `/vm preview`, `/vm preview on\|off` | Mark visible blocks once, or toggle automatic previews when sneaking and swinging. |
| `/vm sounds on\|off`, `/vm volume 50` | Mute plugin sounds or choose a personal volume from 0 to 100 percent. |
| `/vm mode sneak\|always\|off` | Choose when to activate. |
| `/vm toggle` | Switch between off and the last active mode. |
| `/vm limit 8` | Choose 2 through your server cap. The first block counts. |
| `/vm reserve 3` | Keep 0, 1, 3 or 5 durability points. Zero disables your reserve. |
| `/vm footing on\|off` | Protect blocks directly under your feet. |
| `/vm feedback on\|off` | Show or hide the action-bar summary. |
| `/vm stop`, `/vm reset` | Interrupt the chain, or restore player defaults. |
| `/vm tools`, `/vm admin tools` | Choose personal or server-wide tools and materials. |
| `/vm admin` | Open server controls with VeinMiner administration access. |
| `/vm admin features` | Configure optional features and review a reset to the last valid feature file. |
| `/vm admin preset` | Review Survival, Hardcore or Economy. Confirm to apply the eight listed rules. |
| `/vm admin instant_xp on\|off` | Choose instant XP collection or normal orbs. |
| `/vm suggest` | Show the held block ID for operator review. No file is edited. |

Use `/vm help` for player commands and `/vm admin help` for server settings if you have permission. Click a green command in Java chat to put it in the input box. For example, click `/vm mode <sneak|always|off>` to start typing after `/vm mode `. Press Enter when ready. Clicking alone never submits the command.

Use `/vm status` to check the limit that applies to you. The last field shows the maximum you can choose. For example, a personal limit of 8 on a server with a cap of 32 appears as

```text
Mode: Sneak | Limit: 8 | Reserve: 1 | Footing: ON | Feedback: ON | Server Cap: 32
```

Use `/vm admin status` to see both server caps and the Instant XP setting.

## Languages and branding

Use **Language** on the main chest. Minecraft's client language is the default. A manual choice stays with the player until they select **Client Language** again.

Edit the UTF-8 TOML files in `plugins/veinminer/files/lang/` after the first start. Change `display_name` in `settings.toml` to rename VeinMiner in the interface. Each language has its own labels, help headings, chest titles, lore, form text and notifications. See the [language guide](../lang/README.md) for examples, fallback behavior and reload instructions.

## Statistics and previews

Open **Statistics** on the main chest. Click the clock to change the time range or the star to refresh. The six icons show vein count, total blocks, largest vein, extra blocks, XP generated and durability used. A vein enters the totals when its first additional block is confirmed. An ordinary single-block break contributes nothing. Confirmed partial veins count, even if a later block was protected. XP and wear are measured before Mending. The durability tooltip flags blocks with no reliable measurement, such as the last use of a tool that broke. No historical data is reconstructed.

Lifetime totals are per UUID. This Session and Last Vein are temporary. The tracking switch pauses collection without deleting totals. Resetting personal settings preserves the language, tracking choice and saved totals.

Aim at an exposed block with the appropriate tool and use `/vm preview`. Only you see the particles. This is a short line-of-sight estimate, so the count can differ from the final harvest. A preview cannot confirm protections, expose buried ores, remove blocks or issue rewards. Auto Preview starts off.

## Menu controls

Press Tab after `/vm ` or `/veinminer ` for available commands and values. Only administrators see `admin`, `suggest` and Server Settings. Other players see Quick Commands.

Short choices appear beside the title, such as **Mode - Sneak** or **Minimum Reserve - OFF**. Counts stay below the title. The rocket and equipment icons hide vanilla item details.

Settings, submenus, Back and both page arrows update the same chest in place. The title stays **VeinMiner**. Hover over the top-center icon for the active page. If a setting changed through a command or another administrator, the next click refreshes the stale menu without applying that click. Review the updated value before clicking again.

For a precise limit without repeated clicks, use `/vm limit 8`.

Settings persist per player. Changing a setting interrupts a chain. A personal limit above the current server cap is clamped during mining.

## When mining stops

Check the message above your hotbar and compare `/vm status` with `/vm stats last`. The limit is the most you can mine in one vein. A smaller harvest can have several causes.

| What you see | What to check |
| --- | --- |
| Limit Reached | Your personal limit and the server cap both count the first block. Raising the server cap leaves your saved limit in place. |
| Out of Reach | Stay near the vein on servers that use ordinary reach. The server owner can [enable mining from the first block](server.md#installation). |
| Tool Protected | Repair or replace your tool. A server minimum can still apply with your own reserve set to zero. |
| Break Denied | A protection rule or a failed server check can block a target. The vein can still follow another branch. |
| Expired | Calcite allows 200 ticks from the first break. Long delays, large veins and other players mining at the same time can use up that window. |
| No Confirmation | VeinMiner could not verify the result. It stops to avoid requesting the same break twice. |

Only matching, loaded blocks can join a vein. A denied or changed block cannot carry the chain to blocks behind it. Calcite handles drops, protection, tool wear, XP and enchantments. Items still drop where the blocks broke, even if you walked away.
