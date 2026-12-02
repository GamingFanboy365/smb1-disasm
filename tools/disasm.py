#!/usr/bin/env python3
"""Generate ca65 assembly source for Super Mario Bros. from a ROM you supply.

This repository never contains the game's program code or graphics. Instead it
holds this tool plus hand-written annotations (labels, comments, region hints)
in annotations/. Running the tool against your own legally obtained ROM image
produces, *locally* in build/, assembly source that reassembles to a
byte-identical ROM.

Usage:  python3 tools/disasm.py baserom.nes -o build
"""

import argparse
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from opcodes import BRANCHES, MODE_LEN, OPCODES, TERMINAL  # noqa: E402

PRG_BASE = 0x8000
PRG_SIZE = 0x8000
CHR_SIZE = 0x2000
VECTORS = 0xFFFA

# SHA-1 of PRG+CHR (no iNES header, no trailing bytes) of supported dumps.
# Annotations are keyed to addresses, so they only make sense for these images.
KNOWN_DUMPS = {
    "facee9c577a5262dbe33ac4930bb0b58c8c037f7": "Super Mario Bros. (World), retail (No-Intro CRC32 D445F698)",
    # One byte away from retail: $8E7E is RTS instead of PHA. The annotations
    # apply to both because every address is unchanged.
    "90ab184a2320d10c594d786bf7ce83f040d0fa9b": "Super Mario Bros. (World), patched at $8E7E (not retail)",
}


class RomError(Exception):
    pass


def load_rom(path, allow_unknown=False):
    data = pathlib.Path(path).read_bytes()
    if len(data) < 16 or data[:4] != b"NES\x1a":
        raise RomError(f"{path}: not an iNES image (missing 'NES\\x1a' magic)")
    prg_banks, chr_banks, flags6, flags7 = data[4], data[5], data[6], data[7]
    mapper = (flags6 >> 4) | (flags7 & 0xF0)
    if prg_banks != 2 or chr_banks != 1 or mapper != 0:
        raise RomError(
            f"{path}: expected NROM with 2x16K PRG and 1x8K CHR, got "
            f"mapper {mapper}, {prg_banks} PRG, {chr_banks} CHR banks"
        )
    if flags6 & 0x04:
        raise RomError(f"{path}: images with a 512-byte trainer are not supported")
    body = data[16:16 + PRG_SIZE + CHR_SIZE]
    if len(body) != PRG_SIZE + CHR_SIZE:
        raise RomError(f"{path}: file is truncated")
    digest = hashlib.sha1(body).hexdigest()
    if digest not in KNOWN_DUMPS and not allow_unknown:
        raise RomError(
            f"{path}: PRG+CHR SHA-1 {digest} is not a known dump.\n"
            "The annotations are address-based and would be wrong for a different\n"
            "revision or a hack. Pass --allow-unknown to generate anyway."
        )
    extra = len(data) - 16 - len(body)
    return body[:PRG_SIZE], body[PRG_SIZE:], digest, extra


def parse_addr(tok):
    tok = tok.strip()
    if tok.startswith("$"):
        tok = tok[1:]
    elif tok.lower().startswith("0x"):
        tok = tok[2:]
    return int(tok, 16)


class Annotations:
    """Parses the line-based annotation files in annotations/.

    Directives (one per line, '#' starts a file comment):
        label      <addr> <Name> [; inline comment]
        note       <addr> <text>          block comment above the address
        comment    <addr> <text>          comment at the end of the line
        code       <addr>                 extra trace entry point
        data       <start> <end>          never trace into this inclusive range
        words      <start> <end>          emit inclusive range as .word pointers
        jumpengine <addr>                 JSR to here is followed by a pointer table
        jumptable  <jsr-addr> <count>     fix the entry count of one such table
        splitptr   <lo> <hi> <count>      parallel tables of pointer low / high bytes
        array      <start> <end>          RAM inside is written Name+n from the
                                          nearest label at or below it
    """

    def __init__(self):
        self.labels = {}
        self.notes = {}
        self.comments = {}
        self.code = set()
        self.data = []
        self.words = []
        self.jumpengines = set()
        self.jumptables = {}
        self.splitptrs = []
        self.arrays = []

    def load(self, path):
        for lineno, raw in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            where = f"{path}:{lineno}"
            parts = line.split(None, 2)
            kind = parts[0].lower()
            try:
                if kind == "label":
                    addr = parse_addr(parts[1])
                    rest = parts[2]
                    name, _, cmt = rest.partition(";")
                    name = name.strip()
                    if not name.replace("_", "").isalnum() or name[0].isdigit():
                        raise ValueError(f"bad label name {name!r}")
                    if addr in self.labels and self.labels[addr] != name:
                        raise ValueError(f"${addr:04X} already labeled {self.labels[addr]}")
                    self.labels[addr] = name
                    if cmt.strip():
                        self.comments.setdefault(addr, cmt.strip())
                elif kind == "note":
                    self.notes.setdefault(parse_addr(parts[1]), []).append(
                        parts[2] if len(parts) > 2 else "")
                elif kind == "comment":
                    self.comments[parse_addr(parts[1])] = parts[2]
                elif kind == "code":
                    self.code.add(parse_addr(parts[1]))
                elif kind in ("data", "words"):
                    a, b = parse_addr(parts[1]), parse_addr(parts[2].split()[0])
                    (self.data if kind == "data" else self.words).append((a, b))
                elif kind == "jumpengine":
                    self.jumpengines.add(parse_addr(parts[1]))
                elif kind == "array":
                    self.arrays.append((parse_addr(parts[1]), parse_addr(parts[2].split()[0])))
                elif kind == "splitptr":
                    lo, rest = parts[1], parts[2].split()
                    self.splitptrs.append((parse_addr(lo), parse_addr(rest[0]), int(rest[1], 0)))
                elif kind == "jumptable":
                    self.jumptables[parse_addr(parts[1])] = int(parts[2].split()[0])
                else:
                    raise ValueError(f"unknown directive {kind!r}")
            except (IndexError, ValueError) as exc:
                raise SystemExit(f"{where}: {exc}")
        names = {}
        for addr, name in self.labels.items():
            if name in names:
                raise SystemExit(f"label {name} used for ${names[name]:04X} and ${addr:04X}")
            names[name] = addr


def in_ranges(addr, ranges):
    return any(a <= addr <= b for a, b in ranges)


class Disassembler:
    def __init__(self, prg, ann):
        self.prg = prg
        self.ann = ann
        self.insn = {}          # addr -> (mnemonic, mode, operand, length)
        self.code_bytes = set()
        self.jsr_targets = set()
        self.code_targets = set()
        self.data_refs = set()  # ROM addresses referenced as data by instructions
        self.tables = {}        # jsr addr -> list of target addresses
        self.table_done = set()
        self.word_slots = {}    # addr -> target, for every emitted .word
        self.byte_ptrs = {}     # addr -> ("<" or ">", target) for split pointer tables
        self.warnings = []

    def b(self, addr):
        return self.prg[addr - PRG_BASE]

    def w(self, addr):
        return self.b(addr) | (self.b(addr + 1) << 8)

    @staticmethod
    def in_rom(addr):
        return PRG_BASE <= addr <= 0xFFFF

    def is_data(self, addr):
        return in_ranges(addr, self.ann.data) or in_ranges(addr, self.ann.words) \
            or addr >= VECTORS or addr in self.word_slots or (addr - 1) in self.word_slots \
            or addr in self.byte_ptrs

    # ---- tracing -------------------------------------------------------
    def trace(self, entries):
        work = list(entries)
        while work:
            addr, origin = work.pop()
            while True:
                if addr in self.insn:
                    break
                if not self.in_rom(addr) or self.is_data(addr):
                    self.warnings.append(f"${origin:04X}: flow into data/non-ROM ${addr:04X}")
                    break
                op = self.b(addr)
                if op not in OPCODES:
                    self.warnings.append(
                        f"${origin:04X}: invalid opcode ${op:02X} at ${addr:04X}; stopped")
                    break
                mnem, mode = OPCODES[op]
                length = MODE_LEN[mode]
                if addr + length - 1 > 0xFFFF:
                    break
                operand = None
                if length == 2:
                    operand = self.b(addr + 1)
                elif length == 3:
                    operand = self.w(addr + 1)
                self.insn[addr] = (mnem, mode, operand, length)
                self.code_bytes.update(range(addr, addr + length))
                nxt = addr + length
                if mode == "rel":
                    target = (nxt + (operand - 256 if operand & 0x80 else operand)) & 0xFFFF
                    self.code_targets.add(target)
                    work.append((target, addr))
                elif mnem == "jsr":
                    self.jsr_targets.add(operand)
                    work.append((operand, addr))
                    if operand in self.ann.jumpengines:
                        self.tables.setdefault(addr, [])
                        break
                elif mnem == "jmp" and mode == "abs":
                    self.code_targets.add(operand)
                    work.append((operand, addr))
                    break
                elif mnem == "jmp":
                    break  # indirect; targets must come from annotations
                elif mode in ("abs", "absx", "absy") and self.in_rom(operand):
                    self.data_refs.add(operand)
                if mnem in TERMINAL:
                    break
                addr = nxt

    def run(self):
        nmi, reset = self.w(0xFFFA), self.w(0xFFFC)
        entries = [(nmi, 0xFFFA), (reset, 0xFFFC)] + [(a, a) for a in sorted(self.ann.code)]
        self.code_targets.update(a for a, _ in entries)
        for a, b in self.ann.words:
            for slot in range(a, b + 1, 2):
                self.word_slots[slot] = self.w(slot)
        for slot in range(VECTORS, 0x10000, 2):
            self.word_slots[slot] = self.w(slot)
        for lo, hi, count in self.ann.splitptrs:
            for i in range(count):
                target = self.b(lo + i) | (self.b(hi + i) << 8)
                self.byte_ptrs[lo + i] = ("<", target)
                self.byte_ptrs[hi + i] = (">", target)
        self.trace(entries)
        # Grow inline jump tables one entry at a time, re-tracing in between so
        # that newly found code can terminate other tables.
        changed = True
        while changed:
            changed = False
            for site in sorted(self.tables):
                if site in self.table_done:
                    continue
                entries = self.tables[site]
                slot = site + 3 + 2 * len(entries)
                fixed = self.ann.jumptables.get(site)
                if fixed is not None:
                    stop = len(entries) >= fixed
                else:
                    all_targets = {t for v in self.tables.values() for t in v}
                    target = self.w(slot) if slot + 1 <= 0xFFFF else 0
                    stop = (slot in self.code_bytes or slot + 1 in self.code_bytes
                            or slot in all_targets or slot in self.ann.labels
                            or not (PRG_BASE <= target < VECTORS)
                            or self.is_data(slot) or self.is_data(slot + 1))
                if stop:
                    self.table_done.add(site)
                    continue
                target = self.w(slot)
                entries.append(target)
                self.word_slots[slot] = target
                self.code_targets.add(target)
                self.trace([(target, slot)])
                changed = True
        for slot, target in self.word_slots.items():
            if slot < VECTORS and self.in_rom(target) and target not in self.insn:
                self.data_refs.add(target)

    # ---- emission ------------------------------------------------------
    def emittable(self, addr):
        """An instruction can be emitted as such unless something starts inside it."""
        mnem, mode, operand, length = self.insn[addr]
        if mode == "rel":
            target = addr + length + (operand - 256 if operand & 0x80 else operand)
            if not self.in_rom(target):
                return False  # can't be expressed; only happens when decoding garbage
        for inner in range(addr + 1, addr + length):
            if inner in self.insn or inner in self.word_slots:
                return False
        return True

    def build_labels(self):
        wanted = set(self.code_targets) | self.jsr_targets | self.data_refs
        wanted |= {a for a in self.ann.labels if self.in_rom(a)}
        wanted |= {t for t in self.word_slots.values() if self.in_rom(t)}
        wanted |= {t for _, t in self.byte_ptrs.values() if self.in_rom(t)}
        wanted |= {a for a in self.ann.notes if self.in_rom(a)}
        irq = self.w(0xFFFE)
        if self.in_rom(irq):
            wanted.add(irq)
        self.labels = {}
        self.label_expr = {}
        # Addresses that sit inside an emitted instruction or .word can't carry
        # a label; refer to them as an offset from the containing item.
        container = {}
        for a in self.insn:
            if self.emittable(a):
                for k in range(1, self.insn[a][3]):
                    container[a + k] = a
        for slot in self.word_slots:
            container[slot + 1] = slot
        for a in sorted(wanted):
            if not self.in_rom(a):
                continue
            if a in container:
                base = container[a]
                self.label_expr[a] = (base, a - base)
                wanted_base = base
            else:
                wanted_base = a
            self.labels[wanted_base] = self.name_for(wanted_base)
        for a, (base, off) in self.label_expr.items():
            self.label_expr[a] = f"{self.labels[base]}+{off}"
        # A data reference inside a declared `array` range, or one byte either
        # side of a named table (e.g. Table-1,x when the index starts at 1, or
        # Table+1 for the second byte of pairs), is written relative to that
        # table rather than splitting it with a label of its own.
        for a in sorted(self.data_refs):
            if a in self.ann.labels or a in self.insn or a in self.label_expr:
                continue
            if a in self.code_targets or a in self.jsr_targets:
                continue
            ref = self.array_ref(a)
            if ref:
                self.labels.pop(a, None)
                self.label_expr[a] = ref
                continue
            for delta in (1, -1):
                near = a + delta
                if near in self.ann.labels and near not in self.insn and near in self.labels:
                    self.labels.pop(a, None)
                    sign = "-" if delta > 0 else "+"
                    self.label_expr[a] = f"{self.ann.labels[near]}{sign}{abs(delta)}"
                    break

    def name_for(self, addr):
        if addr in self.ann.labels:
            return self.ann.labels[addr]
        if addr in self.jsr_targets:
            return f"sub_{addr:04X}"
        if addr in self.insn:
            return f"loc_{addr:04X}"
        return f"dat_{addr:04X}"

    def rom_ref(self, addr):
        if addr in self.labels:
            return self.labels[addr]
        if addr in self.label_expr:
            return self.label_expr[addr]
        return f"${addr:04X}"

    def array_ref(self, addr):
        """Name+n for an unlabeled address inside an `array` range, else None."""
        for start, end in self.ann.arrays:
            if start <= addr <= end:
                for base in range(addr, start - 1, -1):
                    if base in self.ann.labels:
                        off = addr - base
                        return self.ann.labels[base] + (f"+{off}" if off else "")
        return None

    def ram_ref(self, addr, width):
        name = self.ann.labels.get(addr) or self.array_ref(addr)
        if name:
            return name
        return f"${addr:02X}" if width == 1 else f"${addr:04X}"

    def fmt_operand(self, mnem, mode, operand, addr, length):
        if mode in ("imp",):
            return ""
        if mode == "acc":
            return "a"
        if mode == "imm":
            return f"#${operand:02X}"
        if mode == "rel":
            target = (addr + length + (operand - 256 if operand & 0x80 else operand)) & 0xFFFF
            return self.rom_ref(target)
        if mode in ("zp", "zpx", "zpy", "indx", "indy"):
            ref = self.ram_ref(operand, 1)
            return {"zp": ref, "zpx": f"{ref},x", "zpy": f"{ref},y",
                    "indx": f"({ref},x)", "indy": f"({ref}),y"}[mode]
        ref = self.rom_ref(operand) if self.in_rom(operand) else self.ram_ref(operand, 2)
        if mode == "ind":
            return f"({ref})"
        if operand < 0x100:
            ref = "a:" + ref  # keep the 3-byte absolute encoding
        return {"abs": ref, "absx": f"{ref},x", "absy": f"{ref},y"}[mode]

    def emit(self, digest):
        out = []
        p = out.append
        p("; Super Mario Bros. -- GENERATED by tools/disasm.py. Do not edit or commit.")
        p(f"; Source dump PRG+CHR SHA-1: {digest}")
        p("; This file contains the game's program, which is not covered by this")
        p("; repository's license. Keep it local; edit annotations/ instead.")
        p("")
        p(".setcpu \"6502\"")
        p("")
        ram = sorted((a, n) for a, n in self.ann.labels.items() if not self.in_rom(a))
        if ram:
            p("; ---- RAM, hardware registers and other non-ROM symbols ----")
            for a, n in ram:
                cmt = self.ann.comments.get(a)
                val = f"${a:02X}" if a < 0x100 else f"${a:04X}"
                p(f"{n:<24} = {val}" + (f"  ; {cmt}" if cmt else ""))
            p("")
        p(".segment \"PRG\"")
        p("")

        addr = PRG_BASE
        pending = []  # data bytes waiting to be flushed

        def flush():
            if not pending:
                return
            start = pending[0]
            hexes = ",".join(f"${self.b(x):02X}" for x in pending)
            p(f"    .byte {hexes:<64} ; {start:04X}")
            pending.clear()

        while addr <= 0xFFFF:
            if addr in self.labels or addr in self.ann.notes:
                flush()
                if addr in self.ann.notes:
                    p("")
                    for line in self.ann.notes[addr]:
                        p(f"; {line}".rstrip())
                if addr in self.labels:
                    if addr in self.jsr_targets or addr in self.ann.notes:
                        if addr not in self.ann.notes:
                            p("")
                    p(f"{self.labels[addr]}:")
            cmt = self.ann.comments.get(addr)
            if addr in self.insn and self.emittable(addr) and not self.is_data(addr):
                flush()
                mnem, mode, operand, length = self.insn[addr]
                text = f"    {mnem} {self.fmt_operand(mnem, mode, operand, addr, length)}".rstrip()
                p(f"{text:<40} ; {addr:04X}" + (f"  {cmt}" if cmt else ""))
                addr += length
                continue
            if addr in self.word_slots:
                flush()
                target = self.word_slots[addr]
                ref = self.rom_ref(target) if self.in_rom(target) else f"${target:04X}"
                p(f"    {'.word ' + ref:<36} ; {addr:04X}" + (f"  {cmt}" if cmt else ""))
                addr += 2
                continue
            if addr in self.byte_ptrs:
                flush()
                op, target = self.byte_ptrs[addr]
                ref = self.rom_ref(target) if self.in_rom(target) else f"${target:04X}"
                p(f"    {f'.byte {op}({ref})':<36} ; {addr:04X}" + (f"  {cmt}" if cmt else ""))
                addr += 1
                continue
            if addr in self.insn:
                # Overlapping code, e.g. a BIT abs opcode used to skip 2 bytes.
                flush()
                mnem, _, _, length = self.insn[addr]
                hidden = any(i in self.insn for i in range(addr + 1, addr + length))
                why = (f"{mnem} opcode; its operand bytes are the code below" if hidden
                       else f"{mnem} with a target outside ROM")
                p(f"    {f'.byte ${self.b(addr):02X}':<36} ; {addr:04X}  {cmt or why}")
                addr += 1
                continue
            if cmt:
                flush()
                p(f"    {f'.byte ${self.b(addr):02X}':<36} ; {addr:04X}  {cmt}")
                addr += 1
                continue
            pending.append(addr)
            addr += 1
            if len(pending) == 16 or addr in self.insn or addr in self.word_slots \
                    or addr in self.byte_ptrs:
                flush()
        flush()
        return "\n".join(out) + "\n"

    def report(self):
        code = len(self.code_bytes)
        tables = sum(len(v) for v in self.tables.values())
        return (f"{len(self.insn)} instructions ({code} bytes, {100 * code / PRG_SIZE:.1f}% of PRG), "
                f"{len(self.tables)} inline jump tables / {tables} entries, "
                f"{len(self.labels)} labels")


def main(argv=None):
    root = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom", help="your Super Mario Bros. iNES image")
    ap.add_argument("-o", "--out", default=str(root / "build"), help="output directory")
    ap.add_argument("-a", "--annotations", default=str(root / "annotations"),
                    help="directory of *.txt annotation files")
    ap.add_argument("--allow-unknown", action="store_true",
                    help="proceed even if the ROM hash is not recognised")
    ap.add_argument("-v", "--verbose", action="store_true", help="print tracing warnings")
    args = ap.parse_args(argv)

    try:
        prg, chr_, digest, extra = load_rom(args.rom, args.allow_unknown)
    except (RomError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    ann = Annotations()
    for path in sorted(pathlib.Path(args.annotations).glob("*.txt")):
        ann.load(path)

    dis = Disassembler(prg, ann)
    dis.run()
    dis.build_labels()
    source = dis.emit(digest)

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "prg.s").write_text(source)
    (out / "chr.bin").write_bytes(chr_)
    # Reference image for the round-trip check: original header + PRG + CHR,
    # minus any trailing bytes some dumps carry.
    header = pathlib.Path(args.rom).read_bytes()[:16]
    (out / "baserom.nes").write_bytes(header + prg + chr_)

    print(f"{args.rom}: {KNOWN_DUMPS.get(digest, 'unknown dump')}")
    if extra:
        print(f"  note: ignored {extra} trailing byte(s) after CHR")
    print("  " + dis.report())
    if dis.warnings:
        print(f"  {len(dis.warnings)} tracing warning(s)" + ("" if args.verbose else " (-v to list)"))
        if args.verbose:
            for w in dis.warnings:
                print("    " + w)
    print(f"  wrote {out / 'prg.s'}, {out / 'chr.bin'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
