#!/usr/bin/env python3
"""Apply the World Extend 1-4 allocation to an APK and server song library."""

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
DEFAULT_INPUT_APK = (
    WORK_ROOT / "output" / "Arcaea-Local-Final-ButtonFix3-Previews-aligned.apk"
)
DEFAULT_PLAN = WORK_ROOT / "output" / "WorldExtend-Pack-Plan.json"
DEFAULT_INPUT_SERVER_ZIP = (
    WORK_ROOT / "output" / "arcaea-download-library-11plus.zip"
)
DEFAULT_OUTPUT_APK = (
    WORK_ROOT / "output" / "Arcaea-Local-WorldExtend-unsigned.apk"
)
DEFAULT_OUTPUT_SERVER_ZIP = (
    WORK_ROOT / "output" / "arcaea-download-library-worldextend.zip"
)
DEFAULT_REPORT = (
    WORK_ROOT / "output" / "Arcaea-Local-WorldExtend.report.json"
)

PACK_IDS = ["extend", "extend_2", "extend_3", "extend_4"]
PACK_DESCRIPTIONS = {
    "en": (
        "A free collection of added songs. Songs marked for download are "
        "fetched individually."
    ),
    "zh-Hans": "免费收录追加曲目；需要下载的歌曲会在选中后单独下载。",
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


def json_bytes(data: dict, indent: int) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=indent) + "\n").encode(
        "utf-8"
    )


def replacement_info(
    original: zipfile.ZipInfo,
    name: str,
) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, original.date_time)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = original.create_system
    info.external_attr = original.external_attr
    return info


def make_pack_entry(pack: dict) -> dict:
    pack_id = str(pack["pack_id"])
    display_name = str(pack["display_name"])
    return {
        "id": pack_id,
        "section": "arcaea",
        "plus_character": -1,
        "custom_banner": False,
        "cutout_pack_image": False,
        "name_localized": {
            "en": display_name,
            "ja": display_name,
            "ko": display_name,
            "zh-Hant": display_name,
            "zh-Hans": display_name,
        },
        "description_localized": dict(PACK_DESCRIPTIONS),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_INPUT_APK)
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument(
        "--input-server-zip", type=Path, default=DEFAULT_INPUT_SERVER_ZIP
    )
    parser.add_argument("--output-apk", type=Path, default=DEFAULT_OUTPUT_APK)
    parser.add_argument(
        "--output-server-zip", type=Path, default=DEFAULT_OUTPUT_SERVER_ZIP
    )
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_apk = args.input_apk.resolve()
    plan_path = args.plan.resolve()
    input_server_zip = args.input_server_zip.resolve()
    output_apk = args.output_apk.resolve()
    output_server_zip = args.output_server_zip.resolve()
    report_path = args.report.resolve()

    for path in (output_apk, output_server_zip, report_path):
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite: {path}")

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    pack_by_song: dict[str, str] = {}
    pack_plans: dict[str, dict] = {}
    for pack in plan["packs"]:
        pack_id = str(pack["pack_id"])
        pack_plans[pack_id] = pack
        for song in pack["songs"]:
            song_id = str(song["song_id"])
            if song_id in pack_by_song:
                raise RuntimeError(f"Song assigned more than once: {song_id}")
            pack_by_song[song_id] = pack_id

    if list(pack_plans) != PACK_IDS:
        raise RuntimeError(f"Unexpected pack order: {list(pack_plans)}")
    if len(pack_by_song) != 193:
        raise RuntimeError(f"Expected 193 assigned songs, got {len(pack_by_song)}")

    with zipfile.ZipFile(input_apk, "r") as source:
        songlist_entry = source.getinfo("assets/songs/songlist")
        packlist_entry = source.getinfo("assets/songs/packlist")
        songlist = json.loads(source.read("assets/songs/songlist"))
        packlist = json.loads(source.read("assets/songs/packlist"))

        assigned_seen: set[str] = set()
        changed_songs = []
        original_sets: dict[str, str] = {}
        for song in songlist.get("songs", []):
            song_id = str(song.get("id", ""))
            if song_id not in pack_by_song:
                original_sets[song_id] = song.get("set")
                continue
            assigned_seen.add(song_id)
            pack_id = pack_by_song[song_id]
            expected_plan = next(
                item
                for item in pack_plans[pack_id]["songs"]
                if item["song_id"] == song_id
            )
            if (song.get("remote_dl") is True) != bool(
                expected_plan["download_required"]
            ):
                raise RuntimeError(f"remote_dl mismatch for {song_id}")
            changed_songs.append(
                {
                    "song_id": song_id,
                    "old_set": song.get("set"),
                    "new_set": pack_id,
                    "remote_dl": song.get("remote_dl") is True,
                }
            )
            song["set"] = pack_id
            song["purchase"] = pack_id
            song["world_unlock"] = False

        missing = sorted(set(pack_by_song) - assigned_seen)
        if missing:
            raise RuntimeError(f"Plan songs missing from songlist: {missing}")
        if len(changed_songs) != 193:
            raise RuntimeError(f"Expected 193 changed songs, got {len(changed_songs)}")
        if len(original_sets) != 31:
            raise RuntimeError(
                f"Expected 31 unchanged original songs, got {len(original_sets)}"
            )

        original_pack_ids = {
            str(pack.get("id")) for pack in packlist.get("packs", [])
        }
        retained_packs = [
            pack
            for pack in packlist.get("packs", [])
            if str(pack.get("id")) not in PACK_IDS
        ]
        for pack in plan["packs"]:
            retained_packs.append(make_pack_entry(pack))
        packlist["packs"] = retained_packs

        expected_pack_count = len(
            [pack_id for pack_id in original_pack_ids if pack_id not in PACK_IDS]
        ) + 4
        if len(packlist["packs"]) != expected_pack_count:
            raise RuntimeError("Packlist count mismatch")

        for pack_id in PACK_IDS:
            required_assets = [
                f"assets/songs/pack/1080_select_{pack_id}.png",
            ]
            if pack_id != "extend_4":
                required_assets.append(
                    f"assets/songs/pack/1080_small_{pack_id}.png"
                )
            missing_assets = [
                name for name in required_assets if name not in source.NameToInfo
            ]
            if missing_assets:
                raise RuntimeError(
                    f"Missing World Extend assets: {missing_assets}"
                )

        songlist_payload = json_bytes(songlist, 4)
        packlist_payload = json_bytes(packlist, 2)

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
                if entry.filename in (
                    "assets/songs/songlist",
                    "assets/songs/packlist",
                ):
                    continue
                copy_entry_raw(source, destination, entry)
                copied_flags[entry.filename] = entry.flag_bits

            destination.writestr(
                replacement_info(songlist_entry, "assets/songs/songlist"),
                songlist_payload,
            )
            destination.writestr(
                replacement_info(packlist_entry, "assets/songs/packlist"),
                packlist_payload,
            )

    restore_central_flags(output_apk, copied_flags)

    server_entries = 0
    server_runtime_bytes = 0
    with zipfile.ZipFile(input_server_zip, "r") as source_server:
        with zipfile.ZipFile(
            output_server_zip,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            allowZip64=True,
        ) as destination_server:
            source_songlist = source_server.getinfo("songlist")
            for entry in source_server.infolist():
                if entry.filename == "songlist":
                    continue
                copy_entry_raw(source_server, destination_server, entry)
                server_entries += 1
                server_runtime_bytes += entry.file_size
            destination_server.writestr(
                replacement_info(source_songlist, "songlist"),
                songlist_payload,
            )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input_apk": str(input_apk),
        "input_apk_sha256": sha256_file(input_apk),
        "plan": str(plan_path),
        "changed_song_count": len(changed_songs),
        "unchanged_original_song_count": len(original_sets),
        "remote_song_count": sum(
            song["remote_dl"] for song in changed_songs
        ),
        "local_song_count": sum(
            not song["remote_dl"] for song in changed_songs
        ),
        "pack_ids": PACK_IDS,
        "pack_count": len(packlist["packs"]),
        "removed_signature_entries": removed_signatures,
        "changed_songs": changed_songs,
        "output_apk": str(output_apk),
        "output_apk_bytes": output_apk.stat().st_size,
        "output_apk_sha256": sha256_file(output_apk),
        "server_zip": str(output_server_zip),
        "server_zip_bytes": output_server_zip.stat().st_size,
        "server_zip_sha256": sha256_file(output_server_zip),
        "server_runtime_entries": server_entries,
        "server_runtime_bytes": server_runtime_bytes,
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
                "local_songs": report["local_song_count"],
                "remote_songs": report["remote_song_count"],
                "packs": PACK_IDS,
                "apk_bytes": report["output_apk_bytes"],
                "server_zip_bytes": report["server_zip_bytes"],
                "report": str(report_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
