# Build Super Mario Bros. from YOUR ROM plus this repository's annotations.
#
#   make                       # uses ./baserom.nes
#   make ROM=path/to/smb1.nes
#
# Everything produced (source, CHR, ROM) lands in build/ and is git-ignored.

ROM     ?= baserom.nes
BUILD   := build
CA65    ?= ca65
LD65    ?= ld65
PYTHON  ?= python3

ANNOTATIONS := $(wildcard annotations/*.txt annotations/*/*.txt)
TOOLS       := $(wildcard tools/*.py)
OBJS        := $(BUILD)/header.o $(BUILD)/prg.o $(BUILD)/chr.o

.PHONY: all disasm verify clean

all: verify

disasm: $(BUILD)/disasm.stamp

# One run writes prg.s, chr.bin and baserom.nes; the stamp tracks all three.
$(BUILD)/disasm.stamp: $(ROM) $(ANNOTATIONS) $(TOOLS)
	$(PYTHON) tools/disasm.py $(ROM) -o $(BUILD)
	@touch $@

$(BUILD)/header.o: src/header.s $(BUILD)/disasm.stamp
	$(CA65) -I $(BUILD) -o $@ $<

$(BUILD)/prg.o: $(BUILD)/disasm.stamp
	$(CA65) -o $@ $(BUILD)/prg.s

$(BUILD)/chr.o: src/chr.s $(BUILD)/disasm.stamp
	$(CA65) --bin-include-dir $(BUILD) -o $@ $<

$(BUILD)/smb1.nes: src/nrom.cfg $(OBJS)
	$(LD65) -C $(BUILD)/link.cfg -o $@ $(OBJS)

# The 16-byte header isn't game data and dumps disagree on its format
# (iNES 1.0 vs NES 2.0), so only PRG+CHR must match; a header difference
# is reported but not fatal.
verify: $(BUILD)/smb1.nes
	@if cmp -s -i 16 $(BUILD)/smb1.nes $(BUILD)/baserom.nes; then \
		echo "OK: PRG+CHR of $(BUILD)/smb1.nes is byte-identical to $(ROM)"; \
	else \
		echo "MISMATCH: rebuilt PRG+CHR differs from $(ROM)"; \
		cmp -i 16 $(BUILD)/smb1.nes $(BUILD)/baserom.nes | head -5; exit 1; \
	fi
	@if cmp -s $(BUILD)/smb1.nes $(BUILD)/baserom.nes; then \
		echo "OK: whole file is byte-identical, header included"; \
	else \
		echo "note: iNES header differs from $(ROM) (src/header.s is NES 2.0)"; \
	fi

clean:
	rm -rf $(BUILD)

# ROM-free tests of the tooling (safe for CI).
.PHONY: test
test:
	$(PYTHON) tests/selftest.py

# Recount annotation coverage and write the ratings into README.md.
.PHONY: progress wiki port
progress:
	$(PYTHON) tools/progress.py $(ROM) --readme $(if $(EUROPE),--europe $(EUROPE)) $(if $(NWC),--nwc $(NWC)) $(if $(FDS),--fds $(FDS))

# Carry the retail annotations over to another release:
#   make port OTHER=europe.nes RELEASE=europe
port:
	$(PYTHON) tools/port_annotations.py $(ROM) $(OTHER) --release $(RELEASE)

# Regenerate the per-level wiki pages from the ROM.
wiki:
	$(PYTHON) tools/wiki_levels.py $(ROM)
