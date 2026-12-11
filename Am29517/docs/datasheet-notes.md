# Am29517: datasheet readings

The Am29516 and Am29517 share one datasheet; all the readings are in
[../../Am29516/docs/datasheet-notes.md](../../Am29516/docs/datasheet-notes.md).
For the Am29517 the round register is a single flip-flop, loaded when ENX
or ENY is LOW. ENP loads both product registers.

## Test results

- `make`: lint, the shared selftest, and 50000 random cycles with random
  enables against the model: 0 mismatches.
- `make synth` (ECP5): 1 MULT18X18D, 123 LUT4 and 70 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
