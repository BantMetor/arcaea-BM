"""Offline ARM64 regression checks for v4. Requires Unicorn 2."""
import json
import struct
import sys
import zipfile
from urllib.parse import quote

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import (
    UC_ARM64_REG_PC, UC_ARM64_REG_SP as SP, UC_ARM64_REG_X0 as X0, UC_ARM64_REG_X1 as X1,
    UC_ARM64_REG_X2 as X2, UC_ARM64_REG_X4 as X4, UC_ARM64_REG_X8 as X8,
    UC_ARM64_REG_X22 as X22, UC_ARM64_REG_X27 as X27, UC_ARM64_REG_LR as LR,
)

with zipfile.ZipFile(sys.argv[1]) as archive:
    raw = archive.read("lib/arm64-v8a/libcocos2dcpp.so")
    songs = json.loads(archive.read("assets/songs/songlist"))["songs"]
ids = [s["id"] for s in songs if s.get("remote_dl")]
assert len(ids) == 127 and len(set(ids)) == 127
assert raw[0x558b21:0x558b28] == b"%%%02X\0"
cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
cpu.mem_map(0, 0x2000000)
cpu.mem_write(0, raw)
sp, song, vec = 0x1f00000, 0x1f10000, 0x1f20000
read, write = cpu.reg_read, cpu.reg_write
cpu.reg_write(SP, sp)


def run(start, stop):
    cpu.emu_start(start, stop, count=100)
    assert cpu.reg_read(UC_ARM64_REG_PC) == stop



# Run the card branch with both original values of the grouping decision.
for mode in [0, 1]:
    write(X0, mode)
    write(X22, song)
    run(0x145e79c, 0x1a68c60)
    assert read(X0) == 8
    write(X0, vec)  # stand in for operator new
    run(read(LR), 0x145e7b8)
    assert struct.unpack("<QQQ", cpu.mem_read(sp+0x118, 24)) == (vec, vec+8, vec+8)
    assert struct.unpack("<Q", cpu.mem_read(vec, 8)) == (song,)

# Exercise the game's encoding loop. Model only external formatting and stream I/O.
def encode(name):
    data = name.encode()
    if len(data) < 23:
        cpu.mem_write(song, bytes([len(data)*2]) + data + b"\0")
    else:
        cpu.mem_write(song, struct.pack("<QQQ", 257, len(data), song+256))
        cpu.mem_write(song+256, data+b"\0")
    write(X27, song)
    run(0x1275c30, 0x14684e8)
    assert read(X8) == sp+0x430 and read(X0) == song and read(LR) == 0x1275c3c
    write(X22, song)
    pc = 0x1468580
    buf = bytearray()
    for _ in range(len(data)):
        run(pc, 0x14685d0)
        if read(X4) in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~":
            run(0x14685d0, 0xbc4cc4)
        else:
            run(0x14685d0, 0x1a3819c)
            cpu.mem_write(read(X0), ("%%%02X" % read(X4)).encode()+b"\0")
            run(read(LR), 0x1a68d70)
            write(X0, 3)
            run(read(LR), 0xbc4cc4)
        buf.extend(cpu.mem_read(read(X1), read(X2)))
        pc = read(LR)
    run(pc, 0x1468674)
    return buf.decode("ascii")


for name in ids + ["a b&c+%?#/=~", "测试", ""]:
    assert encode(name) == quote(name, safe="")
print("PASS: one selected song in both modes, 127 IDs plus 3 boundary cases")
