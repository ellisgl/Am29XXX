# Am29516 / Am29517: datasheet readings

Source: `Am29516-29517_1985-databook.pdf` (BIP85 7-38 to 7-53), with a text
layer. The pin description and the input/output format tables define the
function. The block diagrams are rough scans; they add nothing the text
lacks.

- **Mixed operands.** XM and YM are separate, so unsigned x signed works.
  The exact product of two 17-bit values (each extended by its mode bit)
  always fits in 32 bits, so the replica keeps the low 32 bits.
- **FA LOW** is "a left shifted 31-bit product with the sign bit replicated
  in the LSP". The output format table puts the sign at LSP bit 15 and
  product bits 14-0 below it. The MSP is product bits 30-15.
- **RND** "adds a binary one to the most significant bit of the LSP". With
  FA HIGH that is product bit 15, which rounds the MSP. With FA LOW, LSP bit
  15 is the replicated sign, not a product bit. The replica rounds the MSP
  there too, adding at product bit 14 (the top data bit of the LSP). This is
  a reading; see [../../docs/open-issues.md](../../docs/open-issues.md).
- **The round register** is "entered whenever either input register is
  clocked". On the Am29516 that means two clocks. The replica keeps one
  flip-flop per clock and a pair of toggles that records which clock came
  last, which is synthesisable. The Am29517 loads it when ENX or ENY is LOW.
- **FT** makes the MSP and LSP registers transparent. The replica reads it
  as a bypass: the outputs show the array, and the registers still load on
  their clocks. This is the same reading as the Am29323's feedthrough.
- **The Y port** is both the multiplier input and the LSP output (OEL). A Y
  register load while OEL is LOW takes the LSP from the port.

All storage is edge triggered (the Am29516's four clocks are separate
registers), so there is no `_CLK` part.
- **Rounding with FA LOW: confirmed.** The second-source Cypress 1988 CMOS Data Book, CY7C516/CY7C517 ("pin compatible and functionally equivalent to Am29516/Am29517") says RND adds
  to 2^-15 (P15) with FA HIGH and to 2^-16 (P14) with FA LOW. That is
  unshifted product bit 14 with FA LOW, as the replica does. Its FT text
  ("the MSP and LSP registers are made transparent") does not settle whether
  the registers still load while FT is HIGH.
- **FT, IDT sources (still open).** The IDT7216/7217 sheet (1990 IDT Logic
  Data Book) says "All input registers, as well as LSP and MSP output
  registers, use the same positive edge-triggered D-type flip-flop" and
  lists a "User-controlled option for transparent output register mode".
  That tells us the register is a flip-flop, not a latch, but not what FT
  does to it: a bypass after the flop and a flop forced transparent both
  fit. IDT application note AN-32 (same book, section 7.7) builds an FIR
  lattice filter with the IDT7216 run unclocked ("After a time delay of
  tMUC = 30ns, the results of multiplication appear at the output pins"),
  so FT stays HIGH throughout and the note never changes it.

## Test results

- `make` (Am29516): lint and the selftest (format corners, rounding,
  -1 x -1, feedthrough, Y from the LSP), then 50000 random lines with any
  mix of the four clocks against the model: 0 mismatches.
- `make` (Am29517): 50000 random cycles with random enables, 0 mismatches.
- `make synth` (ECP5, either part): 1 MULT18X18D, 123 LUT4 and 70
  flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows) for each part, 0 failures.
