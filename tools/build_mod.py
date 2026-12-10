from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MOD_PATH = Path("atmosphere/contents/01003FC01670C000/romfs/ROBO_PATCH_US.CPK")
SPLIT = r"(?:[ \t]*\r?\n[ \t]*|(?:\.{3}|…)[ \t]*)"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_input(path: Path, expected: str) -> None:
    if not path.is_file():
        raise ValueError(f"Missing input: {path}")
    if sha256(path) != expected:
        raise ValueError(f"Wrong input version or modified file: {path}")


def parse_fms(data: bytes) -> tuple[bytes, list[str], bytes]:
    if len(data) < 0x30 or data[:4] != b"FMSB":
        raise ValueError("Not an FMSB text resource")
    body_size = struct.unpack_from("<I", data, 4)[0]
    count = struct.unpack_from("<I", data, 0x14)[0]
    pool_start = 0x20 + count * 8
    data_end = 0x20 + body_size
    if not (0x20 <= pool_start <= data_end <= len(data)):
        raise ValueError("Invalid FMS offsets")
    footer = data[data_end:]
    if len(footer) != 16 or footer[:4] != b"FEOC":
        raise ValueError("Unexpected FMS footer")
    pool = data[pool_start:data_end]
    strings = []
    cursor = 0
    for _ in range(count):
        end = pool.find(b"\0", cursor)
        if end < 0:
            raise ValueError("Missing FMS string terminator")
        strings.append(pool[cursor:end].decode("utf-8"))
        cursor = end + 1
    if any(pool[cursor:]):
        raise ValueError("Unexpected data after FMS strings")
    return data[:pool_start], strings, footer


def build_fms(prefix: bytes, strings: list[str], footer: bytes) -> bytes:
    if any("\0" in value for value in strings):
        raise ValueError("Text cannot contain NUL characters")
    pool = b"\0".join(value.encode("utf-8") for value in strings) + b"\0"
    body_size = (len(prefix) + len(pool) - 0x20 + 15) & ~15
    padding = body_size - (len(prefix) + len(pool) - 0x20)
    header = bytearray(prefix)
    struct.pack_into("<I", header, 4, body_size)
    return bytes(header) + pool + bytes(padding) + footer


def transform(data: bytes, file_name: str, names: dict, corrections: dict) -> tuple[bytes, int]:
    prefix, original, footer = parse_fms(data)
    if build_fms(prefix, original, footer) != data:
        raise ValueError(f"FMS round trip failed: {file_name}")
    strings = original.copy()
    for given, family in names["names"]:
        for first, last in ((given, family), (given.upper(), family.upper())):
            pattern = re.compile(
                rf"(?<![A-Za-z]){re.escape(first)}(?P<gap>{SPLIT})"
                rf"{re.escape(last)}(?![A-Za-z])"
            )
            for index, value in enumerate(strings):
                value = value.replace(f"{first} {last}", f"{last} {first}")
                strings[index] = pattern.sub(lambda match: last + match["gap"] + first, value)
    for edit in corrections.get(file_name.lower(), []):
        index = edit["index"]
        if not isinstance(index, int) or not 0 <= index < len(original):
            raise ValueError(f"Invalid correction index: {file_name}[{index}]")
        if original[index] != edit["before"]:
            raise ValueError(f"Correction does not match original: {file_name}[{index}]")
        strings[index] = edit["after"]
    rebuilt = build_fms(prefix, strings, footer)
    if parse_fms(rebuilt)[1] != strings:
        raise ValueError(f"Rebuilt FMS validation failed: {file_name}")
    return rebuilt, sum(a != b for a, b in zip(original, strings))


def run(tool: str, *args: str) -> str:
    result = subprocess.run([tool, *args], capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"CriCodecs failed:\n{result.stderr or result.stdout}")
    return result.stdout


def entries(tool: str, archive: Path) -> dict:
    listing = json.loads(run(tool, str(archive), "--list", "--json"))
    if listing.get("format") != "cpk":
        raise ValueError(f"Not a CPK archive: {archive}")
    result = {item["path"].lower(): item for item in listing["items"]}
    if len(result) != len(listing["items"]):
        raise ValueError("Duplicate archive paths")
    return result


def build(tool: str, input_root: Path, output_root: Path) -> None:
    manifest = load_json(ROOT / "data/inputs.json")
    names = load_json(ROOT / "data/names.json")
    corrections = load_json(ROOT / "data/corrections.json")
    archive = input_root / "ROBO_PATCH_US.CPK"
    check_input(archive, manifest["update_sha256"])
    for name, digest in manifest["base"].items():
        check_input(input_root / "base" / name, digest)
    original_entries = entries(tool, archive)
    update_paths = [f"fms/{name}" for name in manifest["update"]]
    if not all(path in original_entries for path in update_paths):
        raise ValueError("English update entries are missing")

    with tempfile.TemporaryDirectory(prefix="13sentinels-") as temporary:
        work = Path(temporary)
        extracted = work / "original"
        selectors = []
        for path in update_paths:
            selectors.extend(["--index", str(original_entries[path]["index"])])
        run(tool, str(archive), "--raw", *selectors, "-o", str(extracted))
        resources = {}
        changed_records = 0
        for group in ("base", "update"):
            for name, digest in manifest[group].items():
                source = input_root / "base" / name if group == "base" else extracted / "fms" / name
                check_input(source, digest)
                payload, changed = transform(source.read_bytes(), name, names, corrections)
                target = work / "modified" / name.lower()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
                resources[f"fms/{name.lower()}"] = target
                changed_records += changed
                print(f"{name}: {changed} records changed")

        args = [str(archive)]
        for path in update_paths:
            args.extend(["--replace", f"{original_entries[path]['index']}={resources[path]}"])
        for name in manifest["base"]:
            path = f"fms/{name.lower()}"
            if path in original_entries:
                raise ValueError(f"Expected base-only resource already exists in update: {path}")
            args.extend(["--add", f"{resources[path]}={path}"])
        built = work / "ROBO_PATCH_US.CPK"
        run(tool, *args, "-o", str(built))
        final_entries = entries(tool, built)
        if set(final_entries) != set(original_entries) | set(resources):
            raise ValueError("Rebuilt archive has unexpected entries")
        verify_args = []
        for path in resources:
            verify_args.extend(["--index", str(final_entries[path]["index"])])
        verified = work / "verify"
        run(tool, str(built), "--raw", *verify_args, "-o", str(verified))
        for path, source in resources.items():
            if sha256(verified / path) != sha256(source):
                raise ValueError(f"Archive payload mismatch: {path}")

        digest = sha256(built)
        destination = output_root / MOD_PATH
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(built, destination)
        (output_root / "SHA256SUMS.txt").write_text(
            f"{digest.upper()}  {MOD_PATH.as_posix()}\n", encoding="utf-8"
        )
        print(f"\n{changed_records} records changed. Built {destination}")
        print(f"SHA256: {digest}")
        if digest == manifest["release_sha256"]:
            print("Matches the v1.0.0 release.")
        else:
            print("Checksum differs from v1.0.0. Expected for edited rules or a different CriCodecs build.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Japanese Name Order mod for Switch update v65536.")
    parser.add_argument("--cricodecs", required=True, help="CriCodecs executable path")
    parser.add_argument("--input", type=Path, default=ROOT / "input", help="Input folder (default: input)")
    parser.add_argument("--output", type=Path, default=ROOT / "output", help="Output folder (default: output)")
    args = parser.parse_args()
    try:
        tool = shutil.which(args.cricodecs)
        if tool is None:
            raise ValueError(f"CriCodecs executable not found: {args.cricodecs}")
        input_root, output_root = args.input.resolve(), args.output.resolve()
        if input_root == output_root or input_root in output_root.parents or output_root in input_root.parents:
            raise ValueError("Input and output folders must be separate")
        build(tool, input_root, output_root)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
