# Simulation, lint and synthesis for Am29334_CLK, the clocked Am29334. The
# write enables and address multiplexers are ../Am29334/rtl; the model is the
# Am29334 model.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := ../Am29334/rtl/am29334_write_enable.v ../Am29334/rtl/am29334_address_mux.v \
           $(wildcard rtl/am29334_clk*.v)
MODEL   := tools/am29334_clk_model.py
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am29334_clk"; verilator --lint-only -Wall --top-module am29334_clk $(RTL)

$(BUILD)/tb_am29334_clk.vvp: tb/tb_am29334_clk.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

# Random input states (half of them in the Figure 2 clocking), checked line
# by line against the model: outputs and the whole RAM.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29334_clk.vvp $(MODEL) | $(BUILD)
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29334_clk; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29334_clk.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29334_clk_logisim.py
