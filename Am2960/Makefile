# Simulation, lint and synthesis for the Am2960 replica.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

MODULES := $(addprefix am2960_,control_logic check_bit_gen syndrome_gen error_detect error_correct core latch) am2960
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
MODEL   := tools/am2960_model.py
BUILD   := build

.PHONY: all lint top cascade c32 c64 synth clean
all: lint top cascade

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

$(BUILD)/tb_am2960.vvp: tb/tb_am2960.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

$(BUILD)/tb_am2960_w%.vvp: tb/tb_am2960_cascade.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Ptb_am2960_cascade.W=$* -o $@ $< $(RTL)

# One chip (16 bits), random stream pin by pin, checked against the Python
# model (whose selftest checks the derived syndrome decode against Tables V
# and XIII).
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am2960.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# 32 bits (two chips) and 64 bits (four chips plus the XOR network), checked
# as words against the 32/39 and 64/72 codes.
cascade: c32 c64
c32 c64: c%: $(BUILD)/tb_am2960_w%.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) cgen $* $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/cstim$*.txt
	vvp -n $< +stim=$(BUILD)/cstim$*.txt +trace=$(BUILD)/ctrace$*.txt
	python3 $(MODEL) ccheck $* $(BUILD)/cstim$*.txt $(BUILD)/ctrace$*.txt

# Synthesis (no place and route until a device is chosen). The Am2960 is
# built from transparent latches and so is this replica: expect latches.
# FPGA = ecp5 | ice40 | gowin | xilinx | generic
FPGA ?= ecp5
SYNTH_CMD_ecp5    := synth_ecp5
SYNTH_CMD_ice40   := synth_ice40
SYNTH_CMD_gowin   := synth_gowin
SYNTH_CMD_xilinx  := synth_xilinx
SYNTH_CMD_generic := synth

# Prefix every log line with wall-clock time and elapsed time since the start.
TIMESTAMP := gawk 'BEGIN { t0 = systime() } \
	{ e = systime() - t0; printf "%s +%02d:%02d:%02d %s\n", strftime("%Y-%m-%d %H:%M:%S"), \
	  e / 3600, (e % 3600) / 60, e % 60, $$0; fflush() }'

synth: $(RTL) | $(BUILD)
	yosys -p 'read_verilog -sv -Irtl $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2960; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@grep -q 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): latches as on the chip, four am2960_latch instances" \
	  "(DIL 16, CL 7, DL 15, DOL 16); cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2960.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2960_logisim.py
