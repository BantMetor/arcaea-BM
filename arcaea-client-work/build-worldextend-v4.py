"""Build an unsigned, ZIP32-aligned World Extend v4 from the exact v3 release."""
import argparse
import copy
import hashlib
import struct
import zipfile
from pathlib import Path

SOURCE = "4c68bdefe0c454b1f5e3a98277aea28d068049ed2202c6b6a7ce590996c88c7d"
LIB = "lib/arm64-v8a/libcocos2dcpp.so"
LIB_HASH = "6a474fa4125765157408f93cdad17fda533060c51c652b8a627322af98c72bc1"


def update_client(lib):
    if hashlib.sha256(lib).hexdigest() != LIB_HASH:
        raise ValueError("Unexpected v3 arm64 library")
    result = bytearray(lib)
    edits = [
        # The song-card handler has a dedicated single-song path at 0x145e7a0.
        # Keep the selected Song* as the sole item. The pack button uses a
        # separate handler at 0x15db9dc. This build has no other remote packs.
        (0x145E79C, "a0030036", "1f2003d5"),
        # Build the temporary sid using the game's UTF-8 percent encoder.
        # x8 = string result at sp+0x430, x0 = current ID, same lifetime as v3.
        (0x1275C30, "e0c31091e1031baa2ecc1f94", "e8c31091e0031baa2cca0794"),
    ]
    for pos, before, after in edits:
        old, new = bytes.fromhex(before), bytes.fromhex(after)
        if result[pos:pos + len(old)] != old or len(old) != len(new):
            raise ValueError(f"Unexpected instructions at {pos:#x}")
        result[pos:pos + len(old)] = new
    return bytes(result)


def build(source, output):
    with source.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SOURCE:
            raise ValueError("Input must be the signed World Extend v3 APK")
    # APK signing requires ZIP32. This v3 archive fits unsigned 32-bit offsets.
    zipfile.ZIP64_LIMIT = 0xfffffffe
    with zipfile.ZipFile(source) as z, source.open("rb") as f:
        changed = update_client(z.read(LIB))
        with zipfile.ZipFile(output, "x", allowZip64=False) as dst:
            for entry in sorted(z.infolist(), key=lambda item: item.header_offset):
                i = copy.copy(entry)
                if i.filename == LIB:
                    dst.writestr(i, changed)
                    continue
                f.seek(i.header_offset)
                hdr = f.read(30)
                fn, extra = struct.unpack_from("<HH", hdr, 26)
                f.seek(fn + extra, 1)
                i.header_offset = dst.fp.tell()
                i.extra = b""
                i.flag_bits &= ~8
                if i.compress_type == zipfile.ZIP_STORED:
                    pad = (-i.header_offset - 30 - fn) % 4
                    if pad:
                        padding = bytes((pad - 2) % 4)
                        i.extra = struct.pack("<HHH", 0xd935, 2 + len(padding), 4) + padding
                dst.fp.write(i.FileHeader(False))
                left = i.compress_size
                while left:
                    block = f.read(min(left, 2**20))
                    if not block:
                        raise EOFError(i.filename)
                    dst.fp.write(block)
                    left -= len(block)
                dst.filelist.append(i)
                dst.NameToInfo[i.filename] = i
                dst.start_dir = dst.fp.tell()
        with zipfile.ZipFile(output) as check, output.open("rb") as raw:
            if sorted(check.namelist()) != sorted(z.namelist()) or check.testzip() is not None:
                raise ValueError("ZIP integrity failure")
            if {i.filename for i in check.infolist() if i.CRC != z.getinfo(i.filename).CRC} != {LIB}:
                raise ValueError("Unexpected entry changes")
            for i in check.infolist():
                if i.compress_type == zipfile.ZIP_STORED:
                    raw.seek(i.header_offset + 26)
                    if (i.header_offset + 30 + sum(struct.unpack("<HH", raw.read(4)))) % 4:
                        raise ValueError("Unaligned entry " + i.filename)
        print("Verified arm64 SHA256", hashlib.sha256(changed).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
