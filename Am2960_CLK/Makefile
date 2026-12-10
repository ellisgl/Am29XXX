# Simulation, lint and synthesis for Am2960_CLK, the clocked Am2960. The logic
# is ../Am2960/rtl/am2960_core.v; the model is the Am2960 model, read clocked.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(addprefix ../Am2960/rtl/am2960_,$(addsuffix .v,control_logic check_bit_gen syndrome_gen error_detect error_correct core)) \
           rtl/am2960_clk_latch.v rtl/am2960_clk.v
MODEL   := tools/am2960_clk_model.py
BUILD   := build

.PHONY: all lint top cascade c32 c64 synth clean
all: lint top cascade

lint:
	@echo "lint am2960_clk"; verilator --lint-only -Wall --top-module am2960_clk $(RTL)

$(BUILD)/tb_am2960_clk.vvp: tb/tb_am2960_clk.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

$(BUILD)/tb_am2960_clk_w%.vvp: tb/tb_am2960_clk_cascade.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Ptb_am2960_clk_cascade.W=$* -o $@ $< $(RTL)

# One chip (16 bits), random stream pin by pin, checked against the Python
# model (whose selftest checks the derived syndrome decode against Tables V
# and XIII).
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am2960_clk.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# 32 bits (two chips) and 64 bits (four chips plus the XOR network), checked
# as words against the 32/39 and 64/72 codes.
cascade: c32 c64
c32 c64: c%: $(BUILD)/tb_am2960_clk_w%.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) cgen $* $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/cstim$*.txt
	vvp -n $< +stim=$(BUILD)/cstim$*.txt +trace=$(BUILD)/ctrace$*.txt
	python3 $(MODEL) ccheck $* $(BUILD)/cstim$*.txt $(BUILD)/ctrace$*.txt

# Synthesis (no place and route until a device is chosen). No latches allowed.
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2960_clk; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2960_clk.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2960_clk_logisim.py
