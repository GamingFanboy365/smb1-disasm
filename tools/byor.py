#!/usr/bin/env python3
"""Bring Your Own ROM: pull Super Mario Bros. out of other official releases
and write it as a standard NROM-256 image, the board the retail cartridge uses.

    python3 tools/byor.py "Super Mario Bros. + Duck Hunt (USA).nes" -o smb1.nes
    python3 tools/byor.py --list

Nothing from any game is stored in this script. It only knows where SMB1 sits
inside each supported release and which few bytes those releases changed to
fit SMB1 onto their boards; every byte it writes comes from your file. See
docs/mappers.md for the boards involved and why NROM is the target.
"""

import argparse
import hashlib
import os
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import disasm  # noqa: E402

PRG_SIZE = 0x8000
CHR_SIZE = 0x2000
TILE = 16  # bytes per 8x8 tile

# Same header as src/header.s: NES 2.0, NROM, vertical mirroring.
NROM_HEADER = bytes([0x4E, 0x45, 0x53, 0x1A, 2, 1, 0x01, 0x08,
                     0, 0, 0, 0, 0x02, 0, 0, 0x01])

RETAIL_SHA1 = "facee9c577a5262dbe33ac4930bb0b58c8c037f7"  # Super Mario Bros. (World)
FDS_SHA1 = "383ad8e3890a95de9595f0a6087648f51177da13"     # the disk side
ROOT = pathlib.Path(__file__).resolve().parent.parent


class Image:
    """SMB1's 32K program and 8K graphics, addressed the way the CPU/PPU see them."""

    def __init__(self, prg, chr_, header=NROM_HEADER):
        self.prg = bytearray(prg)
        self.chr = bytearray(chr_)
        self.header = bytes(header)

    def prg_set(self, addr, data):
        self.prg[addr - 0x8000:addr - 0x8000 + len(data)] = bytes(data)

    def chr_copy_tile(self, src, dst):
        self.chr[dst * TILE:(dst + 1) * TILE] = self.chr[src * TILE:(src + 1) * TILE]


def ines_body(data):
    if data[:4] != b"NES\x1a":
        raise SystemExit("not an iNES image")
    prg = data[4] * 0x4000
    chr_ = data[5] * 0x2000
    trainer = 512 if data[6] & 4 else 0
    start = 16 + trainer
    return data[start:start + prg], data[start + prg:start + prg + chr_]


def from_2in1(data):
    """Super Mario Bros. + Duck Hunt, GxROM (mapper 66).

    SMB1 is PRG bank 0 and CHR bank 0. Changes made for the multicart:
    - Reset: after SEI, `LDA #$11 / STA $8002 / JMP $8000` selects the menu's
      banks. Replaced with the usual start-up instructions.
    - Background tile $43 was redrawn as a (R) for the menu, and the title
      screen data switched from tile $43 to tile $BB, which is identical to
      the original $43. Copying $BB back over $43 and restoring the byte
      undoes both.
    """
    prg, chr_ = ines_body(data)
    img = Image(prg[:PRG_SIZE], chr_[:CHR_SIZE])
    # $8001: cld / lda #$10 / sta $2000 / ldx #$ff
    img.prg_set(0x8001, [0xD8, 0xA9, 0x10, 0x8D, 0x00, 0x20, 0xA2, 0xFF])
    img.chr_copy_tile(0x1BB, 0x143)   # pattern table 1 ($1000) tiles $BB -> $43
    img.chr[0x1F62] = 0x43            # title screen write list (stored in CHR)
    return img


def from_3in1(data):
    """Super Mario Bros. + Duck Hunt + World Class Track Meet, MMC1 (mapper 1).

    SMB1 is the 32K at PRG offset $8000 and the 8K at CHR offset $8000. The
    reset vector was pointed at `SEI / INC $F2CB` placed in the six unused
    $FF bytes at $F2CA; the increment resets the MMC1, which maps the menu.
    Both revisions of the cart are identical here.
    """
    prg, chr_ = ines_body(data)
    img = Image(prg[0x8000:0x8000 + PRG_SIZE], chr_[0x8000:0x8000 + CHR_SIZE])
    img.prg_set(0xF2CA, [0xFF] * 6)   # padding back to unused
    img.prg_set(0xFFFC, [0x00, 0x80])  # reset vector -> $8000
    return img


def from_nwc(data):
    """Nintendo World Championships 1990, NES-EVENT board (mapper 105).

    Only SMB1 is taken: its 32K program is PRG offset $8000 of the cart, and
    since the board has CHR RAM, its graphics are stored as 8K of PRG data at
    offset $1A000 (copied to CHR RAM by the cart's menu at run time).

    This is the competition version of the game (99 lives, ends at 50 coins,
    no pause, auto-starting title) and stays that way. Only the hand-offs to
    the competition controller, which lives in the cart's RAM at $6000, are
    rerouted so it runs on its own:
    - Reset starts with CLI so the board's timer IRQ can run; set back to SEI.
    - The two `JMP $6000` exits (after the 50-coin freeze, and at game over)
      go to the game's own reset instead, returning to its title screen.
    - The IRQ vector ($6010, in cart RAM) points at the RTI that ends NMI.
    The `STA $6004` beside each exit selects the next event on the real cart
    and does nothing on NROM, so it is left alone.
    """
    prg, _ = ines_body(data)
    img = Image(prg[0x8000:0x8000 + PRG_SIZE], prg[0x1A000:0x1A000 + CHR_SIZE])
    img.prg_set(0x8000, [0x78])               # sei
    img.prg_set(0x81A2, [0x4C, 0x00, 0x80])   # jmp $8000
    img.prg_set(0x9241, [0x4C, 0x00, 0x80])   # jmp $8000
    img.prg_set(0xFFFE, [0x81, 0x81])         # IRQ -> RTI at $8181
    return img


def assemble(source, base):
    """Assemble a generated source with ca65/ld65 into a 32K program at base."""
    cfg = ("MEMORY { PRG: start = $%04X, size = $8000, type = ro, file = %%O, "
           "fill = yes, fillval = $FF; }\n"
           "SEGMENTS { PRG: load = PRG, type = ro, start = $%04X; }\n") % (base, base)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "prg.s").write_text(source)
        (tmp / "prg.cfg").write_text(cfg)
        try:
            subprocess.run([os.environ.get("CA65", "ca65"), "-o", str(tmp / "prg.o"),
                            str(tmp / "prg.s")], check=True)
            subprocess.run([os.environ.get("LD65", "ld65"), "-C", str(tmp / "prg.cfg"),
                            "-o", str(tmp / "prg.bin"), str(tmp / "prg.o")], check=True)
        except FileNotFoundError as exc:
            raise SystemExit(f"error: {exc.filename} not found; the disk version needs "
                             "cc65's ca65 and ld65 (set CA65/LD65 to use other paths)")
        except subprocess.CalledProcessError:
            raise SystemExit("error: assembling the disk program failed")
        return (tmp / "prg.bin").read_bytes()


def from_fds(data):
    """Super Mario Bros. for the Famicom Disk System (Japan), one disk side.

    The disk program loads at $6000-$DFFF, $2000 below a cartridge, so it
    can't be copied byte for byte. It is disassembled with annotations/fds,
    which declares every pointer in it, and reassembled at $8000 with ca65
    and ld65; as a check, the same source must also give back the disk
    program at $6000. The graphics file is used as the CHR ROM.

    The disk program enables IRQs (CLI at the end of start-up and at the
    start of NMI); a cartridge has no IRQ handler, so both become SEI. The
    `STA $4025` to the RAM adapter is left in; nothing is there on NROM.
    The result is the disk version of the game, laid out as on the disk,
    not the cartridge program.
    """
    prg, chr_, digest = disasm.load_fds(data)
    ann = disasm.load_annotations(ROOT, digest)
    dis = disasm.Disassembler(prg, ann, 0x6000)
    dis.run()
    dis.build_labels()
    source = dis.emit(digest)
    if assemble(source, 0x6000) != prg:
        raise SystemExit("error: the annotations no longer reproduce the disk program")
    img = Image(assemble(source, 0x8000), chr_)
    for addr in (0x8053, 0x8087):     # cli -> sei
        if img.prg[addr - 0x8000] != 0x58:
            raise SystemExit(f"error: expected CLI at ${addr:04X}")
        img.prg_set(addr, [0x78])
    return img


def already_nrom(data):
    """Already NROM: kept as is, including its header (PAL releases mark their
    timing there)."""
    prg, chr_ = ines_body(data)
    return Image(prg, chr_, data[:16])


SOURCES = {
    "facee9c577a5262dbe33ac4930bb0b58c8c037f7": (
        "Super Mario Bros. (World), retail", already_nrom, True),
    "36e695ba6cacc8a5098fb67d9c1f8e6828d6c2c6": (
        "Super Mario Bros. + Duck Hunt (USA)", from_2in1, True),
    "0bdf3689d35efd001ff65229ec871f15da80b20b": (
        "Super Mario Bros. + Duck Hunt + World Class Track Meet (USA)", from_3in1, True),
    "63cee1a049bf11967202fb6f903884a561b01d3c": (
        "Super Mario Bros. + Duck Hunt + World Class Track Meet (USA) (Rev 1)", from_3in1, True),
    "977286fdc76c34a618e2a2d0270641bc36cfe89c": (
        "Nintendo World Championships 1990 (USA)", from_nwc, False),
    "0c4992fc08d2278697339d3b48066e7b5f943598": (
        "Super Mario Bros. (Europe)", already_nrom, False),
    "25b322a4be1c982f3b433857fef495f28e46927b": (
        "Super Mario Bros. 25th Anniversary (Australia, Virtual Console)", already_nrom, False),
    FDS_SHA1: ("Super Mario Bros. (Famicom Disk System, Japan)", from_fds, False),
}


def identify(data):
    if data[:4] == b"FDS\x1a" or data[:15] == b"\x01*NINTENDO-HVC*":
        return disasm.load_fds(data)[2]   # the disk side, with or without a header
    body = data[16:] if data[:4] == b"NES\x1a" else data
    return hashlib.sha1(body).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rom", nargs="?", help="a supported release")
    ap.add_argument("-o", "--out", help="output .nes (default: <input>.smb1.nes)")
    ap.add_argument("--list", action="store_true", help="list supported releases")
    args = ap.parse_args(argv)

    if args.list or not args.rom:
        for sha, (name, _, retail) in SOURCES.items():
            print(f"{sha}  {name}{'  -> retail' if retail else ''}")
        return 0

    src = pathlib.Path(args.rom)
    data = src.read_bytes()
    sha = identify(data)
    if sha not in SOURCES:
        # Dumps sometimes carry extra bytes after the last bank; retry without.
        if data[:4] == b"NES\x1a":
            size = 16 + data[4] * 0x4000 + data[5] * 0x2000
            sha = identify(data[:size])
        if sha not in SOURCES:
            print(f"error: {src}: not a supported release (SHA-1 {sha}); see --list",
                  file=sys.stderr)
            return 1
    name, extract, expect_retail = SOURCES[sha]
    img = extract(data)
    result = hashlib.sha1(bytes(img.prg) + bytes(img.chr)).hexdigest()
    if expect_retail and result != RETAIL_SHA1:
        print(f"error: extraction from {name} did not reproduce the retail game "
              f"(got {result})", file=sys.stderr)
        return 1

    out = pathlib.Path(args.out) if args.out else src.with_suffix(".smb1.nes")
    out.write_bytes(img.header + bytes(img.prg) + bytes(img.chr))
    print(f"{src.name}: {name}")
    if expect_retail:
        print(f"  wrote {out}: NROM-256, identical to the retail game")
    else:
        print(f"  wrote {out}: NROM-256 (this release's own version of the game)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
