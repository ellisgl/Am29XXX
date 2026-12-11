# Am2917A: datasheet readings

Source: `Am2917A_1985-databook.pdf` (BIP85), with a text layer. The function table
matches the Am2907's except for the bus driver, which is three-state ("the
four drivers are in the high impedance state" while BE is HIGH). The
readings are the Am2907's ([../../Am2907/docs/datasheet-notes.md](../../Am2907/docs/datasheet-notes.md)).
While the chip drives, its own receiver sees its drive, not the pins.

The receiver latches are level sensitive, so there is a
[Am2917_CLK](../../Am2917_CLK/docs/am2917_clk.md) with them as flip-flops on DRCP.

## Test results

- `make`: lint, the selftest (two transceivers sharing a bus), then 50000
  random settled lines against the model: 0 mismatches.
- `make synth` (ECP5): 28 LUT4, 4 flip-flops and 4 latch bits.
- `make logisim`: 3000 lines (12002 vector rows), 0 failures.
