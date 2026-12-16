# Am2953: datasheet readings

Source: `Am2952-2953_1985-databook.pdf` (BIP85), with a text layer.

- **No flags.** The general description is the Am2950's ("on chip flag
  flip-flops ... edge-sensitive clear inputs"), but the pin description and
  the 24-pin connection diagram have no FR, FS, CLRR or CLRS. The replica
  follows the pins. Listed in [../../docs/open-issues.md](../../docs/open-issues.md).

- **Own drive on the bus.** The registers load from the A and B pins, so a
  register loading from a bus the chip itself drives takes that drive. The
  random tests avoid loading such a register on the same edge as the one
  that drives it, because which value it sees then depends on gate delays.
- **No flags: confirmed.** The second-source CY29FCT52T (Cypress 1995 High-Performance Data Book, "function,
  pinout, and drive compatible with ... AM2952; the Am2953 is its inverting twin") is a 24-pin part with clock,
  clock enable and output enable per register, and no flags.

## Test results

- `make`: lint, the family selftest, then 50000 random lines against the
  model: 0 mismatches.
- `make synth` (ECP5): 34 LUT4, 16 flip-flops, no latches.
- `make logisim`: 3000 lines (9000 vector rows), 0 failures.
