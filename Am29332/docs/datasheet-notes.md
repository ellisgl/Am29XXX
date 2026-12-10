# Am29332 replica: datasheet notes and decisions

Sources:
- `Am29332_1988-databook.pdf` (AMD 1988 data book, pp. 3-36..3-73): pins,
  Figure 1 (detailed block diagram, read from the page image), status
  register, master/slave mode, parity.
- `Am29332_1987-instruction-manual.pdf` (AMD Am29332 Instruction Manual,
  1987, from bitsavers; added to `docs/` for this part). It defines every
  instruction, with worked examples, and has Appendix A (BCD arithmetic) and
  Appendix B (multiply and divide). The data book alone isn't enough to
  build the chip.

## Files

One module per block of Figure 1.

| File | Block |
|---|---|
| `rtl/am29332.v` | Top: pins, drivers, wiring; Y source for SETBIT/RSTBIT-STAT |
| `rtl/am29332_instr_decode.v` | Instruction decode (opcode, byte width, format 2 P/W sources) |
| `rtl/am29332_parity_checker.v` | Parity checker (DA/PA, DB/PB, PERR) |
| `rtl/am29332_macro_mux.v` | Mux: MCin/MLINK or status C/L, by M/m |
| `rtl/am29332_width_mux.v` | Width mux (W pins or STATUS<12:8>) |
| `rtl/am29332_pos_mux.v` | Pos mux (P pins or STATUS<5:0>) |
| `rtl/am29332_mask_generator.v` | Mask generator |
| `rtl/am29332_funnel_shifter.v` | Funnel shifter (64 to 32 bits) |
| `rtl/am29332_alu.v` | ALU and priority encoder (all instructions) |
| `rtl/am29332_updown_shifter.v` | Up/down shifter and the byte merge |
| `rtl/am29332_q_shifter.v`, `rtl/am29332_q_register.v` | Q shifter, Q register |
| `rtl/am29332_status_next.v` | Mux into the status register |
| `rtl/am29332_status_register.v` | Status register and its read view |
| `rtl/am29332_status_mux.v` | Status mux (C, Z, N, V, L pins; RS) |
| `rtl/am29332_parity_gen.v` | Parity generation (PY) |
| `rtl/am29332_ms_comparator.v` | Master/slave comparator (MSERR) |
| `tb/tb_am29332.v` | One chip, pin by pin |
| `tb/tb_am29332_cascade.v` | Master/slave pair |
| `tools/am29332_model.py` | Model |

The "MUX" that feeds the ALU's S input in Figure 1 (B, Q or status) is not
a separate module: the byte merge in the up/down shifter selects the
unselected-byte source, and the ALU takes B, Q and the status directly.

`make` runs lint, the single-chip test and the master/slave test.
`make synth` synthesizes for `FPGA ?= ecp5` and writes a timestamped log.
The chip is fully clocked (Q and status registers on CP), so there is no
_CLK part.

## Pins

Bidirectional pins are split into `_in` (the pin as seen), `_out`, `_oe`:
Y, PY (shares `Y_oe`), the flags (`FLAGS_*`, bus order {L, V, N, Z, C})
and PERR. `MM` is M/m, `OEY_n` is OE-Y.

## Decisions

- **Instruction format.** I6-I0 is the opcode. For format 1 (00-5F), I8-I7
  give the byte width: 00 = 4 bytes, 01 = 1, 10 = 2, 11 = 3. For format 2
  (60-7F), I8 HIGH takes the position from STATUS<5:0> and I7 HIGH takes the
  width from STATUS<12:8>. Width 0 means 32. The position is 6-bit signed
  (-32..31).
- **Status register.** 0-5 PR, 6-7 storable, 8-12 WR,
  13 = (BOROW ? C : /C) + Z, 14 = N xor V, 15 = (N xor V) + Z, 16 C, 17 N,
  18 V, 19 Z, 20 L, 21 M, 22 S, 23 = 0, 24-31 nibble carries/borrows.
  Bits 13-15 and 23 are read-only and computed when read, with the BOROW
  pin as it is then. Flags not in an instruction's "Status Generated" keep
  their values.
- **Byte-aligned instructions.** Z is over the selected bytes, N is the
  selected sign bit. Unselected Y bytes come from the source operand
  (single-operand) or B (two-operand). Exceptions: LOADQ takes them from Q,
  LDSTAT from the status, ZERO-EXT gives zeros, SIGN-EXT gives the sign.
- **Arithmetic.** C is the plain carry for ADD and ADDC. For the subtract
  class, NEG, INCR and DECR it is the carry xor BOROW. V is the carry into
  the MSB xor the carry out of it.
- **Nibble carries and borrows.** The add class (ADD, ADDC, INCR) loads the
  decimal carries of Appendix A. With a+b the digit sum and c the binary
  carry in, a nibble's carry is (a+b+c > 9), or (a+b = 9, no c, and the
  nibble below carried). The subtract class (SUB*, NEG, DECR) loads the
  complements of the binary carries between nibbles. Both are formed over
  all 32 bits, whatever the byte width.
- **BCD correction.** SUM-CORR adds 6 to each nibble whose carry is set.
  DIFF-CORR subtracts 6. C comes from the most significant selected
  nibble's carry (for DIFF-CORR, inverted and xor BOROW). V is that carry
  xor the one below it.
- **Multiply** (Appendix B). The ALU is w+2 bits wide, with modified Booth
  steps on Q1, Q0 and M. Y is the result shifted down 2, Q shifts down 2
  with the result's two low bits filling in, and M takes the old Q1.
  UMULLAST adds A when M is set.
- **Divide** (Appendix B, chapter 2). The quotient bit of UDIVSTEP and
  UDIVLAST is the complement of the sign of the (w+1)-bit partial remainder:
  /(S xor M xor C), with S and M as they were at the start of the step. With
  this reading the Appendix B example (75h / 02h) gives every intermediate
  Y and the quotient 3Ah exactly. UDIVLAST's N says whether REMCORR is
  needed. Signed divide follows Table 11-2 (SDIVFIRST, SDIVSTEP,
  SDIVLAST1, then SDIVLAST2, QUOCORR and REMCORR unless Z).
- **MP divide steps.** MPDIVSTEP1 and MPDIVSTEP2 always work on 32 bits.
  MPSDIVSTEP3 and MPUDIVSTP3 use the byte width and set Q bit 0.
- **Field instructions.** The mask is bits p .. p+w-1, clipped at bit 31.
  Aligned forms use P4-P0. Non-aligned forms shift A up by p (p >= 0) or
  rotate it right by |p| with the mask at bit 0 (p < 0). EXTF-AB and EXTF-BA
  take the low w bits of the 64-bit {hi, lo} rotated left by p mod 64.
  Z = (Y and mask) = 0, N = Y31. The manual's examples are in the selftest.
- **PRIOR** puts its result in Y (upper bytes 0) and STATUS<7:0>.
- **Flag pins.** With RS LOW, each of C, Z, N, V and L shows the value the
  instruction gives it, if the instruction changes that flag. Otherwise,
  with RS HIGH, or under HOLD, the pin shows the register.
- **HOLD** stops the Q and status registers. Y is still computed and driven.
- **Master/slave.** In slave mode nothing is driven. MSERR is combinational
  and compares Y and PY (only while OE-Y is LOW), the flags and PERR with
  the pins. Parity is even per byte.
- **Undefined opcodes** (1E, 1F, 4C, 4D) are not tested. The RTL passes B
  and changes nothing.

## Testing

- `selftest` covers:
  - the Appendix A BCD examples;
  - the Appendix B multiply (65h x 48h) and divide (75h / 02h) traces;
  - the field-instruction examples;
  - 400 random signed and unsigned multiplies and divides at every byte
    width, checked against Python arithmetic.
- `gen` mixes random instructions at every width (BCD-like and edge
  operands, HOLD, RS, bad parity, slave mode with a master's values,
  contention) with whole multiply, divide and BCD programs.
- Results (seed 1):
  - single chip: 50,000 cycles, 0 mismatches, all 124 defined opcodes at
    least 256 times;
  - master/slave: 50,000 cycles, 0 mismatches, 1865 slave errors;
  - seed 7: also 0 mismatches.
- **Mutation pass:** 28 mutations, 26 caught. The 2 that survived are
  equivalent: a redundant bound in the priority encoder, and LDSTAT's flag
  pins at 1 or 2 bytes, where the flags can't change.
- **Synthesis** (ECP5, yosys): 5389 LUT4, 310 CCU2C, 1377 PFUMX,
  494 L6MUX21, 60 FF (28 status bits + Q), no latches.
