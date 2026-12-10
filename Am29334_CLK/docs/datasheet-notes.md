# Am29334_CLK: the Am29334 with clocked storage

`am29334_clk` is the Am29334 register file ([../../Am29334](../../Am29334))
for synchronous FPGA designs. It has the same pins plus `CLK`. The write
enable gates and the address multiplexers are the Am29334's
(`../Am29334/rtl`). All the readings in `../Am29334/docs/datasheet-notes.md`
apply.

## Files

| File | Contents |
|---|---|
| `rtl/am29334_clk.v` | Top: the Am29334 blocks with the clocked RAM and output registers |
| `rtl/am29334_clk_ram.v` | Dual-access RAM written on the rising edge, write-through, side B wins a collision |
| `rtl/am29334_clk_register.v` | Output data register (loads while LE is HIGH) |
| `tb/tb_am29334_clk.v` | One part against the model, one line per CLK cycle |
| `tools/am29334_clk_model.py` | The Am29334 model, one line per CLK cycle |

## What changes

One CLK cycle does what one cycle of Figure 2 does on the chip.
- Each side's RAM address is the read address while WEC is HIGH and the
  write address while it is LOW.
- The enabled bytes are written on the rising edge.
- Each output register loads on the same edge while LE is HIGH, and holds
  while LE is LOW.
- It loads the word as it is after the write (write-through). So, as on the
  chip, a word being written reads as the new data, and when both sides
  write a byte, side B's data is what both sides see.

The level-sensitive timing rules of the chip (the order in which enables,
addresses and data change) no longer apply: everything is sampled at the
edge.

## Verification

- `make top`: the Am29334 test (50,000 random lines), one CLK cycle per line,
  outputs and the whole RAM against the Am29334 model.
- Netlist check: a generic `yosys synth` netlist matched the model on 20,000
  cycles (after 64 lines clearing the RAM), with no unknowns. This checks
  the write-through and side-B behaviour of yosys's memory inference.
  yosys's ECP5 simulation library has no DP16KD behaviour, so the
  block-RAM netlist itself could not be simulated.
- Mutation pass: 4 mutations of the clocked parts (collision priority,
  write-through, write order, LE), all caught.
- `make synth` (ECP5): no latches; 2 DP16KD, 105 LUT4, 78 FFs.
