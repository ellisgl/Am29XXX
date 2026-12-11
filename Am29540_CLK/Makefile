# Simulation, lint and synthesis for Am29540_CLK, the clocked Am29540. The logic
# is ../Am29540/rtl (all but the latches); the model is the Am29540 model.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(filter-out %/am29540.v %/am29540_length_latch.v %/am29540_type_latch.v,$(wildcard ../Am29540/rtl/am29540_*.v)) \
           rtl/am29540_clk_setup_register.v rtl/am29540_clk.v
MODEL   := tools/am29540_clk_model.py
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am29540_clk"; verilator --lint-only -Wall --top-module am29540_clk $(RTL)

$(BUILD)/tb_am29540_clk.vvp: tb/tb_am29540_clk.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -I ../Am29540/tb -o $@ $< $(RTL)

# Random counter instructions, address selects, lengths and types, checked line
# by line against the Am29540 model (clocked); its selftest runs FFTs.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29540_clk.vvp $(MODEL) | $(BUILD)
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29540_clk; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29540_clk.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29540_clk_logisim.py
