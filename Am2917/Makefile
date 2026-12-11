# Simulation, lint and synthesis for the Am2917A: the Am2907 with a three-state
# bus driver (../Am2915/rtl). Its receiver latches are
# level sensitive; ../Am2917_CLK is the clocked part.
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(filter-out %/am2905.v %/am2905_bus_driver.v %/am2905_driver_register.v,$(wildcard ../Am2905/rtl/am2905_*.v)) ../Am2915/rtl/am2915_bus_driver.v ../Am2907/rtl/am2907_driver_register.v ../Am2906/rtl/am2906_parity.v $(wildcard rtl/am2917*.v)
MODEL   := ../Am2915/tools/am2915_model.py
TB      := ../Am2915/tb/tb_am2915.v
BUILD   := build

.PHONY: all lint top synth clean
all: lint top

lint:
	@echo "lint am2917"; verilator --lint-only -Wall --top-module am2917 $(RTL)

$(BUILD)/tb_am2917.vvp: $(TB) $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -DAM2917 -o $@ $(TB) $(RTL)

# Random strobes, enables, bus lines and data, checked line by line against the
# family model (../Am2915/tools/am2915_model.py); its selftest runs two
# transceivers on one bus.
TOP_LINES ?= 50000
TOP_SEED  ?= 1
top: $(BUILD)/tb_am2917.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest 2917
	python3 $(MODEL) gen $(TOP_LINES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt 2917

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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2917; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): the 4 receiver latches are the only latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2917.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2917_logisim.py
