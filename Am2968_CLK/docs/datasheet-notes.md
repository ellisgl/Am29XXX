# Am2968_CLK: notes

Not an AMD part: the Am2968 for FPGAs. The readings are the Am2968's
([../../Am2968/docs/datasheet-notes.md](../../Am2968/docs/datasheet-notes.md)).

## Test results

- `make`: lint, the Am2968 model's selftest, then 50000 random lines against
  the model (clocked): 0 mismatches.
- `make synth` (ECP5): 66 LUT4, 10 CCU2C, 41 flip-flops, no latches.
- `make logisim`: 3000 lines (6000 vector rows), 0 failures.
