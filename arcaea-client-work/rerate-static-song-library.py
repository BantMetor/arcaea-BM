#!/usr/bin/env python3
"""Rerate only songs added after the original bundled-only client.

The original 31 visible songs are left untouched. Added charts use the
requested progression; a displayed ``+`` is represented by ``ratingPlus`` in
the client and by a +0.7 chart constant in the server chart table.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library.apk"
DEFAULT_OUTPUT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library-Rated-unsigned.apk"
DEFAULT_REPORT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library-Rated.report.json"
DEFAULT_SERVER_JSON = WORK_ROOT / "output" / "Arcaea-Local-Static-Library.server.json"

ORIGINAL_SONG_IDS = frozenset(
    """
    arcahv
    brandnewworld
    caramelpop
    chronostasis
    clotho
    dandelion
    dematerialized
    dement
    dialnote
    epicurus
    fairytale
    grimheart
    infinityheaven
    inkarusi
    jingle
    lostcivilization
    oblivia
    onelastdrive
    purgatorium
    reinvent
    remindthesouls
    rise
    sakurafubuki
    satisfaction
    sayonarahatsukoi
    senkyou
    shadesoflight
    snowwhite
    theformula
    vexaria
    worldexecuteme
    """.split()
)

# source integer rating -> (client floor rating, client ratingPlus, chart constant)
RATING_MAP = {
    0: (6, False, 6.0),
    1: (6, False, 6.0),
    2: (8, True, 8.7),
    3: (9, False, 9.0),
    4: (9, True, 9.7),
    5: (10, False, 10.0),
    6: (10, True, 10.7),
    7: (11, False, 11.0),
    8: (11, False, 11.0),
    9: (11, True, 11.7),
    10: (12, False, 12.0),
    11: (12, True, 12.7),
    12: (13, False, 13.0),
    13: (13, True, 13.7),
    14: (14, False, 14.0),
    15: (14, True, 14.7),
    16: (15, False, 15.0),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def is_signature_entry(name: str) -> bool:
    return bool(
        re.match(
            r"^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))$",
            name,
            flags=re.IGNORECASE,
        )
    )


def copy_entry_raw(
    source: zipfile.ZipFile,
    destination: zipfile.ZipFile,
    entry: zipfile.ZipInfo,
) -> None:
    previous_position = source.fp.tell()
    source.fp.seek(entry.header_offset)
    local_header = source.fp.read(30)
    if len(local_header) != 30:
        raise RuntimeError(f"Truncated local header: {entry.filename}")

    signature, version, flags, method = struct.unpack_from("<IHHH", local_header)
    name_length, extra_length = struct.unpack_from("<HH", local_header, 26)
    if signature != 0x04034B50:
        raise RuntimeError(f"Invalid local header: {entry.filename}")
    if version >= 45 or method == zipfile.ZIP_LZMA:
        raise RuntimeError(f"Unsupported ZIP64/LZMA entry: {entry.filename}")

    local_record_length = 30 + name_length + extra_length + entry.compress_size
    source.fp.seek(entry.header_offset)
    local_record = source.fp.read(local_record_length)

    descriptor = b""
    if flags & 0x0008:
        descriptor_position = entry.header_offset + local_record_length
        source.fp.seek(descriptor_position)
        candidate = source.fp.read(16)
        if len(candidate) < 12:
            raise RuntimeError(f"Truncated data descriptor: {entry.filename}")
        if struct.unpack_from("<I", candidate)[0] == 0x08074B50:
            descriptor = candidate
        else:
            descriptor = candidate[:12]

    output_info = copy.copy(entry)
    output_info.header_offset = destination.fp.tell()
    destination.fp.write(local_record)
    destination.fp.write(descriptor)
    destination.start_dir = destination.fp.tell()
    destination._didModify = True
    destination.filelist.append(output_info)
    destination.NameToInfo[output_info.filename] = output_info
    source.fp.seek(previous_position)


def restore_central_flags(path: Path, source_flags: dict[str, int]) -> None:
    with path.open("r+b") as stream:
        stream.seek(0, 2)
        file_size = stream.tell()
        tail_size = min(file_size, 65_557)
        stream.seek(file_size - tail_size)
        tail = stream.read()
        eocd_offset = tail.rfind(b"PK\x05\x06")
        if eocd_offset < 0:
            raise RuntimeError("End of central directory not found")

        eocd_position = file_size - tail_size + eocd_offset
        stream.seek(eocd_position + 10)
        entry_count, directory_size, directory_offset = struct.unpack(
            "<HII", stream.read(10)
        )
        if entry_count == 0xFFFF or directory_size == 0xFFFFFFFF:
            raise RuntimeError("ZIP64 central directory is not supported")

        stream.seek(directory_offset)
        for _ in range(entry_count):
            header_position = stream.tell()
            header = stream.read(46)
            if len(header) != 46 or header[:4] != b"PK\x01\x02":
                raise RuntimeError("Invalid central directory entry")
            flags = struct.unpack_from("<H", header, 8)[0]
            name_length, extra_length, comment_length = struct.unpack_from(
                "<HHH", header, 28
            )
            name_bytes = stream.read(name_length)
            name = (
                name_bytes.decode("utf-8")
                if flags & 0x0800
                else name_bytes.decode("cp437")
            )
            replacement_flags = source_flags.get(name)
            if replacement_flags is not None:
                stream.seek(header_position + 8)
                stream.write(struct.pack("<H", replacement_flags))
            stream.seek(
                header_position
                + 46
                + name_length
                + extra_length
                + comment_length
            )


def server_chart_values(song: dict) -> dict:
    values = {
        "rating_pst": -10,
        "rating_prs": -10,
        "rating_ftr": -10,
        "rating_byn": -10,
        "rating_etr": -10,
    }
    for difficulty in song.get("difficulties", []):
        rating = difficulty.get("rating")
        if rating == -1:
            continue
        constant = float(rating) + (0.7 if difficulty.get("ratingPlus") else 0.0)
        slot = int(difficulty["ratingClass"])
        if slot < 0 or slot > 4:
            continue
        key = ("rating_pst", "rating_prs", "rating_ftr", "rating_byn", "rating_etr")[slot]
        values[key] = round(constant * 10)
    return values


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-apk", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--server-json", type=Path, default=DEFAULT_SERVER_JSON)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_apk = args.input_apk.resolve()
    output_apk = args.output_apk.resolve()
    report_path = args.report.resolve()
    server_json_path = args.server_json.resolve()

    if input_apk == output_apk:
        raise RuntimeError("Input and output must differ")
    if output_apk.exists():
        raise FileExistsError(f"Refusing to overwrite: {output_apk}")

    changes = []
    missing_original = set(ORIGINAL_SONG_IDS)
    with zipfile.ZipFile(input_apk, "r") as source:
        song_info = source.getinfo("assets/songs/songlist")
        data = json.loads(source.read("assets/songs/songlist"))
        songs = data.get("songs", [])
        for song in songs:
            song_id = str(song.get("id", ""))
            missing_original.discard(song_id)
            if song_id in ORIGINAL_SONG_IDS:
                continue
            for difficulty in song.get("difficulties", []):
                old_rating = difficulty.get("rating")
                if old_rating == -1:
                    difficulty.pop("ratingPlus", None)
                    continue
                if old_rating not in RATING_MAP:
                    raise RuntimeError(
                        f"Unmapped rating {old_rating!r} in {song_id} "
                        f"class {difficulty.get('ratingClass')}"
                    )
                display_rating, rating_plus, constant = RATING_MAP[old_rating]
                difficulty["rating"] = display_rating
                if rating_plus:
                    difficulty["ratingPlus"] = True
                else:
                    difficulty.pop("ratingPlus", None)
                changes.append(
                    {
                        "song_id": song_id,
                        "rating_class": difficulty.get("ratingClass"),
                        "old_rating": old_rating,
                        "display_rating": display_rating,
                        "rating_plus": rating_plus,
                        "chart_const": constant,
                    }
                )

        if missing_original:
            raise RuntimeError(
                f"Original song IDs missing: {sorted(missing_original)}"
            )
        if len(changes) != 243:
            raise RuntimeError(
                f"Expected 243 added difficulties, changed {len(changes)}"
            )

        payload = (
            json.dumps(data, ensure_ascii=False, indent=4) + "\n"
        ).encode("utf-8")

        output_apk.parent.mkdir(parents=True, exist_ok=True)
        copied_flags: dict[str, int] = {}
        removed_signatures = 0
        with zipfile.ZipFile(
            output_apk,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            allowZip64=True,
        ) as destination:
            for entry in source.infolist():
                if is_signature_entry(entry.filename):
                    removed_signatures += 1
                    continue
                if entry.filename == "assets/songs/songlist":
                    continue
                copy_entry_raw(source, destination, entry)
                copied_flags[entry.filename] = entry.flag_bits

            output_info = zipfile.ZipInfo(
                "assets/songs/songlist",
                song_info.date_time,
            )
            output_info.compress_type = zipfile.ZIP_DEFLATED
            output_info.create_system = song_info.create_system
            output_info.external_attr = song_info.external_attr
            destination.writestr(output_info, payload)

    restore_central_flags(output_apk, copied_flags)

    server_songs = []
    for song in songs:
        server_songs.append(
            {
                "song_id": song["id"],
                "name": song.get("title_localized", {}).get("en", song["id"]),
                **server_chart_values(song),
            }
        )

    server_export = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_apk": str(input_apk),
        "source_apk_sha256": sha256_file(input_apk),
        "rating_map": {
            str(source): {
                "display_rating": target[0],
                "rating_plus": target[1],
                "chart_const": target[2],
            }
            for source, target in RATING_MAP.items()
        },
        "songs": server_songs,
    }
    server_json_path.parent.mkdir(parents=True, exist_ok=True)
    server_json_path.write_text(
        json.dumps(server_export, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input": str(input_apk),
        "input_sha256": sha256_file(input_apk),
        "output_unsigned": str(output_apk),
        "output_unsigned_bytes": output_apk.stat().st_size,
        "output_unsigned_sha256": sha256_file(output_apk),
        "removed_signature_entries": removed_signatures,
        "changed_song_count": len({item["song_id"] for item in changes}),
        "changed_difficulty_count": len(changes),
        "changes": changes,
        "server_json": str(server_json_path),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "changed_songs": report["changed_song_count"],
                "changed_difficulties": report["changed_difficulty_count"],
                "output_unsigned": str(output_apk),
                "output_unsigned_bytes": report["output_unsigned_bytes"],
                "report": str(report_path),
                "server_json": str(server_json_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
