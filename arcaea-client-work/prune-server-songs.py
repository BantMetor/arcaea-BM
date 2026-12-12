#!/usr/bin/env python3
"""Build an Arcaea APK containing only songs bundled in the client."""

from __future__ import annotations

import copy
import hashlib
import json
import re
import struct
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK_ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = WORK_ROOT / "output" / "Arcaea-Local-Final.apk"
DEFAULT_OUTPUT = WORK_ROOT / "output" / "Arcaea-Local-Bundled-Only-unsigned.apk"
DEFAULT_REPORT = WORK_ROOT / "output" / "Arcaea-Local-Bundled-Only.report.json"

# Songs whose complete audio and standard charts are packaged in the APK.
KEEP_SONG_IDS = frozenset(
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

MANIFESTS = frozenset(
    {
        "assets/songs/songlist",
        "assets/songs/packlist",
        "assets/songs/unlocks",
    }
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def load_json(apk: zipfile.ZipFile, name: str) -> dict:
    return json.loads(apk.read(name))


def encode_json(value: dict, indent: int) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=indent) + "\n"
    ).encode("utf-8")


def tombstone_songlist_bytes(raw: bytes) -> bytes:
    """Replace removed top-level song objects without reserializing the document."""
    text = raw.decode("utf-8")
    songs_match = re.search(r'"songs"\s*:\s*\[', text)
    if not songs_match:
        raise RuntimeError("Unable to locate songs array")

    array_start = songs_match.end() - 1
    spans = []
    in_string = False
    escaped = False
    depth = 0
    object_start = None

    for index in range(array_start + 1, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            if depth == 0:
                object_start = index
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0 and object_start is not None:
                spans.append((object_start, index + 1))
                object_start = None
        elif char == "]" and depth == 0:
            break

    pieces = []
    position = 0
    replaced = 0
    for start, end in spans:
        song = json.loads(text[start:end])
        if song["id"] in KEEP_SONG_IDS:
            continue
        pieces.append(text[position:start])
        pieces.append(
            json.dumps(
                {
                    "idx": song["idx"],
                    "id": song["id"],
                    "deleted": True,
                },
                ensure_ascii=False,
                indent=4,
            )
        )
        position = end
        replaced += 1
    pieces.append(text[position:])

    if replaced != 530:
        raise RuntimeError(f"Expected 530 tombstones, got {replaced}")
    return "".join(pieces).encode("utf-8")


def build_replacements(
    apk: zipfile.ZipFile, tombstone_songs: bool = False
) -> tuple[dict[str, bytes], dict]:
    song_data = load_json(apk, "assets/songs/songlist")
    pack_data = load_json(apk, "assets/songs/packlist")
    unlock_data = load_json(apk, "assets/songs/unlocks")

    original_pack_count = len(pack_data["packs"])
    original_unlock_count = len(unlock_data["unlocks"])
    original_song_ids = {song["id"] for song in song_data["songs"]}
    missing = sorted(KEEP_SONG_IDS - original_song_ids)
    if missing:
        raise RuntimeError(f"Keep-list IDs missing from songlist: {missing}")

    if tombstone_songs:
        processed_songs = []
        for song in song_data["songs"]:
            if song["id"] in KEEP_SONG_IDS:
                processed_songs.append(song)
            else:
                processed_songs.append(
                    {"idx": song["idx"], "id": song["id"], "deleted": True}
                )
        kept_songs = [
            song for song in processed_songs if "deleted" not in song
        ]
        song_data["songs"] = processed_songs
    else:
        kept_songs = [
            song for song in song_data["songs"] if song["id"] in KEEP_SONG_IDS
        ]
        for index, song in enumerate(kept_songs):
            song["idx"] = index
        song_data["songs"] = kept_songs

    kept_sets = {song["set"] for song in kept_songs}
    kept_packs = [
        pack for pack in pack_data["packs"] if pack["id"] in kept_sets
    ]
    kept_pack_ids = {pack["id"] for pack in kept_packs}
    if kept_pack_ids != kept_sets:
        raise RuntimeError(
            f"Pack definitions missing for sets: {sorted(kept_sets - kept_pack_ids)}"
        )
    pack_data["packs"] = kept_packs

    kept_unlocks = [
        unlock
        for unlock in unlock_data["unlocks"]
        if unlock["songId"] in KEEP_SONG_IDS
    ]
    for unlock in kept_unlocks:
        for condition in unlock.get("conditions", []):
            referenced_id = condition.get("song_id")
            if referenced_id and referenced_id not in KEEP_SONG_IDS:
                raise RuntimeError(
                    f"Kept unlock {unlock['songId']} references removed song "
                    f"{referenced_id}"
                )
    unlock_data["unlocks"] = kept_unlocks

    replacements = {
        "assets/songs/songlist": encode_json(song_data, 4),
        "assets/songs/packlist": encode_json(pack_data, 2),
        "assets/songs/unlocks": encode_json(unlock_data, 2),
    }

    removed_song_ids = sorted(original_song_ids - KEEP_SONG_IDS)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "original_song_count": len(original_song_ids),
        "original_pack_count": original_pack_count,
        "original_unlock_count": original_unlock_count,
        "keep_song_count": len(kept_songs),
        "remove_song_count": len(removed_song_ids),
        "keep_song_ids": sorted(KEEP_SONG_IDS),
        "remove_song_ids": removed_song_ids,
        "keep_pack_ids": sorted(kept_pack_ids),
        "remove_pack_count": original_pack_count - len(kept_pack_ids),
        "keep_unlock_count": len(kept_unlocks),
        "remove_unlock_count": original_unlock_count - len(kept_unlocks),
    }
    return replacements, report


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
    """Copy the original local ZIP record without decompressing or recompressing."""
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
    """Restore ZIP flag bits that zipfile normalizes when closing the archive."""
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
            if flags & 0x0800:
                name = name_bytes.decode("utf-8")
            else:
                name = name_bytes.decode("cp437")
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


def main() -> int:
    resources_only = "--resources-only" in sys.argv
    songlist_only = "--songlist-only" in sys.argv
    songlist_unlocks = "--songlist-unlocks" in sys.argv
    tombstone_songs = "--tombstone-songs" in sys.argv
    surgical_tombstone = "--surgical-tombstone" in sys.argv
    hide_songs = "--hide-songs" in sys.argv
    reserialize_songlist = "--reserialize-songlist" in sys.argv
    replace_classes3 = None
    replace_classes2 = None
    replace_libcocos = None
    raw_arguments = sys.argv[1:]
    for argument in raw_arguments:
        if argument.startswith("--replace-classes3="):
            replace_classes3 = Path(argument.split("=", 1)[1]).resolve()
        if argument.startswith("--replace-classes2="):
            replace_classes2 = Path(argument.split("=", 1)[1]).resolve()
        if argument.startswith("--replace-libcocos="):
            replace_libcocos = Path(argument.split("=", 1)[1]).resolve()
    arguments = [
        argument
        for argument in raw_arguments
        if argument
        not in {
            "--resources-only",
            "--songlist-only",
            "--songlist-unlocks",
            "--tombstone-songs",
            "--surgical-tombstone",
            "--hide-songs",
            "--reserialize-songlist",
        }
        and not argument.startswith("--replace-classes3=")
        and not argument.startswith("--replace-classes2=")
        and not argument.startswith("--replace-libcocos=")
    ]
    input_apk = Path(arguments[0]).resolve() if len(arguments) > 0 else DEFAULT_INPUT
    output_apk = Path(arguments[1]).resolve() if len(arguments) > 1 else DEFAULT_OUTPUT
    report_path = Path(arguments[2]).resolve() if len(arguments) > 2 else DEFAULT_REPORT

    if input_apk == output_apk:
        raise RuntimeError("Input and output must be different files")
    if not input_apk.is_file():
        raise FileNotFoundError(input_apk)
    if output_apk.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {output_apk}")

    output_apk.parent.mkdir(parents=True, exist_ok=True)
    removed_entries = 0
    copied_entries = 0
    copied_flags: dict[str, int] = {}

    with zipfile.ZipFile(input_apk, "r") as source:
        replacements, report = build_replacements(source, tombstone_songs)
        if resources_only:
            replacements = {}
        elif hide_songs:
            hidden_song_data = load_json(
                source, "assets/songs/songlist"
            )
            for song in hidden_song_data["songs"]:
                if song["id"] not in KEEP_SONG_IDS:
                    song["songlist_hidden"] = True
            replacements = {
                "assets/songs/songlist": encode_json(hidden_song_data, 4)
            }
        elif surgical_tombstone:
            replacements = {
                "assets/songs/songlist": tombstone_songlist_bytes(
                    source.read("assets/songs/songlist")
                )
            }
        elif reserialize_songlist:
            replacements = {
                "assets/songs/songlist": encode_json(
                    load_json(source, "assets/songs/songlist"), 4
                )
            }
        elif songlist_only:
            replacements = {
                "assets/songs/songlist": replacements["assets/songs/songlist"]
            }
        elif songlist_unlocks:
            replacements = {
                "assets/songs/songlist": replacements["assets/songs/songlist"],
                "assets/songs/unlocks": replacements["assets/songs/unlocks"],
            }
        elif tombstone_songs:
            replacements = {
                "assets/songs/songlist": replacements["assets/songs/songlist"],
                "assets/songs/packlist": replacements["assets/songs/packlist"],
                "assets/songs/unlocks": replacements["assets/songs/unlocks"],
            }
        report["resources_only"] = resources_only
        report["songlist_only"] = songlist_only
        report["songlist_unlocks"] = songlist_unlocks
        report["tombstone_songs"] = tombstone_songs
        report["reserialize_songlist"] = reserialize_songlist
        report["surgical_tombstone"] = surgical_tombstone
        report["hide_songs"] = hide_songs
        if replace_classes3 is not None:
            if not replace_classes3.is_file():
                raise FileNotFoundError(replace_classes3)
            replacements["classes3.dex"] = replace_classes3.read_bytes()
            report["replacement_classes3"] = str(replace_classes3)
        if replace_classes2 is not None:
            if not replace_classes2.is_file():
                raise FileNotFoundError(replace_classes2)
            replacements["classes2.dex"] = replace_classes2.read_bytes()
            report["replacement_classes2"] = str(replace_classes2)
        if replace_libcocos is not None:
            if not replace_libcocos.is_file():
                raise FileNotFoundError(replace_libcocos)
            replacements[
                "lib/arm64-v8a/libcocos2dcpp.so"
            ] = replace_libcocos.read_bytes()
            report["replacement_libcocos"] = str(replace_libcocos)

        replacement_entries = {
            name: source.getinfo(name) for name in replacements
        }

        with zipfile.ZipFile(
            output_apk,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            allowZip64=True,
        ) as destination:
            for entry in source.infolist():
                name = entry.filename
                if (
                    name.startswith("assets/songs/dl_")
                    and not name.lower().endswith((".jpg", ".jpeg", ".png"))
                ) or is_signature_entry(name):
                    removed_entries += 1
                    continue
                if name in replacements:
                    continue
                copy_entry_raw(source, destination, entry)
                copied_flags[name] = entry.flag_bits
                copied_entries += 1

            for name, payload in replacements.items():
                original_info = replacement_entries[name]
                output_info = zipfile.ZipInfo(name, original_info.date_time)
                output_info.compress_type = zipfile.ZIP_DEFLATED
                output_info.create_system = original_info.create_system
                output_info.external_attr = original_info.external_attr
                destination.writestr(output_info, payload)
                copied_entries += 1

    restore_central_flags(output_apk, copied_flags)

    report.update(
        {
            "input": str(input_apk),
            "input_sha256": sha256_file(input_apk),
            "output_unsigned": str(output_apk),
            "output_unsigned_sha256": sha256_file(output_apk),
            "removed_zip_entries": removed_entries,
            "copied_zip_entries": copied_entries,
        }
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"Input:             {input_apk}")
    print(f"Unsigned output:   {output_apk}")
    print(f"Report:            {report_path}")
    print(f"Kept songs:        {report['keep_song_count']}")
    print(f"Removed songs:     {report['remove_song_count']}")
    print(f"Removed ZIP items: {removed_entries}")
    print(f"Output SHA256:     {report['output_unsigned_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
