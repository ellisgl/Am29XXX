# Simulation, lint and synthesis for the Am2957 (the Am2956 inverting). Its latches are level
# sensitive; ../Am2957_CLK is the clocked part.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(filter-out %/am2956.v,$(wildcard ../Am2956/rtl/am2956_*.v)) rtl/am2957.v
MODEL   := ../Am2956/tools/am2956_model.py
TB      := ../Am2956/tb/tb_am2956.v
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am2957"; verilator --lint-only -Wall --top-module am2957 $(RTL)

$(BUILD)/tb_am2957.vvp: $(TB) $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -DDUT=am2957 -o $@ $(TB) $(RTL)

# Random latch enables, output enables and data, checked line by line against
# the family model (../Am2956/tools/am2956_model.py).
TOP_LINES ?= 50000
TOP_SEED  ?= 1
top: $(BUILD)/tb_am2957.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_LINES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt 2957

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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2957; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): the 8 latches are the only latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2957.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2957_logisim.py
