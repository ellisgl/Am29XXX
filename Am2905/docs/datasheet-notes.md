# Am2905: datasheet readings

Source: `Am2905_1985-databook.pdf` (BIP85), with a text layer.

- The function table and pin description define the part completely; the
  replica follows them.
- **Open collector.** "Data from the A or B inputs is inverted at the BUS
  output": a 1 in the driver register pulls the line LOW. The receiver's
  differential amplifier reads the line, so it also sees other drivers on
  the bus (wired-AND of LOW pulls).

The receiver latches are level sensitive, so there is a
[Am2905_CLK](../../Am2905_CLK/docs/am2905_clk.md) with them as flip-flops on DRCP.

## Test results

- `make`: lint, the family model's selftest (two transceivers sharing a bus),
  then 50000 random settled lines against the model: 0 mismatches.
- `make synth` (ECP5): 21 LUT4, 4 flip-flops and 4 latch bits.
- `make logisim`: 3000 lines (12002 vector rows), 0 failures.
