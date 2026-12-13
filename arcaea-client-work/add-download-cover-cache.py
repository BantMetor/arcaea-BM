#!/usr/bin/env python3
"""Add dl_<song_id> cover aliases required by remote_dl song cards."""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
HELPER_PATH = WORK_ROOT / "split-download-type-library.py"
DEFAULT_INPUT = WORK_ROOT / "output" / "Arcaea-Local-DownloadLibrary.apk"
DEFAULT_OUTPUT = WORK_ROOT / "output" / "Arcaea-Local-DownloadLibrary-Covers-unsigned.apk"
DEFAULT_REPORT = WORK_ROOT / "output" / "Arcaea-Local-DownloadLibrary-Covers.report.json"


def load_helper():
    spec = importlib.util.spec_from_file_location("arcaea_split_helper", HELPER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {HELPER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-apk", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-apk", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--preview-ogg", type=Path)
    parser.add_argument("--preview-dir", type=Path)
    args = parser.parse_args()

    helper = load_helper()
    input_apk = args.input_apk.resolve()
    output_apk = args.output_apk.resolve()
    report_path = args.report.resolve()
    if output_apk.exists():
        raise FileExistsError(f"Refusing to overwrite: {output_apk}")

    with zipfile.ZipFile(input_apk, "r") as source:
        data = json.loads(source.read("assets/songs/songlist"))
        remote_ids = [
            str(song["id"])
            for song in data.get("songs", [])
            if song.get("remote_dl") is True
        ]
        copied_flags: dict[str, int] = {}
        removed_signatures = 0
        alias_count = 0
        preview_count = 0
        preview_bytes = b""
        preview_files: dict[str, bytes] = {}
        if args.preview_ogg is not None:
            preview_path = args.preview_ogg.resolve()
            if not preview_path.is_file():
                raise FileNotFoundError(preview_path)
            preview_bytes = preview_path.read_bytes()
        preview_dir = args.preview_dir.resolve() if args.preview_dir is not None else None
        if preview_dir is not None and not preview_dir.is_dir():
            raise FileNotFoundError(preview_dir)
        for song_id in remote_ids:
            preview_path = (
                preview_dir / f"{song_id}.ogg"
                if preview_dir is not None
                else None
            )
            payload = (
                preview_path.read_bytes()
                if preview_path is not None and preview_path.is_file()
                else preview_bytes
            )
            if payload:
                preview_files[f"assets/songs/dl_{song_id}/preview.ogg"] = payload

        with zipfile.ZipFile(
            output_apk,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            allowZip64=True,
        ) as destination:
            for entry in source.infolist():
                if helper.is_signature_entry(entry.filename):
                    removed_signatures += 1
                    continue
                if entry.filename in preview_files:
                    continue
                helper.copy_entry_raw(source, destination, entry)
                copied_flags[entry.filename] = entry.flag_bits

            for song_id in sorted(remote_ids):
                base_jpg = f"assets/songs/{song_id}/base.jpg"
                base_256 = f"assets/songs/{song_id}/base_256.jpg"
                for cover_name in ("base.jpg", "base_256.jpg"):
                    source_name = (
                        base_256 if cover_name == "base_256.jpg" else base_jpg
                    )
                    if source_name not in source.NameToInfo:
                        source_name = base_jpg
                    if source_name not in source.NameToInfo:
                        continue
                    source_entry = source.getinfo(source_name)
                    alias_name = f"assets/songs/dl_{song_id}/{cover_name}"
                    if alias_name in source.NameToInfo:
                        continue
                    alias_info = zipfile.ZipInfo(alias_name, source_entry.date_time)
                    alias_info.compress_type = zipfile.ZIP_DEFLATED
                    with source.open(source_entry, "r") as source_stream:
                        with destination.open(alias_info, "w") as output_stream:
                            shutil.copyfileobj(source_stream, output_stream)
                    alias_count += 1
                preview_name = f"assets/songs/dl_{song_id}/preview.ogg"
                preview_payload = preview_files.get(preview_name)
                if preview_payload:
                    source_entry = source.getinfo(
                        preview_name
                        if preview_name in source.NameToInfo
                        else f"assets/songs/{song_id}/base.jpg"
                    )
                    preview_info = zipfile.ZipInfo(
                        preview_name,
                        source_entry.date_time,
                    )
                    preview_info.compress_type = zipfile.ZIP_STORED
                    preview_info.create_system = source_entry.create_system
                    preview_info.external_attr = source_entry.external_attr
                    destination.writestr(preview_info, preview_payload)
                    copied_flags[preview_name] = source_entry.flag_bits
                    preview_count += 1

    helper.restore_central_flags(output_apk, copied_flags)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "input": str(input_apk),
        "input_sha256": helper.sha256_file(input_apk),
        "remote_song_count": len(remote_ids),
        "cover_alias_entries": alias_count,
        "preview_entries": preview_count,
        "preview_directory": str(preview_dir) if preview_dir is not None else None,
        "removed_signature_entries": removed_signatures,
        "output_unsigned": str(output_apk),
        "output_unsigned_bytes": output_apk.stat().st_size,
        "output_unsigned_sha256": helper.sha256_file(output_apk),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
