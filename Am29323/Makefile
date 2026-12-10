# Simulation, lint and synthesis for the Am29323 replica.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

MODULES := $(addprefix am29323_,parity_check register instruction_register input_mux \
             multiplier_array shifter adder t_mux output_mux parity_gen hard_error) am29323
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
MODEL   := tools/am29323_model.py
BUILD   := build

.PHONY: all lint top mpy64 synth clean
all: lint top mpy64

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

$(BUILD)/%.vvp: tb/%.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Irtl -o $@ $< $(RTL)

# Random stimulus (every control, slave mode, parity and pin faults)
# checked against the Python model.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29323.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $(BUILD)/tb_am29323.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# Table 5 microcode: pipelined 64 x 64-bit products, signed and unsigned,
# checked against the model and against exact 128-bit products.
MPY64_N ?= 2000
mpy64: $(BUILD)/tb_am29323.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) gen64 $(MPY64_N) $(TOP_SEED) > $(BUILD)/stim64.txt
	vvp -n $(BUILD)/tb_am29323.vvp +stim=$(BUILD)/stim64.txt +trace=$(BUILD)/trace64.txt
	python3 $(MODEL) check64 $(BUILD)/stim64.txt $(BUILD)/trace64.txt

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
	yosys -p 'read_verilog -Irtl $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29323; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29323.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29323_logisim.py
