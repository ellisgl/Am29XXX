# Simulation, lint and synthesis for the Am2902A replica.
# The look-ahead test also uses the Am2901 (RTL and model) from ../Am2901.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

MODULES := am2902
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
AM2901  := ../Am2901
RTL2901 := $(wildcard $(AM2901)/rtl/am2901*.v)
MODEL   := tools/am2902_model.py
BUILD   := build

.PHONY: all lint unit lookahead synth clean
all: lint unit lookahead

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

# Exhaustive: all 512 inputs against the datasheet truth table.
unit: $(BUILD)/tb_am2902.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) vectors > $(BUILD)/vectors.txt
	vvp -n $(BUILD)/tb_am2902.vvp +vec=$(BUILD)/vectors.txt | tee $(BUILD)/unit.log
	@grep -q PASS $(BUILD)/unit.log

$(BUILD)/tb_am2902.vvp: tb/tb_am2902.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

# Four Am2901 slices with Am2902 look-ahead, against both reference models.
LA_CYCLES ?= 50000
LA_SEED   ?= 1
lookahead: $(BUILD)/tb_am2902_lookahead.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) lgen $(LA_CYCLES) $(LA_SEED) > $(BUILD)/lstim.txt
	vvp -n $(BUILD)/tb_am2902_lookahead.vvp +stim=$(BUILD)/lstim.txt +trace=$(BUILD)/ltrace.txt
	python3 $(MODEL) lcheck $(BUILD)/lstim.txt $(BUILD)/ltrace.txt

$(BUILD)/tb_am2902_lookahead.vvp: tb/tb_am2902_lookahead.v $(RTL) $(RTL2901) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL) $(RTL2901)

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
	yosys -p 'read_verilog $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2902; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2902.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2902_logisim.py
