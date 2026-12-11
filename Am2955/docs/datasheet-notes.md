# Am2955: datasheet readings

Source: `Am2954-2955_1985-databook.pdf` (BIP85), with a text layer. The function table
(shared by the Am2954 and Am2955) defines the part completely: it gives Q as
the Am2954's D, so the Am2955 stores the inverse of D and drives Q.
The replica stores D and inverts at the output; the pins see the same thing.

## Test results

- `make`: lint, the selftest, then 50000 random cycles against the model:
  0 mismatches.
- `make synth` (ECP5): 9 LUT4, 8 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
