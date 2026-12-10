# Am29C660_CLK: the Am29C660 with clocked storage

`am29c660_clk` is the Am29C660 EDC ([../../Am29C660](../../Am29C660)) for
synchronous FPGA designs. It has the same pins plus `CLK`. The logic is
`../Am29C660/rtl/am29c660_core.v` and its blocks, so all the readings in
`../Am29C660/docs/datasheet-notes.md` apply.

## Files

| File | Contents |
|---|---|
| `rtl/am29c660_clk.v` | Top: the Am29C660 with clocked storage |
| `rtl/am29c660_clk_latch.v` | Register with a flow-through path, in place of each latch |
| `tb/tb_am29c660_clk.v` | One part, pin by pin, one CLK edge per line |
| `tb/tb_am29c660_clk_cascade.v` | Figure 8 with two parts, two CLK edges per line |
| `tools/am29c660_clk_model.py` | The Am29C660 model, read clocked |

## What changes

Each of the four latches (Data Input, Check Bit Input, Diagnostic, Data
Output) is a register R with a flow-through path. Q = 0 while the clear is
active (Data Input Latch in Initialize), else D while the enable is HIGH,
else R. R takes Q on every rising CLK edge.
- While an enable is HIGH, the part behaves like the open latch, with no
  added latency.
- Once the enable goes LOW, it holds what it had at the last edge.
- With the enables and data synchronous to CLK, it matches the chip.

The one difference: an Initialize state that lasts only part of a cycle
clears the Data Input Latch on the chip, but here only if it is present at
the edge. The model's `clk` reading drops that in-between clear.

## Verification

- `make top`: the Am29C660 single-chip test (50,000 lines), one edge per
  line.
- `make cascade`: Figure 8, 50,000 lines, an edge after latching the data
  and an edge after the correction.
- Mutation pass: 2 mutations of the storage element (clear, edge capture),
  caught (shared with the Am29C660 pass).
- `make synth` (ECP5): no latches; 522 LUT4, 85 FFs. Of the 104 storage
  bits, Diagnostic Latch bits 13-31 are don't-cares and are removed.
