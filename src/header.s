; NES 2.0 header for an NROM-256 board: 2x16K PRG, 1x8K CHR, vertical
; mirroring, matching the header of the No-Intro retail dump.
; (Original to this project; describes the board, contains no game data.)

.include "header.inc"     ; TIMING, written by tools/disasm.py from your dump

.segment "HEADER"
    .byte "NES", $1A
    .byte 2             ; PRG ROM size in 16K units
    .byte 1             ; CHR ROM size in 8K units
    .byte %00000001     ; mapper 0 (low nibble), vertical mirroring
    .byte %00001000     ; mapper 0 (high nibble), NES 2.0 identifier
    .byte $00           ; mapper bits 8-11, submapper 0
    .byte $00           ; PRG/CHR ROM size high bits
    .byte $00           ; no PRG RAM / NVRAM
    .byte $00           ; no CHR RAM
    .byte TIMING        ; timing: 0 NTSC, 1 PAL, 2 multi-region
    .byte $00           ; not a Vs. System / extended console
    .byte $00           ; no miscellaneous ROMs
    .byte $01           ; default expansion device: standard controllers
