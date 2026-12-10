# Simulation, lint and synthesis for the Am2903 replica.
SHELL := /bin/bash
export PYTHONDONTWRITEBYTECODE := 1
.SHELLFLAGS := -o pipefail -c

MODULES := am2903_pla am2903_ram am2903_r_mux am2903_s_mux am2903_alu am2903_flags \
           am2903_alu_shifter am2903_q_shifter am2903_q_register am2903_sign_compare \
           am2903_zero am2903
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
MODEL   := tools/am2903_model.py
BUILD   := build

.PHONY: all lint top cascade synth clean
all: lint top cascade

lint:
	@for m in $(MODULES); do \
	  echo "lint $$m"; verilator --lint-only -Wall -Irtl --top-module $$m $(RTL) || exit 1; \
	done

$(BUILD)/%.vvp: tb/%.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Irtl -o $@ $< $(RTL)

# One slice: random instruction stream, then every I at every slice position,
# all checked against the Python model (whose selftest runs the microprograms).
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am2903.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $(BUILD)/tb_am2903.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt
	python3 $(MODEL) sweep $(TOP_SEED) > $(BUILD)/sweep.txt
	vvp -n $(BUILD)/tb_am2903.vvp +stim=$(BUILD)/sweep.txt +trace=$(BUILD)/sweep_trace.txt
	python3 $(MODEL) check $(BUILD)/sweep.txt $(BUILD)/sweep_trace.txt

# Four slices (LSS, IS, IS, MSS): random cycles mixed with multiply, divide,
# normalize, increment and sign/magnitude microprograms.
cascade: $(BUILD)/tb_am2903_cascade.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) cgen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/cstim.txt
	vvp -n $(BUILD)/tb_am2903_cascade.vvp +stim=$(BUILD)/cstim.txt +trace=$(BUILD)/ctrace.txt \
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
	yosys -p 'read_verilog -Irtl $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2903; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2903.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2903_logisim.py
