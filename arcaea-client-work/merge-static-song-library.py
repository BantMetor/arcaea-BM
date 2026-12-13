#!/usr/bin/env python3
"""Merge a local Arcaea song library into the bundled-only APK.

The APK rewrite follows ``prune-server-songs.py``: unchanged ZIP records are
copied without decompression, old signatures are removed, and JSON assets are
replaced.  Song metadata normalisation follows ArcHelperModule's custom-chart
snapshot rules: songs are placed in ``base``, only real difficulty files are
published, PST/PRS/FTR placeholders use rating -1, and custom indexes continue
after the highest bundled index.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import struct
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = WORK_ROOT.parent
DEFAULT_INPUT = WORK_ROOT / "output" / "Arcaea-Local-NoDownloads-Final.apk"
DEFAULT_OUTPUT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library-unsigned.apk"
DEFAULT_REPORT = WORK_ROOT / "output" / "Arcaea-Local-Static-Library.report.json"
DEFAULT_SONGS = PROJECT_ROOT / "to-do-songs" / "songs"
DEFAULT_BG_ZIP = PROJECT_ROOT / "bg.zip"

SONG_DIRS = ("assets/songs/songlist",)
DIFFICULTY_FILES = tuple(f"{slot}.aff" for slot in range(5))
AUDIO_FILES = ("base.ogg", "3.ogg")
VIDEO_FILES = ("video.mp4", "video_audio.ogg", "video_720.mp4", "video_1080.mp4")
COVER_FILES = ("base.jpg", "base_256.jpg")
DEFAULT_JACKET = "assets/img/default_jacket.jpg"
DEFAULT_JACKET_256 = "assets/img/default_jacket_256.jpg"
DEFAULT_LIGHT_BG = "base_light"
DEFAULT_CONFLICT_BG = "base_conflict"


@dataclass
class NewEntry:
    arcname: str
    source: Path | None = None
    payload: bytes | None = None


def sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def load_json(archive: zipfile.ZipFile, name: str) -> dict:
    return json.loads(archive.read(name))


def encode_json(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=4) + "\n").encode("utf-8")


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
    """Copy the original local ZIP record without decompression or recompression."""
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
    """Restore ZIP flag bits that zipfile normalises when closing the archive."""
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


def map_background_path(name: str) -> str:
    return "assets/img/" + name


def background_is_conflict(
    apk_entry: zipfile.ZipInfo | None,
    bg_entry: zipfile.ZipInfo,
) -> bool:
    if apk_entry is None:
        return False
    return (
        apk_entry.file_size != bg_entry.file_size
        or apk_entry.CRC != bg_entry.CRC
    )


def background_is_identical(
    apk_entry: zipfile.ZipInfo | None,
    bg_entry: zipfile.ZipInfo,
) -> bool:
    return bool(
        apk_entry is not None
        and apk_entry.file_size == bg_entry.file_size
        and apk_entry.CRC == bg_entry.CRC
    )


def actual_chart_slots(song_dir: Path) -> list[int]:
    slots = []
    for slot in range(5):
        candidate = song_dir / f"{slot}.aff"
        if candidate.is_file() and candidate.stat().st_size > 0:
            slots.append(slot)
    return slots


def default_background(side: int) -> str:
    return DEFAULT_LIGHT_BG if side == 0 else DEFAULT_CONFLICT_BG


def normalise_difficulties(
    source: dict,
    song_dir: Path,
) -> tuple[list[dict], list[int]]:
    slots = actual_chart_slots(song_dir)
    if not slots:
        return [], []

    source_meta = {
        int(item["ratingClass"]): item
        for item in source.get("difficulties", [])
        if isinstance(item, dict) and isinstance(item.get("ratingClass"), int)
    }
    result = []
    for slot in range(5):
        present = slot in slots
        if not present and slot > 2:
            continue
        meta = source_meta.get(slot, {})
        entry = {
            "ratingClass": slot,
            "chartDesigner": meta.get("chartDesigner", "") if present else "",
            "jacketDesigner": meta.get("jacketDesigner", "") if present else "",
            "rating": meta.get("rating", 0) if present else -1,
        }
        if present and meta.get("ratingPlus"):
            entry["ratingPlus"] = True
        if present and meta.get("ratingClassAlias"):
            entry["ratingClassAlias"] = meta["ratingClassAlias"]
        result.append(entry)
    return result, slots


def make_new_entries(
    source_apk: zipfile.ZipFile,
    song: dict,
    song_dir: Path,
    conflict_bg_names: set[str],
) -> tuple[dict | None, list[NewEntry], dict]:
    song_id = str(song.get("id", ""))
    if not song_id or song_id == "tutorial":
        return None, [], {"id": song_id, "status": "SKIPPED_SPECIAL"}

    difficulties, slots = normalise_difficulties(song, song_dir)
    if not slots:
        return None, [], {"id": song_id, "status": "SKIPPED_NO_CHART"}
    audio = next(
        (song_dir / name for name in AUDIO_FILES if (song_dir / name).is_file()),
        None,
    )
    if audio is None:
        return None, [], {"id": song_id, "status": "SKIPPED_NO_AUDIO"}

    entry = copy.deepcopy(song)
    entry["set"] = "base"
    entry["purchase"] = ""
    entry["remote_dl"] = False
    entry["world_unlock"] = False
    entry["difficulties"] = difficulties
    side = int(song.get("side", 1) or 0)
    background = str(song.get("bg", ""))
    if not background or background in conflict_bg_names:
        background = default_background(side)
    entry["bg"] = background
    if any(item["ratingClass"] == 3 for item in difficulties):
        entry["byd_local_unlock"] = True
    entry.pop("songlist_hidden", None)
    entry.pop("idx", None)

    files: list[NewEntry] = []
    base_prefix = f"assets/songs/{song_id}/"
    for name in AUDIO_FILES:
        path = song_dir / name
        if path.is_file() and path.stat().st_size > 0:
            files.append(NewEntry(base_prefix + name, source=path))
    for name in DIFFICULTY_FILES:
        path = song_dir / name
        if path.is_file() and path.stat().st_size > 0:
            files.append(NewEntry(base_prefix + name, source=path))
    for name in VIDEO_FILES:
        path = song_dir / name
        if path.is_file() and path.stat().st_size > 0:
            files.append(NewEntry(base_prefix + name, source=path))

    cover = next(
        (song_dir / name for name in COVER_FILES if (song_dir / name).is_file()),
        None,
    )
    cover_256 = song_dir / "base_256.jpg"
    if cover is None:
        files.append(
            NewEntry(base_prefix + "base.jpg", payload=source_apk.read(DEFAULT_JACKET))
        )
        files.append(
            NewEntry(
                base_prefix + "base_256.jpg",
                payload=source_apk.read(DEFAULT_JACKET_256),
            )
        )
    else:
        files.append(NewEntry(base_prefix + "base.jpg", source=cover))
        files.append(
            NewEntry(
                base_prefix + "base_256.jpg",
                source=cover_256 if cover_256.is_file() else cover,
            )
        )

    report = {
        "id": song_id,
        "status": "ADDED",
        "charts": slots,
        "background": background,
        "background_fallback": background != song.get("bg", ""),
        "files": len(files),
        "bytes": sum(
            item.source.stat().st_size
            if item.source is not None
            else len(item.payload or b"")
            for item in files
        ),
    }
    return entry, files, report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--songs-dir", type=Path, default=DEFAULT_SONGS)
    parser.add_argument("--bg-zip", type=Path, default=DEFAULT_BG_ZIP)
    parser.add_argument("--output-apk", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_apk = args.input_apk.resolve()
    songs_dir = args.songs_dir.resolve()
    bg_zip_path = args.bg_zip.resolve()
    output_apk = args.output_apk.resolve()
    report_path = args.report.resolve()

    if not args.dry_run and output_apk.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_apk}")
    if output_apk == input_apk:
        raise RuntimeError("Input and output must be different files")

    library = json.loads((songs_dir / "songlist").read_text(encoding="utf-8"))
    library_songs = library.get("songs", [])
    if not isinstance(library_songs, list):
        raise RuntimeError("Library songlist has no songs array")

    with zipfile.ZipFile(input_apk, "r") as source_apk:
        current = load_json(source_apk, "assets/songs/songlist")
        current_songs = current.get("songs", [])
        current_by_id = {str(song["id"]): song for song in current_songs}
        current_max_idx = max(int(song["idx"]) for song in current_songs)
        apk_bg_entries = {
            entry.filename: entry
            for entry in source_apk.infolist()
            if entry.filename.startswith("assets/img/")
        }

        bg_replacements: list[NewEntry] = []
        bg_conflicts = []
        bg_identical = 0
        bg_new = 0
        with zipfile.ZipFile(bg_zip_path, "r") as bg_zip:
            for bg_entry in bg_zip.infolist():
                if bg_entry.is_dir() or not bg_entry.filename.startswith("bg/"):
                    continue
                target = map_background_path(bg_entry.filename)
                existing = apk_bg_entries.get(target)
                if background_is_identical(existing, bg_entry):
                    bg_identical += 1
                    continue
                if background_is_conflict(existing, bg_entry):
                    bg_conflicts.append({"name": bg_entry.filename, "target": target})
                    continue
                bg_replacements.append(
                    NewEntry(target, payload=bg_zip.read(bg_entry))
                )
                bg_new += 1

        conflict_bg_names = {
            Path(item["name"]).name.split(".")[0].removesuffix("_clear")
            for item in bg_conflicts
        }
        added_songs = []
        skipped_songs = []
        asset_entries: list[NewEntry] = list(bg_replacements)
        next_idx = current_max_idx + 1

        for song in library_songs:
            song_id = str(song.get("id", ""))
            if song_id in current_by_id:
                skipped_songs.append({"id": song_id, "status": "KEPT_EXISTING"})
                continue
            song_dir = songs_dir / song_id
            if not song_dir.is_dir():
                skipped_songs.append({"id": song_id, "status": "SKIPPED_NO_DIRECTORY"})
                continue
            entry, files, item_report = make_new_entries(
                source_apk, song, song_dir, conflict_bg_names
            )
            if entry is None:
                skipped_songs.append(item_report)
                continue
            entry["idx"] = next_idx
            next_idx += 1
            current_songs.append(entry)
            added_songs.append(item_report)
            asset_entries.extend(files)

        current["songs"] = current_songs
        replacement_songlist = encode_json(current)

        existing_names = set(source_apk.namelist())
        added_names = set()
        for item in asset_entries:
            if item.arcname in existing_names:
                raise RuntimeError(f"New asset collides with APK entry: {item.arcname}")
            if item.arcname in added_names:
                raise RuntimeError(f"Duplicate new asset: {item.arcname}")
            added_names.add(item.arcname)

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": args.dry_run,
            "input": str(input_apk),
            "input_sha256": sha256_file(input_apk),
            "library": str(songs_dir),
            "library_song_count": len(library_songs),
            "current_song_count": len(current_by_id),
            "added_song_count": len(added_songs),
            "skipped_song_count": len(skipped_songs),
            "final_song_count": len(current_songs),
            "next_free_idx": next_idx,
            "background_identical": bg_identical,
            "background_new": bg_new,
            "background_conflicts": bg_conflicts,
            "background_fallback_count": sum(
                1 for item in added_songs if item.get("background_fallback")
            ),
            "asset_entry_count": len(asset_entries),
            "asset_bytes": sum(
                item.source.stat().st_size
                if item.source is not None
                else len(item.payload or b"")
                for item in asset_entries
            ),
            "added_songs": added_songs,
            "skipped_songs": skipped_songs,
        }

        if not args.dry_run:
            output_apk.parent.mkdir(parents=True, exist_ok=True)
            copied_flags: dict[str, int] = {}
            removed_signatures = 0
            with zipfile.ZipFile(
                output_apk,
                "w",
                compression=zipfile.ZIP_DEFLATED,
                allowZip64=True,
            ) as destination:
                for entry in source_apk.infolist():
                    if is_signature_entry(entry.filename):
                        removed_signatures += 1
                        continue
                    if entry.filename in SONG_DIRS:
                        continue
                    copy_entry_raw(source_apk, destination, entry)
                    copied_flags[entry.filename] = entry.flag_bits
                destination.writestr(
                    zipfile.ZipInfo("assets/songs/songlist"),
                    replacement_songlist,
                    compress_type=zipfile.ZIP_DEFLATED,
                )
                for item in asset_entries:
                    info = zipfile.ZipInfo(item.arcname)
                    if item.source is not None:
                        destination.write(
                            item.source,
                            item.arcname,
                            compress_type=zipfile.ZIP_DEFLATED,
                        )
                    else:
                        destination.writestr(
                            info,
                            item.payload or b"",
                            compress_type=zipfile.ZIP_DEFLATED,
                        )

            restore_central_flags(output_apk, copied_flags)
            report["removed_signature_entries"] = removed_signatures
            report["output_unsigned"] = str(output_apk)
            report["output_unsigned_sha256"] = sha256_file(output_apk)
            report["output_unsigned_bytes"] = output_apk.stat().st_size

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(
        {
            "dry_run": report["dry_run"],
            "added_song_count": report["added_song_count"],
            "final_song_count": report["final_song_count"],
            "background_new": report["background_new"],
            "background_conflicts": len(report["background_conflicts"]),
            "background_fallback_count": report["background_fallback_count"],
            "asset_entry_count": report["asset_entry_count"],
            "asset_bytes": report["asset_bytes"],
            "report": str(report_path),
            "output_unsigned": report.get("output_unsigned"),
        },
        ensure_ascii=False,
        indent=2,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
