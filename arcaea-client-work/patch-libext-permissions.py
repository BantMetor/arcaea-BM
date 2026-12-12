#!/usr/bin/env python3
"""Repair the Android 16 executable-page bug in the arm64 libext template."""

from pathlib import Path
import struct
import sys


OFFSET = 0x3628
OLD_MOV_W2_3 = 0x52800062
NEW_MOV_W2_7 = 0x528000E2


def main() -> int:
    default = (
        Path(__file__).parent
        / "patcher"
        / "arcaea-private-server-patcher-inspect"
        / "arcaea_patcher"
        / "templates"
        / "lib"
        / "arm64-v8a"
        / "libext.so"
    )
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    data = bytearray(path.read_bytes())
    current = struct.unpack_from("<I", data, OFFSET)[0]

    if current == NEW_MOV_W2_7:
        print(f"already patched: {path}")
        return 0
    if current != OLD_MOV_W2_3:
        print(
            f"unexpected instruction at 0x{OFFSET:x}: 0x{current:08x}",
            file=sys.stderr,
        )
        return 1

    struct.pack_into("<I", data, OFFSET, NEW_MOV_W2_7)
    path.write_bytes(data)
    print(f"patched executable page mode: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
