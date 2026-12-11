# Simulation, lint and synthesis for the Am2906: the Am2905's blocks
# (../Am2905/rtl) and an odd parity output. Its receiver latches are level
# sensitive; ../Am2906_CLK is the clocked part.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(filter-out %/am2905.v,$(wildcard ../Am2905/rtl/am2905_*.v)) $(wildcard rtl/am2906*.v)
MODEL   := ../Am2905/tools/am2905_model.py
TB      := ../Am2905/tb/tb_am2905.v
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am2906"; verilator --lint-only -Wall --top-module am2906 $(RTL)

$(BUILD)/tb_am2906.vvp: $(TB) $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -DAM2906 -o $@ $(TB) $(RTL)

# Random strobes, enables, bus lines and data, checked line by line against the
# family model (../Am2905/tools/am2905_model.py); its selftest runs two
# transceivers on one bus.
TOP_LINES ?= 50000
TOP_SEED  ?= 1
top: $(BUILD)/tb_am2906.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest 2906
	python3 $(MODEL) gen $(TOP_LINES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt 2906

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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2906; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): the 4 receiver latches are the only latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2906.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2906_logisim.py
