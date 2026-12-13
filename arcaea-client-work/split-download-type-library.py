#!/usr/bin/env python3
"""Move added charts rated 11+ from the APK to the server download library."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import shutil
import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library-Rated.apk"
DEFAULT_APK = WORK_ROOT / "output" / "Arcaea-Local-DownloadLibrary-unsigned.apk"
DEFAULT_SERVER_ZIP = WORK_ROOT / "output" / "arcaea-download-library-11plus.zip"
DEFAULT_REPORT = WORK_ROOT / "output" / "Arcaea-Local-DownloadLibrary.report.json"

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

SERVER_RUNTIME_FILES = frozenset(
    {
        "0.aff",
        "1.aff",
        "2.aff",
        "3.aff",
        "4.aff",
        "base.ogg",
        "3.ogg",
        "video.mp4",
        "video_audio.ogg",
        "video_720.mp4",
        "video_1080.mp4",
    }
)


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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-apk", type=Path, default=DEFAULT_APK)
    parser.add_argument("--server-zip", type=Path, default=DEFAULT_SERVER_ZIP)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_apk = args.input_apk.resolve()
    output_apk = args.output_apk.resolve()
    server_zip_path = args.server_zip.resolve()
    report_path = args.report.resolve()

    if output_apk.exists():
        raise FileExistsError(f"Refusing to overwrite: {output_apk}")
    if server_zip_path.exists():
        raise FileExistsError(f"Refusing to overwrite: {server_zip_path}")

    with zipfile.ZipFile(input_apk, "r") as source:
        songlist_entry = source.getinfo("assets/songs/songlist")
        data = json.loads(source.read("assets/songs/songlist"))
        songs = data.get("songs", [])

        remote_ids: set[str] = set()
        local_ids: set[str] = set()
        missing_original = set(ORIGINAL_SONG_IDS)
        for song in songs:
            song_id = str(song.get("id", ""))
            missing_original.discard(song_id)
            if song_id in ORIGINAL_SONG_IDS:
                continue
            actual = [
                difficulty
                for difficulty in song.get("difficulties", [])
                if difficulty.get("rating", -1) != -1
            ]
            if any(int(difficulty["rating"]) >= 11 for difficulty in actual):
                remote_ids.add(song_id)
                song["remote_dl"] = True
                song["world_unlock"] = False
            else:
                local_ids.add(song_id)
                song["remote_dl"] = False

        if missing_original:
            raise RuntimeError(
                f"Original song IDs missing: {sorted(missing_original)}"
            )
        if len(remote_ids) != 127:
            raise RuntimeError(f"Expected 127 remote songs, got {len(remote_ids)}")
        if len(local_ids) != 66:
            raise RuntimeError(f"Expected 66 local added songs, got {len(local_ids)}")

        songlist_payload = (
            json.dumps(data, ensure_ascii=False, indent=4) + "\n"
        ).encode("utf-8")

        server_entries = 0
        server_bytes = 0
        removed_entries = 0
        removed_bytes = 0
        cover_alias_entries = 0
        copied_flags: dict[str, int] = {}
        removed_signatures = 0

        output_apk.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(
            server_zip_path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True
        ) as server_zip:
            server_zip.writestr("songlist", songlist_payload)

            with zipfile.ZipFile(
                output_apk, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True
            ) as destination:
                for entry in source.infolist():
                    if is_signature_entry(entry.filename):
                        removed_signatures += 1
                        continue
                    if entry.filename == "assets/songs/songlist":
                        continue

                    parts = entry.filename.split("/")
                    is_remote_runtime = (
                        len(parts) == 4
                        and parts[:2] == ["assets", "songs"]
                        and parts[2] in remote_ids
                        and parts[3] in SERVER_RUNTIME_FILES
                    )
                    if is_remote_runtime:
                        server_info = zipfile.ZipInfo(
                            f"{parts[2]}/{parts[3]}", entry.date_time
                        )
                        server_info.compress_type = zipfile.ZIP_DEFLATED
                        with source.open(entry, "r") as source_stream:
                            with server_zip.open(server_info, "w") as server_stream:
                                shutil.copyfileobj(source_stream, server_stream)
                        server_entries += 1
                        server_bytes += entry.file_size
                        removed_entries += 1
                        removed_bytes += entry.file_size
                        continue

                    copy_entry_raw(source, destination, entry)
                    copied_flags[entry.filename] = entry.flag_bits

                output_info = zipfile.ZipInfo(
                    "assets/songs/songlist", songlist_entry.date_time
                )
                output_info.compress_type = zipfile.ZIP_DEFLATED
                output_info.create_system = songlist_entry.create_system
                output_info.external_attr = songlist_entry.external_attr
                destination.writestr(output_info, songlist_payload)

                # Download-type songs use the dl_<song_id> cover cache path
                # even when the original cover remains in the normal song
                # directory. Keep both aliases so the song-select list does
                # not fall back to a blank/default jacket.
                for song_id in sorted(remote_ids):
                    for cover_name in ("base.jpg", "base_256.jpg"):
                        source_name = f"assets/songs/{song_id}/{cover_name}"
                        if source_name not in source.NameToInfo:
                            source_name = f"assets/songs/{song_id}/base.jpg"
                        if source_name not in source.NameToInfo:
                            continue
                        source_entry = source.getinfo(source_name)
                        alias_info = zipfile.ZipInfo(
                            f"assets/songs/dl_{song_id}/{cover_name}",
                            source_entry.date_time,
                        )
                        alias_info.compress_type = zipfile.ZIP_DEFLATED
                        with source.open(source_entry, "r") as source_stream:
                            with destination.open(alias_info, "w") as output_stream:
                                shutil.copyfileobj(source_stream, output_stream)
                        cover_alias_entries += 1

    restore_central_flags(output_apk, copied_flags)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input": str(input_apk),
        "input_bytes": input_apk.stat().st_size,
        "input_sha256": sha256_file(input_apk),
        "remote_song_count": len(remote_ids),
        "local_added_song_count": len(local_ids),
        "remote_song_ids": sorted(remote_ids),
        "local_added_song_ids": sorted(local_ids),
        "removed_runtime_entries": removed_entries,
        "removed_runtime_bytes": removed_bytes,
        "removed_signature_entries": removed_signatures,
        "cover_alias_entries": cover_alias_entries,
        "output_unsigned_apk": str(output_apk),
        "output_unsigned_bytes": output_apk.stat().st_size,
        "output_unsigned_sha256": sha256_file(output_apk),
        "server_zip": str(server_zip_path),
        "server_zip_bytes": server_zip_path.stat().st_size,
        "server_zip_sha256": sha256_file(server_zip_path),
        "server_runtime_entries": server_entries,
        "server_runtime_bytes": server_bytes,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "remote_songs": report["remote_song_count"],
                "local_added_songs": report["local_added_song_count"],
                "removed_mib": round(removed_bytes / 2**20, 2),
                "apk_bytes": report["output_unsigned_bytes"],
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
