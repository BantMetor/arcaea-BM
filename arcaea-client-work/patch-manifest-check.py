#!/usr/bin/env python3
"""Bypass Arcaea 7.1.0c's static songlist digest checks."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from keystone import KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN, Ks


GUARDS = {
    0xA40B18: (0x540013A1, "songlist size failure branch"),
    0xA40B34: (0x350012C0, "songlist digest failure branch"),
    0xA40B60: (0x54001161, "packlist size failure branch"),
    0xA40B7C: (0x35001080, "packlist digest failure branch"),
    0xA40BA8: (0x54000F21, "unlocks size failure branch"),
    0xA40BC4: (0x35000E40, "unlocks digest failure branch"),
}
NOP = 0xD503201F
SONG_AVAILABILITY_FUNCTION = 0x17C670C
SONG_AVAILABILITY_CONTINUE = 0x17C6718
SONG_AVAILABILITY_ORIGINAL = 0xA9BE7BFD
NULL_SONG_CAVE = 0x14EF128
UNLOCK_COPY_SITE = 0xB11778
UNLOCK_COPY_CONTINUE = 0xB11784
UNLOCK_COPY_ORIGINAL = 0x9100A261
UNLOCK_COPY_CAVE = 0xDE8C34


def main() -> int:
    input_path = Path(sys.argv[1]).resolve()
    output_path = Path(sys.argv[2]).resolve()
    if input_path == output_path:
        raise RuntimeError("Input and output must be different")

    data = bytearray(input_path.read_bytes())
    for offset, (expected, description) in GUARDS.items():
        current = struct.unpack_from("<I", data, offset)[0]
        if current != expected:
            raise RuntimeError(
                f"Unexpected instruction at 0x{offset:x}: "
                f"0x{current:08x}, expected 0x{expected:08x}"
            )
        struct.pack_into("<I", data, offset, NOP)
        print(f"Patched 0x{offset:x}: {description} -> NOP")

    original_availability = struct.unpack_from(
        "<I", data, SONG_AVAILABILITY_FUNCTION
    )[0]
    if original_availability != SONG_AVAILABILITY_ORIGINAL:
        raise RuntimeError(
            f"Unexpected song-availability prologue at "
            f"0x{SONG_AVAILABILITY_FUNCTION:x}: "
            f"0x{original_availability:08x}"
        )
    if any(data[NULL_SONG_CAVE : NULL_SONG_CAVE + 64]):
        raise RuntimeError("NULL-song code cave is not empty")

    assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
    null_song_asm = f"""
        cbz x0, null_song
        stp x29, x30, [sp, #-0x20]!
        str x19, [sp, #0x10]
        mov x29, sp
        b {SONG_AVAILABILITY_CONTINUE:#x}
    null_song:
        mov w0, wzr
        ret
    """
    cave_code, _ = assembler.asm(null_song_asm, addr=NULL_SONG_CAVE)
    data[NULL_SONG_CAVE : NULL_SONG_CAVE + len(cave_code)] = bytes(cave_code)
    entry_branch, _ = assembler.asm(
        f"b {NULL_SONG_CAVE:#x}", addr=SONG_AVAILABILITY_FUNCTION
    )
    data[
        SONG_AVAILABILITY_FUNCTION : SONG_AVAILABILITY_FUNCTION + 4
    ] = bytes(entry_branch)
    print(
        "Added NULL-song guard at "
        f"0x{SONG_AVAILABILITY_FUNCTION:x} -> 0x{NULL_SONG_CAVE:x}"
    )

    original_unlock_copy = struct.unpack_from("<I", data, UNLOCK_COPY_SITE)[0]
    if original_unlock_copy != UNLOCK_COPY_ORIGINAL:
        raise RuntimeError(
            f"Unexpected unlock-copy instruction at 0x{UNLOCK_COPY_SITE:x}: "
            f"0x{original_unlock_copy:08x}"
        )
    if any(data[UNLOCK_COPY_CAVE : UNLOCK_COPY_CAVE + 64]):
        raise RuntimeError("NULL-unlock code cave is not empty")

    unlock_guard_asm = f"""
        cbz x19, null_unlock
        add x1, x19, #0x28
        add x0, sp, #0x38
        bl 0x1574800
        b {UNLOCK_COPY_CONTINUE:#x}
    null_unlock:
        stp xzr, xzr, [sp, #0x38]
        str xzr, [sp, #0x48]
        b {UNLOCK_COPY_CONTINUE:#x}
    """
    unlock_cave_code, _ = assembler.asm(
        unlock_guard_asm, addr=UNLOCK_COPY_CAVE
    )
    data[
        UNLOCK_COPY_CAVE : UNLOCK_COPY_CAVE + len(unlock_cave_code)
    ] = bytes(unlock_cave_code)
    unlock_branch, _ = assembler.asm(
        f"b {UNLOCK_COPY_CAVE:#x}", addr=UNLOCK_COPY_SITE
    )
    data[UNLOCK_COPY_SITE : UNLOCK_COPY_SITE + 4] = bytes(unlock_branch)
    print(
        "Added NULL-unlock guard at "
        f"0x{UNLOCK_COPY_SITE:x} -> 0x{UNLOCK_COPY_CAVE:x}"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(data)
    print(f"Written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
