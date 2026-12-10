# Am29203 replica: datasheet notes and decisions

Source: `Am29203_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-336..5-354; BIP85 PDF pp. 565-583). Tables 4
and 5 were read from 200-500 dpi page images, because the text layer
garbles them.

The Am29203 is an Am2903A with additions, and the block diagram is the
Am2903's. This replica started as a copy of `../Am2903` (RTL, model and
testbenches). Everything in `../Am2903/docs/datasheet-notes.md` applies here
unless this file says otherwise. The RTL and the model were then extended
separately from the Am29203 tables.

## Files

One module per block of the block diagram (as for the Am2903).

| File | Contents |
|---|---|
| `rtl/am29203.v` | Top: wires the blocks of the block diagram, pins |
| `rtl/am29203_alu.v` | ALU |
| `rtl/am29203_alu_shifter.v` | ALU shifter (Tables 3 and 4) |
| `rtl/am29203_flags.v` | Flag outputs (Table 5) |
| `rtl/am29203_pla.v` | Instruction PLA |
| `rtl/am29203_q_register.v` | Q register |
| `rtl/am29203_q_shifter.v` | Q shifter |
| `rtl/am29203_r_mux.v` | R multiplexer (Table 1) and the DA port |
| `rtl/am29203_ram.v` | 16-word x 4-bit two-port register stack |
| `rtl/am29203_s_mux.v` | S multiplexer (Table 1) and the DB port |
| `rtl/am29203_sign_compare.v` | Sign compare flip-flop (Figure B) |
| `rtl/am29203_zero.v` | Zero detect and the Z pin (Table 5) |
| `tb/tb_am29203.v` | One slice, with its position taken from the stimulus |
| `tb/tb_am29203_cascade.v` | 16-bit array: LSS, IS, IS, MSS |
| `tools/am29203_model.py` | Model built from the tables as data, plus microprogram checks |

## What the Am29203 adds

1. **Seven more special functions.** These are the codes the Am2903 calls
   "not valid" (Table 4):
   - 1: BCD to binary;
   - 1 with I4 HIGH: multiprecision BCD to binary;
   - 3: decrement by one or two;
   - 7: BCD divide by two;
   - 9: binary to BCD;
   - 9 with I4 HIGH: multiprecision binary to BCD;
   - B: BCD add;
   - D: BCD subtract R - S;
   - F: BCD subtract S - R.

   All sixteen codes are now valid, and every special function writes the
   RAM (WRITE LOW).
2. **DA is bidirectional.** With EA LOW the RAM A port drives the DA pins
   (`DA_out`, `DA_oe`), as OEB does for DB.
3. **Z is HIGH while OEY is HIGH,** "allowing zero detection on less than
   the full word".
4. **IEN no longer gates WRITE.** IEN HIGH blocks the RAM write inside the
   chip, and holds Q and the sign compare flip-flop. The WRITE pin follows
   the instruction only.

## Decisions and readings

1. **Special functions with I4 HIGH.** Table 2 marks I4..I0 = 10000 as
   "Special Functions", and Table 4 defines it only for codes 1 and 9
   (multiprecision). For the other I8..I5 codes the replica treats 10000 as
   the ordinary Table 2 row I4..I1 = 8 (F = LOW), as on the Am2903.
2. **Note 9 (BCD add decimal generate) misprint.** The note is printed as
   G' = G3'(G0'+G1'+P2')(G0'+G1')(P1'+G2')(P3'+P1'P2'G0'). Read literally,
   3 + 3 generates a decimal carry and 5 + 5 does not. With the third factor
   read as (G0' + G2'), the carry is right for all 200 digit pairs and carry
   inputs, so the replica uses that. Note 8 (decimal propagate) is used as
   printed. Cn+4 for BCD add is the decimal G v P·Cn, and both the G and P
   pins show the decimal G and P on every slice (Table 5, "On all slices").
3. **BCD add and subtract digits.** Table 4 gives only "BCD" (Note 6:
   results undefined for non-BCD operands). The replica's digit result is:
   - add: the binary R + S + Cn, plus 6 when the decimal carry is set;
   - subtract: the binary R + ~S + Cn (or ~R + S + Cn), less 6 when it does
     not carry (a borrow).

   Gi/Pi, Cn+4 and OVR for the subtracts are the binary ones Table 5 lists;
   the binary carry of R + ~S + Cn is also the decimal no-borrow. With
   non-BCD operands the replica gives these formulas' results, which the
   chip need not match.
4. **Notes 4 and 5 use S only.** F = S (less 3 if 8 or more), or F = S
   (plus 3 if 5 or more). Cn does not enter F. Gi = 0 and Pi = Si as Table 5
   lists, so Cn+4 = P·Cn.
5. **Decrement (special 3), Notes 6 and 7.** The LSS adds 1110 and the
   other slices add 1111, so the array computes S - 2 + Cn.
6. **SIO3 = "0" for BCD add and subtract** (Table 4, both columns). Read as
   driven LOW on every slice, whereas Table 4 writes high impedance as "Z".
7. **Special 1 with I4 HIGH** holds Q but still drives Q0 on QIO0, as
   Table 4 prints. Special 9 with I4 HIGH holds Q and releases both QIO pins.
8. **Parity with SIO3 not driven.** Specials 3 and 7 put Parity = SIO3 ⊻
   F3..F0 on SIO0 while SIO3 is high impedance. The replica reads the SIO3
   pin anyway, as the parity definition says.
9. **Z while OEY is HIGH.** Read as Z released in every function, including
   the special functions that use Z to pass a bit between slices. Table 5
   heads the Z column "(OEY = L)".

## Verification

- `make top`: 50,000 random single-slice cycles, then every I at every slice
  position (12,288 cycles), against the model.
- `make cascade`: 50,000 cycles of a 16-bit array. Random cycles are mixed
  with the Am2903 microprograms (multiply, divide, normalize, increment,
  sign/magnitude) and the new ones:
  - BCD add and subtract;
  - BCD to binary (one shift, then 15 x special 1);
  - binary to BCD (16 x special 9);
  - BCD divide by two (shift, then special 7).
- Model `selftest`: the binary rows of Tables 2/4 against Table 5's Gi/Pi;
  all BCD digit pairs; then the programs above on 300 random operands each,
  checked against decimal arithmetic. The conversion algorithms working is
  the check on the Note 4 and Note 5 readings.
- Mutation pass (scratch copy): 19 mutations of the new logic, all caught.
- `make synth` (ECP5): no latches; 401 LUT4, 2 DPR16X4, 5 FFs.
