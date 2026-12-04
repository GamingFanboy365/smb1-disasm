#!/usr/bin/env python3
"""ROM-free self-test for the disassembler.

Builds synthetic NROM images from random bytes (no game data involved), runs
tools/disasm.py on each, reassembles with ca65/ld65 and checks the result is
byte-identical. This exercises operand encoding, overlapping instructions,
label offsets and data emission without needing the real ROM, so it is safe
to run in public CI. It also checks that the annotation files parse.

Usage: python3 tests/selftest.py [count]
"""

import contextlib
import io
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import disasm  # noqa: E402


def synthetic_rom(rng):
    prg = bytearray(rng.randrange(256) for _ in range(0x8000))
    # Seed some plausible code: runs of common opcodes ending in RTS.
    for _ in range(64):
        at = rng.randrange(0x7F00)
        for i in range(rng.randrange(8, 64)):
            prg[at + i] = rng.choice([0xA9, 0x85, 0xA5, 0x8D, 0xAD, 0xE8, 0xC8, 0xD0, 0x20, 0x4C, 0x2C])
        prg[at + 64] = 0x60
    for vec in (0x7FFA, 0x7FFC, 0x7FFE):
        target = 0x8000 + rng.randrange(0x7FF0)
        prg[vec], prg[vec + 1] = target & 0xFF, target >> 8
    chr_ = bytes(rng.randrange(256) for _ in range(0x2000))
    header = b"NES\x1a\x02\x01\x01\x00" + bytes(8)
    return header + bytes(prg) + chr_


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def roundtrip(rom_bytes, ann_dir, work):
    rom = work / "in.nes"
    rom.write_bytes(rom_bytes)
    out = work / "build"
    if out.exists():
        shutil.rmtree(out)
    rc = disasm.main([str(rom), "-o", str(out), "-a", str(ann_dir), "--allow-unknown"])
    if rc:
        return False
    run(["ca65", "-o", str(out / "prg.o"), str(out / "prg.s")])
    run(["ca65", "-I", str(out), "-o", str(out / "header.o"), str(ROOT / "src/header.s")])
    run(["ca65", "--bin-include-dir", str(out), "-o", str(out / "chr.o"), str(ROOT / "src/chr.s")])
    run(["ld65", "-C", str(ROOT / "src/nrom.cfg"), "-o", str(out / "out.nes"),
         str(out / "header.o"), str(out / "prg.o"), str(out / "chr.o")])
    # Same rule as `make verify`: PRG+CHR must match; the header is ours.
    return (out / "out.nes").read_bytes()[16:] == rom_bytes[16:]


def roundtrip_at(rom_bytes, base, work):
    """The disk version's path: a program at another base address."""
    prg = bytearray(rom_bytes[16:16 + 0x8000])
    for vec in (0x7FFA, 0x7FFC, 0x7FFE):
        target = base + (prg[vec] | prg[vec + 1] << 8) - 0x8000
        prg[vec], prg[vec + 1] = target & 0xFF, target >> 8
    dis = disasm.Disassembler(bytes(prg), disasm.Annotations(), base)
    dis.run()
    dis.build_labels()
    (work / "base.s").write_text(dis.emit("selftest"))
    (work / "base.cfg").write_text(
        f"MEMORY {{ PRG: start = ${base:04X}, size = $8000, type = ro, file = %O; }}\n"
        f"SEGMENTS {{ PRG: load = PRG, type = ro, start = ${base:04X}; }}\n")
    run(["ca65", "-o", str(work / "base.o"), str(work / "base.s")])
    run(["ld65", "-C", str(work / "base.cfg"), "-o", str(work / "base.bin"), str(work / "base.o")])
    return (work / "base.bin").read_bytes() == bytes(prg)


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    ann = disasm.Annotations()
    for path in sorted((ROOT / "annotations").glob("*.txt")):
        ann.load(path)
    print(f"annotations: {len(ann.labels)} labels parsed OK")
    for folder in sorted(p for p in (ROOT / "annotations").iterdir() if p.is_dir()):
        release = disasm.Annotations()
        for path in sorted(folder.glob("*.txt")):
            release.load(path)
        release.relocate(0x6000, 0xDFFF, 0x2000)   # must not trip over anything
        print(f"annotations/{folder.name}: {len(release.labels)} labels parsed OK")

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        empty = work / "no-annotations"
        empty.mkdir()
        for seed in range(count):
            rom = synthetic_rom(random.Random(seed))
            for ann_dir in (empty, ROOT / "annotations"):
                with contextlib.redirect_stdout(io.StringIO()):
                    ok = roundtrip(rom, ann_dir, work)
                if not ok:
                    failures += 1
                    print(f"FAIL: seed {seed} with {ann_dir.name}")
        for seed in range(count // 4):
            if not roundtrip_at(synthetic_rom(random.Random(1000 + seed)), 0x6000, work):
                failures += 1
                print(f"FAIL: seed {1000 + seed} at base $6000")
    total = count * 2 + count // 4
    print(f"round-trip: {total - failures}/{total} synthetic images rebuilt byte-identically")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
