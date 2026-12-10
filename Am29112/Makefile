# Simulation, lint and synthesis for the Am29112 replica.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

MODULES := $(addprefix am29112_,condition pla command_register counter dwidth amux adder register cmux incrementer interrupt_logic stack_mux stack_pointer stack) am29112
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
MODEL   := tools/am29112_model.py
BUILD   := build

.PHONY: all lint top cascade synth clean
all: lint top cascade

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

$(BUILD)/%.vvp: tb/%.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Irtl -o $@ $< $(RTL)

# One slice: random instruction stream checked against the Python model.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29112.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $(BUILD)/tb_am29112.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# Two chips as a 16-bit sequencer.
cascade: $(BUILD)/tb_am29112_cascade.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) cgen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/cstim.txt
	vvp -n $(BUILD)/tb_am29112_cascade.vvp +stim=$(BUILD)/cstim.txt +trace=$(BUILD)/ctrace.txt \
	  | tee $(BUILD)/cascade.log
	@! grep -q FAIL $(BUILD)/cascade.log
	python3 $(MODEL) ccheck $(BUILD)/cstim.txt $(BUILD)/ctrace.txt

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
	yosys -p 'read_verilog -Irtl $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29112; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29112.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29112_logisim.py
