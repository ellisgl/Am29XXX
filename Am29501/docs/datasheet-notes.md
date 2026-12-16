# Am29501: datasheet readings

Source: `Am29501_1985-databook.pdf` (BIP85 7-3 to 7-14), with a text layer.
The Control Input Function Tables define the chip almost completely. The
detailed block diagram (Figure 1) is too rough a scan to read.

- **R and S operand sources.** Table 10 (R) lists the six registers, SEIN
  bussed to all bits and zero. Table 11 (S) lists the registers, MSP (MI)
  and LSP (MIO). The pin description agrees ("SEIN generates an 8-bit sign
  extension R-operand"; "SEOUT is the most significant bit of the
  S-operand"). The detailed description says the opposite ("Operand R can
  be ... MI or MIO; Operand S can be ... zero or SEIN"). The replica follows
  the tables and pins, two sources out of three. The 1986 Am29500 Family
  Handbook's FFT microcode confirms it: R.MOVE leaves S unused, and its
  MAKE.ONE step is "MOVE.CC,ZERO,A1 ; 0 +CRY= 1" (ZERO as the R operand);
  code 6 is both SIGN.EXT and MSP, code 7 both ZERO and LSP, and MSP is
  only used as S. Its ALU, carry-mode and logic codes match the replica.
- **Glyphs.** In the scan, "01 (010)" is DI (the DIO port) and "Aa"/"Ba"
  are A3/B3. The B2 and B3 tables are headed I16-I15 and I18-I17.
- **True borrow.** "The Am29501 uses the input carry as a true borrow
  during subtraction ... the input carry is programmed to be LOW for both
  addition and subtraction." For slices to cascade COUT to CIN, COUT must
  then be a borrow out in the subtractions (R-S-CIN and S-R-CIN). The
  replica does this. For an Am2902A, P and G are given in the same sense:
  a block generates a borrow, or passes the incoming borrow on. Table 9
  says only "Carry, P, G". This reading is listed in
  [../../docs/open-issues.md](../../docs/open-issues.md). The handbook's FFT board
  cascades four Am29501s through an Am2902 and forces the imaginary ALU's
  Cn+y LOW in single precision while running subtracts on it, which fits
  this reading.
- **Carry modes.** Carry inhibit gives COUT LOW with P and G inactive;
  forced carry gives COUT HIGH with G active and P normal. Logic operations
  leave the carries inactive. The replica's OVR is 0 for logic operations,
  and the carry-in XOR carry-out of the MSB for the arithmetic operations
  in every mode.
- **The MIO loop.** MIO can output the ALU while the S operand reads MIO.
  On the chip that is a combinational loop, and the datasheet does not
  forbid it. The replica's S operand reads the MIO pins (`MIO_in`) in that
  case. The random stimulus includes it, so the model uses the same rule.
  Otherwise a port's internal value is what the chip drives when it drives
  it, and the pins when it does not.
- **ZERO** is open collector, HIGH when the ALU result is all LOW. It is a
  plain output here, and it covers logic results too.

All storage is edge triggered on CP, so there is no `_CLK` part.

## Test results

- `make`: lint and the selftest (every ALU operation and mode against
  integer arithmetic, a 16-bit cascade through COUT and through P/G, and the
  register ring), then 50000 random microwords against the model: 0
  mismatches.
- `make synth` (ECP5): 555 LUT4, 5 CCU2C and 48 flip-flops.
- `make logisim`: 3000 cycles (6000 vector rows), 0 failures.
