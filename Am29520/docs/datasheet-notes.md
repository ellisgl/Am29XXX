# Am29520: datasheet readings

Source: `Am29520-29521_1985-databook.pdf` (BIP85 7-54 to 7-63). The same
file is in ../../Am29521/docs.

- **Register moves** are Figure 1's diagrams, with the general description:
  in the Am29520, loading the first level (I = 2 or 1) moves its old data to
  the second level. In the Am29521 it only overwrites the first level, and
  data reaches the second level only through the 4-level shift (I = 0).
  I = 0 is A1 → A2 → B1 → B2 in both.
- **Output select coding.** There is no S1-S0 table. Figure 3 (A/D buffer
  timing) shifts samples 1-4 in with I = 0, so sample 1 ends in B2 and
  sample 4 in A1. It then reads them back as S0,S1 = 00, 10, 01, 11, giving
  samples 1, 2, 3, 4. With the S0 bit written first, S1 S0 = 00 is B2,
  01 B1, 10 A2 and 11 A1. Listed in
  [../../docs/open-issues.md](../../docs/open-issues.md).

All storage is edge triggered, so there is no `_CLK` part.
- **Output select coding: confirmed.** The second-source CY29FCT520T
  (Cypress 1995 High-Performance Data Book, "function, pinout, and drive compatible with ... AM29520") prints the
  output selection table: S1 S0 = 11 A1, 10 A2, 01 B1, 00 B2. It also gives
  I = 1 as the two-level B pipeline and I = 2 as the A pipeline, as here.

## Test results

- `make`: lint, the selftest (Figure 3 and each instruction), then 50000
  random lines against the model: 0 mismatches.
- `make synth` (ECP5): 43 LUT4, 32 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
