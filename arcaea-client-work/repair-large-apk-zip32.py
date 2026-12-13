#!/usr/bin/env python3
"""Convert a ZIP64-extra APK whose values fit ZIP32 into a standard ZIP32 APK.

Some Windows zipalign replacements treat every offset above 2 GiB as a ZIP64
offset and write 0xFFFFFFFF plus a ZIP64 extra field. Android's apksigner reads
the central directory but not those ZIP64 extra fields. When every real value
still fits in 32 bits, this tool restores the values in place and removes the
unnecessary ZIP64 trailers.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


UINT32_MAX = 0xFFFFFFFF
ZIP64_EXTRA_ID = 0x0001
EOCD_SIGNATURE = 0x06054B50
ZIP64_EOCD_SIGNATURE = 0x06064B50
ZIP64_LOCATOR_SIGNATURE = 0x07064B50
CENTRAL_SIGNATURE = 0x02014B50


def parse_zip64_extra(extra: bytes) -> list[int]:
    values = []
    position = 0
    while position + 4 <= len(extra):
        header_id, size = struct.unpack_from("<HH", extra, position)
        position += 4
        payload = extra[position : position + size]
        position += size
        if header_id != ZIP64_EXTRA_ID:
            continue
        cursor = 0
        while cursor + 8 <= len(payload):
            values.append(struct.unpack_from("<Q", payload, cursor)[0])
            cursor += 8
        if cursor + 4 <= len(payload):
            values.append(struct.unpack_from("<I", payload, cursor)[0])
    return values


def repair(path: Path) -> dict:
    with path.open("r+b") as stream:
        stream.seek(0, 2)
        original_size = stream.tell()
        stream.seek(max(0, original_size - 300))
        tail = stream.read()
        tail_base = original_size - len(tail)

        zip64_rel = tail.rfind(b"PK\x06\x06")
        if zip64_rel < 0:
            raise RuntimeError("ZIP64 end-of-central-directory record not found")
        zip64_offset = tail_base + zip64_rel
        stream.seek(zip64_offset + 4)
        zip64_data = stream.read(52)
        (
            zip64_size,
            version_made,
            version_needed,
            disk,
            central_disk,
            entries_on_disk,
            entry_count,
            central_size,
            central_offset,
        ) = struct.unpack("<QHHIIQQQQ", zip64_data)
        if zip64_size < 44:
            raise RuntimeError(f"Unsupported ZIP64 record size: {zip64_size}")

        locator_offset = zip64_offset + 12 + zip64_size
        stream.seek(locator_offset)
        locator = stream.read(20)
        locator_repaired = False
        if len(locator) != 20 or struct.unpack_from("<I", locator)[0] != ZIP64_LOCATOR_SIGNATURE:
            if len(locator) != 20:
                raise RuntimeError("ZIP64 locator slot is missing")
            stream.seek(locator_offset)
            stream.write(
                struct.pack(
                    "<IIQI",
                    ZIP64_LOCATOR_SIGNATURE,
                    0,
                    zip64_offset,
                    1,
                )
            )
            locator_repaired = True

        eocd_offset = locator_offset + 20
        stream.seek(eocd_offset)
        eocd = stream.read(22)
        if len(eocd) != 22 or struct.unpack_from("<I", eocd)[0] != EOCD_SIGNATURE:
            raise RuntimeError("End-of-central-directory record missing or malformed")

        if entry_count >= 0xFFFF:
            raise RuntimeError("Entry count does not fit ZIP32")
        if entries_on_disk != entry_count:
            raise RuntimeError("Multi-disk ZIP archives are not supported")
        if central_offset >= UINT32_MAX or central_size >= UINT32_MAX:
            raise RuntimeError("Central directory does not fit ZIP32")

        restored_offsets = 0
        restored_values = 0
        stream.seek(central_offset)
        central_end = central_offset + central_size
        for index in range(entry_count):
            header_offset = stream.tell()
            if header_offset + 46 > central_end:
                raise RuntimeError(f"Truncated central record #{index + 1}")
            header = bytearray(stream.read(46))
            if struct.unpack_from("<I", header)[0] != CENTRAL_SIGNATURE:
                raise RuntimeError(f"Invalid central record #{index + 1}")

            compressed_size = struct.unpack_from("<I", header, 20)[0]
            uncompressed_size = struct.unpack_from("<I", header, 24)[0]
            name_length, extra_length, comment_length = struct.unpack_from(
                "<HHH", header, 28
            )
            disk_start = struct.unpack_from("<H", header, 34)[0]
            local_offset = struct.unpack_from("<I", header, 42)[0]
            name = stream.read(name_length)
            extra = stream.read(extra_length)
            stream.seek(comment_length, 1)

            placeholders = [
                compressed_size == UINT32_MAX,
                uncompressed_size == UINT32_MAX,
                local_offset == UINT32_MAX,
            ]
            zip64_values = parse_zip64_extra(extra) if any(placeholders) else []
            if disk_start == 0xFFFF and len(zip64_values) > len(placeholders):
                raise RuntimeError(
                    f"Unexpected ZIP64 disk value in {name.decode('utf-8', 'replace')}"
                )
            if sum(placeholders) > len(zip64_values):
                raise RuntimeError(
                    f"Missing ZIP64 values in {name.decode('utf-8', 'replace')}"
                )

            cursor = 0
            if placeholders[0]:
                compressed_size = zip64_values[cursor]
                cursor += 1
            if placeholders[1]:
                uncompressed_size = zip64_values[cursor]
                cursor += 1
            if placeholders[2]:
                local_offset = zip64_values[cursor]

            for label, value in (
                ("compressed size", compressed_size),
                ("uncompressed size", uncompressed_size),
                ("local offset", local_offset),
            ):
                if value >= UINT32_MAX:
                    raise RuntimeError(
                        f"{label} does not fit ZIP32 for "
                        f"{name.decode('utf-8', 'replace')}: {value}"
                    )

            struct.pack_into("<I", header, 20, compressed_size)
            struct.pack_into("<I", header, 24, uncompressed_size)
            struct.pack_into("<I", header, 42, local_offset)
            stream.seek(header_offset)
            stream.write(header)
            stream.seek(header_offset + 46 + name_length + extra_length + comment_length)
            restored_values += sum(placeholders)
            if placeholders[2]:
                restored_offsets += 1

        if stream.tell() != central_end:
            raise RuntimeError("Central directory size mismatch")

        # The aligned file copied the APK data first. Remove the ZIP64 trailer
        # and write a normal EOCD directly after the ZIP32 central directory.
        stream.seek(central_end)
        stream.truncate()
        normal_eocd = struct.pack(
            "<IHHHHIIH",
            EOCD_SIGNATURE,
            0,
            0,
            entry_count,
            entry_count,
            central_size,
            central_offset,
            0,
        )
        stream.write(normal_eocd)
        final_size = stream.tell()

    return {
        "original_bytes": original_size,
        "final_bytes": final_size,
        "entry_count": entry_count,
        "central_offset": central_offset,
        "central_size": central_size,
        "restored_offsets": restored_offsets,
        "restored_values": restored_values,
        "locator_repaired": locator_repaired,
        "removed_trailer_bytes": original_size - final_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    result = repair(args.apk.resolve())
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
