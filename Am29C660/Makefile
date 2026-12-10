# Simulation, lint and synthesis for the Am29C660 (transparent latches, as on
# the chip; ../Am29C660_CLK is the clocked part).
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(wildcard rtl/am29c660*.v)
INC     := -Irtl
MODEL   := tools/am29c660_model.py
BUILD   := build

.PHONY: all lint top cascade synth clean
all: lint top cascade

lint:
	@echo "lint am29c660"; verilator --lint-only -Wall $(INC) --top-module am29c660 $(RTL)

$(BUILD)/tb_am29c660.vvp: tb/tb_am29c660.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale $(INC) -o $@ $< $(RTL)

$(BUILD)/tb_am29c660_cascade.vvp: tb/tb_am29c660_cascade.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale $(INC) -o $@ $< $(RTL)

# One chip, pin by pin: every mode and CODE ID, Internal Control through the
# Diagnostic Latch, 0-3 bit errors; checked against the model (whose
# selftest checks the derived decode against Tables 5, 8 and 11).
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29c660.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# Figure 8: two chips as a 64-bit EDC, checked as words against the 64/72 code.
cascade: $(BUILD)/tb_am29c660_cascade.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) cgen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/cstim.txt
	vvp -n $< +stim=$(BUILD)/cstim.txt +trace=$(BUILD)/ctrace.txt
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
	yosys -p 'read_verilog -sv $(INC) $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29c660; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@grep -q 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): latches as on the chip, four am29c660_latch instances" \
	  "(DIL 32, CL 8, DL 32, DOL 32); cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29c660.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29c660_logisim.py
