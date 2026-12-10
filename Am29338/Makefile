# Simulation, lint and synthesis for the Am29338 (RAM written while QCLK is
# LOW and asynchronous RESET/RXMIT, as on the chip; ../Am29338_CLK is the
# single-clock part).
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c
export PYTHONDONTWRITEBYTECODE := 1

RTL     := $(wildcard rtl/am29338*.v)
MODEL   := tools/am29338_model.py
BUILD   := build

.PHONY: all lint top cascade synth clean
all: lint top cascade

lint:
	@echo "lint am29338"; verilator --lint-only -Wall --top-module am29338 $(RTL)

$(BUILD)/tb_am29338.vvp: tb/tb_am29338.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL) 2>&1 | { grep -v 'sorry: constant selects' || true; }

$(BUILD)/tb_am29338_cascade.vvp: tb/tb_am29338_cascade.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -o $@ $< $(RTL) 2>&1 | { grep -v 'sorry: constant selects' || true; }

# One chip: random queue/dequeue traffic swept between empty and full, with
# swaps, wide dequeues, POS, RESET, RXMIT and parity errors; outputs and the
# whole RAM checked line by line against the model.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(BUILD)/tb_am29338.vvp $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	vvp -n $< +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace.txt
	python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace.txt

# Four chips cascaded horizontally (POS 0..3), up to 16 bytes dequeued.
cascade: $(BUILD)/tb_am29338_cascade.vvp $(MODEL) | $(BUILD)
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
	yosys -p 'read_verilog -sv $(RTL); $(SYNTH_CMD_$(FPGA)) -top am29338; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@grep -q 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@echo "synth $(FPGA): RAM latches as on the chip (am29338_slice_ram x4) and the dequeue pointers' POS latches;" \
	  "cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am29338.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am29338_logisim.py
