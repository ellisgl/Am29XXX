# Simulation, lint and synthesis for the Am29114. Its interrupt latches are level
# sensitive (always_latch); ../Am29114_CLK is the clocked part.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(wildcard rtl/am29114*.v)
MODEL   := tools/am29114_model.py
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am29114"; verilator --lint-only -Wall --top-module am29114 $(RTL)

$(BUILD)/tb_am29114.vvp: tb/tb_am29114.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

# Random instructions, request pulses (shorter than a cycle), acknowledges and
# cascade pins, checked line by line against the model; its selftest runs
# directed checks and a two-chip cascade.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29114.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# Synthesis (no place and route until a device is chosen).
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29114; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): the 8 interrupt latches are the only latches (mapped into LUTs on ECP5); cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29114.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29114_logisim.py
