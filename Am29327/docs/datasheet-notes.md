# Am29327 replica: datasheet notes and decisions

Source: `Am29C327_1988-databook.pdf` (AMD 1988 data book, pp. 4-133..4-181,
"Advance Information"). It covers pins, the mode register, the eight input
modes, pipelining (Figures 2-8), Tables 1-6 (operations, sign changes,
multiplexer codes, instruction words, flags) and Appendices A-B (formats,
rounding). The sheet leaves many points open; the readings taken are below
and listed in `docs/open-issues.md`.

Second reference: the **Am29027** data sheet (1990 AMD 29K Family Data Book,
pp. 1-111..1-183, bitsavers `components/amd/Am29000/`). The Am29027 is
the 29K-bus version of this ALU: the same base operation codes, the same
flag table (its Table 11 matches Table 6 row for row), and its Appendix C
still names the "Am29C327". It spells out several things this sheet leaves
open; where it is used below it is named.

## Files

The blocks follow Figure 1. The ALU follows Figures 2-3 (multiply, add,
renormalize/round, with the pipeline registers between them).

| File | Block |
|---|---|
| `rtl/am29327.v` | Top: pins and wiring |
| `rtl/am29327_operand_router.v` | R-temp/S-temp registers and the input-mode demultiplexer |
| `rtl/am29327_operand_register.v` | R register and S register (65 bits, ENR/ENS, S/DR/S/DS) |
| `rtl/am29327_register_file.v` | RF0-RF7 (65 bits, ENRF, RFSEL) |
| `rtl/am29327_mode_register.v` | Mode register M0-M20 |
| `rtl/am29327_operand_mux.v` | P, Q and T input multiplexers with the constants (Table 3) |
| `rtl/am29327_instruction_register.v` | Instruction register (ENI) |
| `rtl/am29327_alu.v` | Floating-point and integer ALU; pipeline registers AB and BC |
| `rtl/am29327_unpack.v` | Operand decode and normalization (IEEE, DEC D/G, IBM) |
| `rtl/am29327_multiplier.v` | 64 x 64 multiplier (significands and integers) |
| `rtl/am29327_operation.v` | Sign-change blocks and core operations, special operands |
| `rtl/am29327_adder.v` | Aligning adder (P + T, compare, fused multiply-accumulate) |
| `rtl/am29327_int_round.v` | Rounding to an integer (convert, scale, round to integral) |
| `rtl/am29327_int_unit.v` | Integer operations |
| `rtl/am29327_renormalize.v` | Renormalize/round into the destination format |
| `rtl/am29327_result.v` | Output sign change and the flag organization (Table 6) |
| `rtl/am29327_f_register.v` | F register (ENF, M17 feedthrough) |
| `rtl/am29327_status_register.v` | Status register (M18 feedthrough) |
| `rtl/am29327_output_mux.v` | FSEL output multiplexer |
| `rtl/am29327_ms_comparator.v` | Output enables and master/slave comparator |
| `tb/tb_am29327.v` | Pin-level test, both clock edges |
| `tb/tb_am29327_alu.v` | The ALU alone, one operation per line |
| `tools/am29327_model.py` | Model (exact rational arithmetic) |

`make` runs lint, the ALU test and the pin-level test. `make synth`
synthesizes for `FPGA ?= ecp5` and writes a timestamped log. All storage is
edge-triggered (the temporary registers of the single-cycle input modes
on the falling edge), so there is no _CLK part.

## Pins

F0-F31 are `F_out`, `F_oe` and `F_in` (the value on the pins, for the
comparator). The flags are `FL_out`/`FL_oe`/`FL_in` = {SIGN, FLAG6 ..
FLAG1}. `SDR`, `SDS`, `SDF` are S/DR, S/DS, S/DF (HIGH: single precision).
`SLAVE` LOW selects slave mode.

## Decisions

- **Operand layout.** A single-precision operand is the most-significant
  word of its 64-bit register; the 32-bit input modes load both halves
  when the word is held on the bus for the whole cycle, as the data book
  asks. A single-precision result is written to both halves of F, so FSEL
  gives it either way. Integer operands are sign-extended from their own
  precision.
- **Constants** are double precision in the primary format (integer forms
  for integer instructions); pi is rounded to nearest.
- **ALU arithmetic.**
  - Each result is formed exactly and rounded once: P + T, compare (P - T),
    P x Q and (P x Q) + T (fused). The adder keeps two guard bits and a
    sticky bit below the larger operand's 112-bit window.
  - IEEE: gradual underflow judged after rounding; sudden underflow (M7);
    traps (M6) wrap the exponent by 192/1536 (masked to the field) and
    disable saturation; saturation (M4) or a rounding mode toward zero
    gives the largest number on overflow. Signalling NANs have the
    fraction MSB LOW.
  - DEC: reserved operands propagate (canonical 8000... if the precision
    changes); overflow gives a reserved operand with R set unless
    saturating; underflow gives 0 with U and X.
  - IBM: hexadecimal normalization; overflow wraps the exponent (V) unless
    saturating; underflow gives true zero unless M9 (exponent wrapped);
    an exact zero sum keeps the larger exponent with M8. The Am29027 lists
    the "certain operations": its BS (= M8) applies to F' = P' + T' and
    COMPARE; its BU (= M9) to F' = P' + T', P' x Q', COMPARE, (P' x Q') + T',
    the two format conversions and scale to floating-point. The replica
    still applies M9 to every IBM result; the only other operations that
    can underflow are MOVE-like ones (P, max/min, round to integral) on an
    unnormalized IBM input, and the Am29027 reports no U for them.
  - NAN or reserved inputs: the first of P, Q, T the operation uses is
    passed (NAN made quiet, precision converted), with R; I if any is a
    signalling NAN. Invalid operations give the default quiet NAN with I
    and R. Projective mode (M5 LOW) makes inf + inf invalid.
  - Reciprocal seed: 0.75 x 2^-e for |P| in [2^e, 2^(e+1)), within 1/3 of
    1/P, so Newton-Raphson needs the data book's 5 (SP) or 6 (DP)
    iterations. The Am29027 says only that the seed "comprises an accurate
    sign, a fully-accurate exponent and a mantissa that is accurate to only
    one place".
  - Round to integral rounds to an integer by RM, then to the output
    precision.
- **Integer operations.** Shifts, from the Am29027: "A two's-complement
  shift length in the range -64 to +63 (double-precision) or -32 to +31
  (single-precision) is extracted from the LSBs of the operand Q. The
  operand P is logically right-shifted by the number of places specified
  by the shift length. A negative shift length therefore produces a
  left-shift." Arithmetic right shifts replicate the MSB; left shifts fill
  with 0s (V for the arithmetic shift when the value changes). The funnel
  shift forms "the arrangement P-T-P, with the 32-bit or 64-bit result
  field initially aligned with the T-operand", shifted right the same way. Multiply: M11 signed,
  M12 shifts the product left one, M13 takes the rounded (RM) upper half;
  V when the result does not fit. Add carry C is the carry out of the n-bit
  sum of the (complemented) terms.
- **Sign changes and flags** follow Tables 2-1 to 2-4 and Table 6; the
  output sign change leaves reserved operands and non-IEEE zeros alone.
  W (max/min) is set when T's side is chosen; the Am29027 confirms "A logic
  High indicates that operand T is reported as the result, a logic Low
  operand P".
- **Pipelining.** Register AB holds a pipelined multiply-accumulate after
  its multiply; it adds T from the next cycle (with its own TSEL), as in
  Figure 2. Register BC holds every other result before rounding (and the
  multiply-accumulate sum in double-pipelined mode). A non-MAC instruction
  right after a pipelined MAC finds the adder taken and is replaced by the
  MAC result, which is what the data book's rule forbids. ENF, ENRF, RFSEL
  and FSEL act in the cycle the result reaches F; S/DF travels with the
  instruction.
- **Mode register** loads the R bus at the rising edge that ends the cycle
  in which LOAD MODE REGISTER is in the instruction register. The test
  doesn't store results of instructions that straddle a mode change (the
  data book's NO-OP rule).
- **Master/slave.** Each output group with its enable (OEF, OES) LOW is
  compared with the value on its pins; MSERR is combinational.
- **Power-up.** Nothing is initialized; the test loads the mode
  (flow-through first), R, S and RF0-RF7 before checking.

## Testing

- **selftest:** format examples (IEEE, DEC F/D/G, IBM), round trips in
  every format, 3000 IEEE double adds, subtracts, multiplies,
  double-to-single conversions and single multiplies against the host, and
  fused multiply-accumulates against exact arithmetic; underflow, traps,
  saturation, NANs, infinities, the six rounding modes, compare/max/min/
  limit, alternate-format conversions, the reciprocal seed and integer ops.
- **alu** (ALU alone, flow-through): random instructions (Table 4
  sign-change rows for the fixed fields), every mode-register setting,
  mixed precisions, special values, integer limits, IBM zeros with
  exponents and near-cancelling operands.
- **top** (pin level): the eight input modes, the three pipeline modes
  with MAC chains, mode changes, feedthrough, the register file, FSEL,
  output enables and master/slave checking with forced pin values.
- **Results:** 100,000 ALU operations and 50,000 pin-level cycles,
  0 mismatches, seeds 1 and 7; every flag of Table 6 occurs for each
  operation and format.
- **Mutation pass:** 42 mutations, 41 caught. The survivor makes the
  falling-edge temporary registers load in double-cycle modes too, where
  they are never read, so it is equivalent. Two others first survived; the
  generator now adds integer-limit operands (-2^31) and IBM zeros with
  exponents (M8), and they are caught.
- **Synthesis** (ECP5, yosys, about 5 minutes): 30090 LUT4, 1424 CCU2C,
  7292 PFUMX, 3057 L6MUX21, 19 MULT18X18D, 1684 FF, no latches.
