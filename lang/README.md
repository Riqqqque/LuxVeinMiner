# Make VeinMiner your own

Start the plugin once. Open **`plugins/veinminer/files/lang/`** in the server directory. These are the live copies. The files beside this guide are defaults embedded at build time.

## Rename the plugin

Edit the existing line in `settings.toml`. Spaces work inside the quotes.

```toml
display_name = "The Copper Mine"
```

The English help title becomes **The Copper Mine Commands**. The chest title, main menu heading and mining summary use the same name. The stable plugin ID, data directory, permissions, enchantment ID and command aliases stay the same.

## Rewrite the menus

Open the language your players use, such as `en_us.toml`. Search for the current wording and edit the quoted value. These examples show independent names for the help heading, chest window, first menu item, Mode and the admin page.

```toml
help_title = "%name% Guide"
chest_title = "The Tool Room"
menu_heading = "Mine Together"
mode = "Work Style"
server_settings = "Mine Controls"
limit_count = "- %count% of %cap% Blocks."
```

The chest keeps one window title during navigation to preserve the cursor. The top-center item identifies the current page. Button actions follow slot numbers and permissions, so changing the words leaves the controls intact.

You can also add a display name for an individual block in the family picker. Combine `block_` with the ID and replace the colon with an underscore.

```toml
block_minecraft_coal_ore = "Black Gold"
```

- Keep keys unique. Keep each required `%token%` exactly once. Move tokens to suit the language. You can drop `%name%` for a fixed title.
- `%command%` inserts the real command. The plugin controls actual syntax and click targets. Formatting tags in translations are treated as text.
- Keep labels short enough for the screen. Use a single line per value, up to 320 UTF-8 bytes. The display name allows 64 bytes. Avoid control characters, section signs and literal percent signs.
- Save as UTF-8. Escape a double quote inside a TOML string as `\"`. A locale file may be up to 48 KiB.

## Choose the language

The defaults include English (`en_us`), Spanish (`es_es`), Brazilian Portuguese (`pt_br`), German (`de_de`), French (`fr_fr`), Italian (`it_it`), Dutch (`nl_nl`), Japanese (`ja_jp`) and Simplified Chinese (`zh_cn`).

Players open **Language** from the main chest or use `/vm language`. Set each file's `language_name` to the name players will recognize in their own language. The picker follows the order in `locales`, with 11 languages per page and a **Client Language** button on every page.

By default the plugin tries an exact Minecraft client locale, then the first matching language in `locales`, then `default_locale`. For example, `es_mx` can use `es_es`. A manual choice such as `/vm language es_es` overrides automatic detection until the player selects **Client Language** or runs `/vm language auto`. The choice survives reconnects and personal resets.

Use `/vm admin languages off` to disable manual selection while keeping client detection. Set `auto_detect = false` and `default_locale = "fr_fr"` to use French for everyone. Disabled or unlisted choices stay saved and take effect again when allowed.

To add a language, copy `en_us.toml`, name the copy after the lowercase client locale, translate the values and add its code to the existing `locales` list in `settings.toml`. Keep `en_us` and your default locale listed. Up to 24 locales can be enabled. Missing keys use the built-in English wording.

## Apply changes

1. Save the edited files. Run `/calcite plugin reload veinminer` with server management permission.
2. Wait for `Language scan complete` in the server log. Check for warnings naming a rejected file or key.
3. Reopen `/vm` and try `/vm help`. Check `/vm admin help` with an admin account.

The plugin creates missing bundled files and preserves existing ones. A rejected file leaves its last valid in-memory copy active when available. Otherwise the plugin falls back to available defaults. Correct the file and reload.

## Upgrade an existing translation

Back up the language folder before updating. With the source package and Python 3.11 or newer, run the first command to preview missing keys. Use the second to append them, then reload. Replace the example path with the server's language folder.

```text
python tools/update_languages.py "server/plugins/veinminer/files/lang"
python tools/update_languages.py "server/plugins/veinminer/files/lang" --apply
```

This preserves existing values, comments and ordering. The updater skips settings and custom locales. Compare a custom locale against the new English file to translate any new keys.
