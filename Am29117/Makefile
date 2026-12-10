# Simulation, lint and synthesis for the Am29117 replica. The processor core
# and the reference model are the Am29116's (../Am29116); this part adds the
# D-port data latch.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

CORE_DIR := ../Am29116/rtl
CORE     := $(addprefix $(CORE_DIR)/am29116_,ram acc alu barrel_shifter priority_encoder \
            status_register test_logic decoder instruction_latch core)
MODULES  := am29117_dle am29117
RTL      := $(addsuffix .v,$(CORE)) $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
INC      := $(CORE_DIR)/am29116_defs.vh
MODEL    := tools/am29117_model.py
BUILD    := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -I$(CORE_DIR) --top-module $$m $(RTL) || exit 1; \
	done

$(BUILD)/%.vvp: tb/%.v $(RTL) $(INC) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -I$(CORE_DIR) -o $@ $< $(RTL)

# Random instruction stream, then every instruction word, against the model.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29117.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $(BUILD)/tb_am29117.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt
	python3 $(MODEL) sweep $(TOP_SEED) > $(BUILD)/sweep.txt
	vvp -n $(BUILD)/tb_am29117.vvp +stim=$(BUILD)/sweep.txt +trace=$(BUILD)/sweep_trace.txt
	python3 $(MODEL) check $(BUILD)/sweep.txt $(BUILD)/sweep_trace.txt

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
	yosys -p 'read_verilog -I$(CORE_DIR) $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29117; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29117.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'. The decoder ROMs come from simulating
# rtl/am29116_decoder.v, so it needs iverilog too.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29117_logisim.py
