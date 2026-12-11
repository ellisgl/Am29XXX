# Am2950: datasheet readings

Source: `Am2950-2951_1985-databook.pdf` (BIP85), with a text layer.

- **Flag clear against a simultaneous set.** The flag table's clear row has
  CE and CP as don't-care, and the set row needs "no LOW-to-HIGH transition"
  on CLR. The replica lets the clear win. The testbench raises the clocks
  before the clears within a line, so both RTL and model see set, then
  clear. Listed in [../../docs/open-issues.md](../../docs/open-issues.md).
- **Two-clock flag.** The flag flip-flop is set by CP and cleared by CLR's
  edge. The RTL builds it from two flip-flops, one per clock, and reads the
  flag as their XOR (`am2950_flag.v`). That synthesises without latches or
  asynchronous loops.

- **Own drive on the bus.** The registers load from the A and B pins, so a
  register loading from a bus the chip itself drives takes that drive. The
  random tests avoid loading such a register on the same edge as the one
  that drives it, because which value it sees then depends on gate delays.

## Test results

- `make`: lint, the family selftest, then 50000 random lines against the
  model: 0 mismatches.
- `make synth` (ECP5): 22 LUT4, 20 flip-flops, no latches.
- `make logisim`: 3000 lines (9000 vector rows), 0 failures.
