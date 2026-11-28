; iNES header for an NROM-256 board: 2x16K PRG, 1x8K CHR, vertical mirroring.
; (Original to this project; describes the board, contains no game data.)

.segment "HEADER"
    .byte "NES", $1A
    .byte 2             ; PRG ROM size in 16K units
    .byte 1             ; CHR ROM size in 8K units
    .byte %00000001     ; mapper 0 (low nibble), vertical mirroring
    .byte %00000000     ; mapper 0 (high nibble)
    .res 8, 0
