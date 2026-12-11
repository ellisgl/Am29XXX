# Am2950_CLK: notes

Not an AMD part: the Am2950 for FPGAs, on one clock. The readings are the
Am2950's ([../../Am2950/docs/datasheet-notes.md](../../Am2950/docs/datasheet-notes.md)).
A CLR held HIGH clears its flag once, at the first edge, just as the Am2950
clears once per rising edge.

## Test results

- `make`: lint, the selftest, then 50000 random lines (one CLK edge each)
  against the family model, clocked: 0 mismatches.
- `make synth` (ECP5): 20 LUT4, 20 flip-flops, no latches.
- `make logisim`: 3000 lines (6000 vector rows), 0 failures.
