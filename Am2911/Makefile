# Simulation, lint and synthesis for the Am2911A replica. The Am2911A is the
# Am2909A with the OR inputs removed and R tied to D, so the core RTL and the
# reference model live in ../Am2909.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(addprefix ../Am2909/rtl/am2909_,$(addsuffix .v,address_reg stack_pointer file mux output incrementer upc)) \
           ../Am2909/rtl/am2909.v rtl/am2911.v
MODEL   := tools/am2911_model.py
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am2911"; verilator --lint-only -Wall --top-module am2911 $(RTL)

$(BUILD)/tb_am2911.vvp: tb/tb_am2911.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL)

# One slice, random stream, checked against the Am2909 model in 2911 mode.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am2911.vvp $(MODEL) | $(BUILD)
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
	yosys -p 'read_verilog $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2911; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2911.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2911_logisim.py
