# Simulation and lint for the Am29116 replica.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

MODULES  := $(addprefix am29116_,ram acc dle alu barrel_shifter priority_encoder \
            status_register test_logic decoder instruction_latch core) am29116
RTL      := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
INC      := rtl/am29116_defs.vh
TBS      := tb_am29116_storage tb_am29116_units
TOP_TB   := tb_am29116
BUILD    := build

.PHONY: all lint sim top synth clean
all: lint sim top

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

sim: $(addprefix $(BUILD)/,$(addsuffix .vvp,$(TBS))) $(BUILD)/tb_am29116.vvp
	@for t in $(addprefix $(BUILD)/,$(addsuffix .vvp,$(TBS))); do vvp -n $$t || exit 1; done

$(BUILD)/%.vvp: tb/%.v $(RTL) $(INC) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Irtl -o $@ $< $(RTL)

# Whole-chip test: random instruction stream checked against the Python model.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29116.vvp tools/am29116_model.py | $(BUILD)
	python3 tools/am29116_model.py selftest
	python3 tools/am29116_model.py gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $(BUILD)/tb_am29116.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 tools/am29116_model.py check $(BUILD)/stim.txt $(BUILD)/trace.txt
	python3 tools/am29116_model.py sweep $(TOP_SEED) > $(BUILD)/sweep.txt
	vvp -n $(BUILD)/tb_am29116.vvp +stim=$(BUILD)/sweep.txt +trace=$(BUILD)/sweep_trace.txt
	python3 tools/am29116_model.py check $(BUILD)/sweep.txt $(BUILD)/sweep_trace.txt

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

synth: $(RTL) $(INC) | $(BUILD)
	yosys -p 'read_verilog -Irtl $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29116; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29116.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'. The decoder ROMs come from simulating
# rtl/am29116_decoder.v, so it needs iverilog too.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29116_logisim.py
