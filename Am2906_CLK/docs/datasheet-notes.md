# Am2906_CLK: notes

Not an AMD part: the Am2906 for FPGAs, with no latches. The readings are the
Am2906's ([../../Am2906/docs/datasheet-notes.md](../../Am2906/docs/datasheet-notes.md)).

## Test results

- `make`: lint, the selftest, then 50000 random lines (one DRCP edge each)
  against the family model, clocked: 0 mismatches.
- `make synth` (ECP5): 21 LUT4, 8 flip-flops, no latches.
- `make logisim`: 3000 lines (6002 vector rows), 0 failures.
