# Simulation, lint and synthesis for the Am2910A replica.
# Every test runs twice: stack depth 9 (Am2910A) and 5 (original Am2910).
SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

MODULES := $(addprefix am2910_,pla register_counter zero_detector stack_pointer stack \
           mux incrementer upc) am2910
RTL     := $(addprefix rtl/,$(addsuffix .v,$(MODULES)))
MODEL   := tools/am2910_model.py
BUILD   := build
DEPTHS  := 9 5

.PHONY: all lint top synth clean
all: lint top

lint:
	@for d in $(DEPTHS); do \
	  echo "lint am2910 STACK_DEPTH=$$d"; \
	  verilator --lint-only -Wall -GSTACK_DEPTH=$$d --top-module am2910 $(RTL) || exit 1; \
	done

$(BUILD)/tb_am2910_d%.vvp: tb/tb_am2910.v $(RTL) | $(BUILD)
	iverilog -g2012 -Wall -Wno-timescale -Ptb_am2910.DEPTH=$* -o $@ $< $(RTL)

# Random instruction streams, then the directed sweep, for each depth.
TOP_CYCLES ?= 50000
TOP_SEED   ?= 1
top: $(foreach d,$(DEPTHS),$(BUILD)/tb_am2910_d$(d).vvp) $(MODEL) | $(BUILD)
	python3 $(MODEL) selftest
	python3 $(MODEL) gen $(TOP_CYCLES) $(TOP_SEED) > $(BUILD)/stim.txt
	@for d in $(DEPTHS); do \
	  vvp -n $(BUILD)/tb_am2910_d$$d.vvp +stim=$(BUILD)/stim.txt +trace=$(BUILD)/trace_d$$d.txt >/dev/null && \
	  python3 $(MODEL) check $(BUILD)/stim.txt $(BUILD)/trace_d$$d.txt $$d || exit 1; \
	  python3 $(MODEL) sweep $(TOP_SEED) $$d > $(BUILD)/sweep_d$$d.txt && \
	  vvp -n $(BUILD)/tb_am2910_d$$d.vvp +stim=$(BUILD)/sweep_d$$d.txt +trace=$(BUILD)/sweep_trace_d$$d.txt >/dev/null && \
	  python3 $(MODEL) check $(BUILD)/sweep_d$$d.txt $(BUILD)/sweep_trace_d$$d.txt $$d || exit 1; \
	done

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
	yosys -p 'read_verilog $(RTL); $(SYNTH_CMD_$(FPGA)) -top am2910; tee -o $(BUILD)/synth_$(FPGA)_stat.txt stat' \
	  2>&1 | $(TIMESTAMP) | tee $(BUILD)/synth_$(FPGA).log
	@! grep 'Latch inferred' $(BUILD)/synth_$(FPGA).log
	@! grep -E 'DLATCH|LATCH' $(BUILD)/synth_$(FPGA)_stat.txt
	@echo "synth $(FPGA): no latches; cell counts in $(BUILD)/synth_$(FPGA)_stat.txt"

$(BUILD):
	mkdir -p $@

clean:
	rm -rf $(BUILD)

# Logisim Evolution circuit: regenerates logisim/am2910.circ and runs it in Logisim
# against the reference model. Needs LOGISIM_JAR (the Logisim Evolution 5.1
# jar) and java; not part of 'all'.
.PHONY: logisim
logisim: | $(BUILD)
	python3 tools/am2910_logisim.py
