# Am2918: datasheet readings

Source: the Am2918 sheet in `docs/` (BIP85). The truth table defines the
part completely, so no reading needed judgement.

## Test results

- `make`: lint, the selftest, then 50000 random cycles against the model:
  0 mismatches.
- `make synth` (ECP5): 1 LUT4 and 4 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
