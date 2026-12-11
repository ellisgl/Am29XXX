# Am29521: datasheet readings

Source: `Am29520-29521_1985-databook.pdf` (BIP85 7-54 to 7-63), shared with
the Am29520. The readings are the Am29520's
([../../Am29520/docs/datasheet-notes.md](../../Am29520/docs/datasheet-notes.md)).

## Test results

- `make`: lint, the selftest, then 50000 random lines against the model: 0
  mismatches.
- `make synth` (ECP5): 44 LUT4, 32 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
