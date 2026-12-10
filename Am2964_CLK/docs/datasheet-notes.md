# Am2964_CLK: the Am2964 with clocked storage

`am2964_clk` is the Am2964 dynamic memory controller
([../../Am2964](../../Am2964)) for synchronous FPGA designs. It has the
same pins plus `CLK`. The same logic is used:
`../Am2964/rtl/am2964_core.v` and its block modules (address mux, refresh
address and TC, RAS decoder, CAS buffer).
All the readings in `../Am2964/docs/datasheet-notes.md` apply.

## What changes

| Am2964 | Am2964_CLK |
|---|---|
| 18 transparent input latches (LE) | Registers with a flow-through path: the inputs while LE is HIGH, otherwise the value from the last rising CLK edge with LE HIGH |
| Counter clocked by the rising edge of RFSH_n \| RASI_n | `CLK` samples RFSH_n \| RASI_n. A sampled LOW-to-HIGH change advances the counter at that edge |
| CLR_n clears asynchronously | CLR_n is sampled. The counter clears at the edge |

There are no latches and no derived clocks: 27 flip-flops, all on `CLK`.

## Using it

- **Synchronous strobes.** Drive RFSH_n, RASI_n and CLR_n from the `CLK`
  domain. Each LOW must cover at least one rising edge, or the refresh cycle
  (or the clear) is missed.
- **One edge late.** The counter, and so the refresh address and TC, change
  at the edge that sees the strobe rise, not at the strobe itself. A
  controller that starts the next refresh on the following cycle sees the
  new address, as it would on the chip.
- **Input latches.** Hold A and RSEL across at least one rising edge with LE
  HIGH before dropping LE.

## Files

| File | Contents |
|---|---|
| `rtl/am2964_clk.v` | Top: input registers, refresh counter, `am2964_core`, pins |
| `rtl/am2964_clk_latch.v` | Flow-through register in place of one of the Am2964's input latches |
| `rtl/am2964_clk_refresh_counter.v` | Refresh counter, advanced on the sampled end of a refresh cycle |
| `tb/tb_am2964_clk.v` | The Am2964 test with one CLK pulse per line, sampled after the edge |
| `tools/am2964_clk_model.py` | Wrapper: the Am2964 model, unchanged |

Build with `../Am2964/rtl/am2964_{refresh_address,address_mux,ras_decode,cas_buffer,core}.v`
and `rtl/am2964_clk_latch.v rtl/am2964_clk_refresh_counter.v rtl/am2964_clk.v`.

## Verification

- **Simulation.** Sampled after each edge, the clocked part does exactly
  what the Am2964 model predicts step by step. Same stimulus as the Am2964,
  including burst refreshes through terminal count: 50,079 cycles, 0
  mismatches.
- **Planted bugs.** Three were planted and all were caught:
  - advance at the start of a refresh cycle;
  - row register not flow-through;
  - edge detect on RASI only.
- **Synthesis (ECP5, yosys).** 54 LUT4, 4 CCU2C, 27 FF, no latches.
