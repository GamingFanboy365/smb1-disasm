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

ANNOTATIONS := $(wildcard annotations/*.txt)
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
	$(CA65) -o $@ $<

$(BUILD)/prg.o: $(BUILD)/disasm.stamp
	$(CA65) -o $@ $(BUILD)/prg.s

$(BUILD)/chr.o: src/chr.s $(BUILD)/disasm.stamp
	$(CA65) --bin-include-dir $(BUILD) -o $@ $<

$(BUILD)/smb1.nes: src/nrom.cfg $(OBJS)
	$(LD65) -C src/nrom.cfg -o $@ $(OBJS)

verify: $(BUILD)/smb1.nes
	@if cmp -s $(BUILD)/smb1.nes $(BUILD)/baserom.nes; then \
		echo "OK: $(BUILD)/smb1.nes is byte-identical to $(ROM)"; \
	else \
		echo "MISMATCH: rebuilt ROM differs from $(ROM)"; \
		cmp $(BUILD)/smb1.nes $(BUILD)/baserom.nes | head -5; exit 1; \
	fi

clean:
	rm -rf $(BUILD)

# ROM-free tests of the tooling (safe for CI).
.PHONY: test
test:
	$(PYTHON) tests/selftest.py
