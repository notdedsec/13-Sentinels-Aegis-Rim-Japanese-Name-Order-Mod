# Building

Requires Python 3.10 or later and [CriCodecs](https://github.com/Youjose/CriCodecs) 1.2.0. No Python packages are needed.

Place these files from the English game dump in `input`:

```text
input/
    ROBO_PATCH_US.CPK       (original update v65536)
    base/                  (from base v0)
        Branch.fms
        CharaName.fms
        CloudFixName.fms
        DbTrophyList.fms
        HistoryList.fms
        MysteryList.fms
        SysMsg.fms
        Tips.fms
```

The eight base files are the English FMS resources from the base archive. The builder extracts the two update resources it needs from `ROBO_PATCH_US.CPK`.

From the repository folder, run:

```bat
build.bat --cricodecs "C:\path\to\cricodecs.exe"
```

Or run Python directly:

```text
python tools/build_mod.py --cricodecs /path/to/cricodecs
```

The installable folder is written to `output/atmosphere`. `output/SHA256SUMS.txt` contains its checksum. Input files are checked against the hashes in `data/inputs.json` and are never edited.

## Editing

`data/names.json` contains pairs in `[given name, family name]` order. The builder reverses those full names, including names split by a line break or ellipsis. It also checks an uppercase version of each pair and keeps it uppercase in the result.

`data/corrections.json` contains the individual name corrections checked against the Japanese script. Each entry identifies a string by file and index, with its original text and replacement. This file contains dialogue from later in the game.

After editing either file, run the build again. The stock rules reproduce the released CPK with CriCodecs 1.2.0. A custom build will have a different checksum.

Run `build.bat --help` for input and output path options. Extracted files and build output are ignored by Git.
