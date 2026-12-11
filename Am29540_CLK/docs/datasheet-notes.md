# Am29540_CLK: notes

Not an AMD part: the Am29540 for FPGAs, with no latches. The readings are the
Am29540's ([../../Am29540/docs/datasheet-notes.md](../../Am29540/docs/datasheet-notes.md)).

## Test results

- `make`: lint, the Am29540 model's selftest, then 50000 random lines
  against the model (clocked): 0 mismatches.
- `make synth` (ECP5): 1525 LUT4, 51 CCU2C, 55 flip-flops, no latches.
- `make logisim`: 3000 lines (6000 vector rows), 0 failures.
