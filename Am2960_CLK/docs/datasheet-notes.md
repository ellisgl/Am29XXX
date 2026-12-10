# Am2960_CLK: the Am2960 with clocked storage

`am2960_clk` is the Am2960 EDC unit ([../../Am2960](../../Am2960)) for
synchronous FPGA designs. It has the same pins plus `CLK`. The same logic is
used: `../Am2960/rtl/am2960_core.v` and its block modules, which hold
everything from the datasheet's functional equations. All the datasheet readings in
`../Am2960/docs/datasheet-notes.md` apply.

## What changes

The Am2960 is built from four transparent latches. Here each one is a
register with a flow-through path:

| Storage | Enable | Output |
|---|---|---|
| Data Input | LE_IN | 0 in Initialize, else DATA_in while LE_IN, else the register |
| Check Bit | LE_IN, or CODE ID 011 | CB while open, else the register |
| Diagnostic | LE_DIAG | DATA_in while LE_DIAG, else the register |
| Data Output | LE_OUT | the corrected/passed data while LE_OUT, else the register |

Each register captures its flow-through value on every rising edge of `CLK`.
While an enable is HIGH, the part therefore behaves like the open latch,
with no added latency. Once the enable goes LOW, it holds what it had at the
last edge. With the enables and data synchronous to `CLK`, it matches the
chip cycle for cycle.

The result has 54 flip-flops, no latches and no combinational loops.

## Using it

- **Hold times.** Drive every input from the `CLK` domain. A latch enable
  that falls must have been HIGH across at least one rising edge with the
  data it should keep. That edge stands in for the chip's latch-closing
  hold time.
- **Feedback loops, same as the chip.** In the 32- and 64-bit
  configurations, don't hold LE_IN HIGH while the syndromes are fed back to
  the CB lines. The real board can't do that either: it would loop the
  syndromes through the open check-bit latch.
- **Differences from the chip.** The only observable one: on the chip, new
  inputs can act on the *old* Diagnostic Latch contents for a moment before
  LE_DIAG opens. With internal control that can briefly select Initialize
  and clear the data input latch. Here LE_DIAG's new data takes effect
  together with the other inputs, so that transient can't happen. Real
  designs avoid it on the chip too.

## Files

| File | Contents |
|---|---|
| `rtl/am2960_clk.v` | Top: four `am2960_clk_latch` instances, `am2960_core`, pins |
| `rtl/am2960_clk_latch.v` | Flow-through register in place of one of the Am2960's latches |
| `tb/tb_am2960_clk.v` | One chip, one CLK pulse per stimulus line |
| `tb/tb_am2960_clk_cascade.v` | 32- and 64-bit arrays, as for the Am2960 |
| `tools/am2960_clk_model.py` | Wrapper: the Am2960 model with its clocked reading (`clk`) |

Build with `../Am2960/rtl/am2960_{control_logic,check_bit_gen,syndrome_gen,error_detect,error_correct,core}.v`
and `rtl/am2960_clk_latch.v rtl/am2960_clk.v` (the Makefile's `RTL` list).

## Verification

Same stimulus and model as the Am2960, with the outputs sampled after each
clock edge. Each test had 0 mismatches:
- one chip, 50,000 cycles;
- 32-bit array, 50,001 cycles;
- 64-bit array, 50,000 cycles.

Checking the clocked traces against the latch reading instead gives 89 and 7
mismatches. Those are exactly the Diagnostic-Latch transient above, so the
reading matters and is tested.

Planted bugs in the storage:
- output not flow-through: caught;
- Initialize not clearing: caught;
- Diagnostic register loading without LE_DIAG: caught;
- CODE ID 011 check register not forced open: not caught. That one can't be
  seen, as on the Am2960, because CODE ID 011 reads the CB pins directly.

ECP5 (yosys): 418 LUT4, 149 PFUMX, 54 L6MUX21, 54 FF, no latches.
