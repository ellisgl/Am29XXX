# Simulation, lint and synthesis for the Am29327 (edge-triggered registers,
# no latches: no _CLK part).
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(wildcard rtl/am29327*.v)
MODEL   := tools/am29327_model.py
BUILD   := build

.PHONY: all lint alu top synth clean
all: lint alu top

lint:
	@echo "lint am29327"; verilator --lint-only -Wall --top-module am29327 $(RTL)

$(BUILD)/tb_am29327.vvp: tb/tb_am29327.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

$(BUILD)/tb_am29327_alu.vvp: tb/tb_am29327_alu.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

# The ALU alone, flow-through: random operations in every format, precision
# mix, rounding mode and mode-register setting, against the model's ALU.
ALU_CYCLES ?= 100000
alu: $(BUILD)/tb_am29327_alu.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) agen $(ALU_CYCLES) $(TOP_SEED) > $(BUILD)/alu_stim.txt
	vvp -n $< +stim=$(BUILD)/alu_stim.txt +trace=$(BUILD)/alu_trace.txt
	python3 $(MODEL) acheck $(BUILD)/alu_stim.txt $(BUILD)/alu_trace.txt

# Pin by pin: every core operation in the four formats and both integer
# widths, all sign-change combinations of Table 4, mixed precisions, every
# rounding mode, the mode register (traps, saturation, sudden underflow, IBM
# masks, integer multiply formats), the eight input modes, the three pipeline
# modes, feedthrough, the register file and master/slave checking, line by
# line against the model.
TOP_CYCLES ?= 20000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29327.vvp $(MODEL) | $(BUILD)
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29327; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29327.circ and runs it in Logisim
# against the reference model (the ALU alone, then the whole chip). Needs
# LOGISIM_JAR (the Logisim Evolution 5.1 jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29327_logisim.py
