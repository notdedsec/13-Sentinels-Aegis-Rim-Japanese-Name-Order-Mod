# 13 Sentinels: Aegis Rim Japanese Name Order Mod

Puts character names in Japanese order in the English text.

If you're playing with Japanese audio and English text, this fixes the mismatch between the names you read and the names you hear.

- `Juro Kurabe` → `Kurabe Juro`
- `Iori Fuyusaka` → `Fuyusaka Iori`
- `Megumi Yakushiji` → `Yakushiji Megumi`

Includes dialogue, character labels, menus, history, mystery files, tips, trophies, and character names in the credits. A few uses of single names were also adjusted to match the Japanese script.

Text baked into images, such as character portraits, is not changed. Other text languages are unaffected.

## Requirements

- Nintendo Switch version, title ID `01003FC01670C000`
- Update v65536
- Atmosphère

The base game without the update is not supported.

## Installation

1. Download the mod ZIP from [Releases](https://github.com/notdedsec/13-Sentinels-Aegis-Rim-Japanese-Name-Order-Mod/releases/latest) and extract it.
2. Copy the `atmosphere` folder to the root of your SD card.
3. Run the game.

Another mod that replaces `ROBO_PATCH_US.CPK` will conflict with this one.

To uninstall, delete `atmosphere/contents/01003FC01670C000/romfs/ROBO_PATCH_US.CPK`.

## Building

The builder uses [CriCodecs](https://github.com/Youjose/CriCodecs) to extract and repack the CPK. Name rules are included if you want to edit them. See [BUILDING.md](BUILDING.md).
