# Am29325 replica: datasheet notes and decisions

Sources:
- `Am29325_1988-databook.pdf` (AMD 1988 data book, pp. 4-24..4-75): pins,
  Tables 1-5, Figures 1-17, Appendices A-D (IEEE and DEC differences,
  Newton-Raphson division, flag summary).
- `Am29C325_1988-databook.pdf`: the CMOS part, "pin and functionally
  compatible" with the Am29325. The same RTL stands for both.

## Files

The ALU follows the data book's Figure 1 (operation, rounding and
exception stages). The data path follows Figures 2-4.

| File | Block |
|---|---|
| `rtl/am29325.v` | Top: pins and wiring |
| `rtl/am29325_io_mux.v` | I/O modes: falling-edge holding registers, R/S bus assembly |
| `rtl/am29325_r_mux.v` | Register R input mux (I4) |
| `rtl/am29325_input_regs.v` | Registers R and S (ENR, ENS, FT0) |
| `rtl/am29325_s_mux.v` | ALU port S mux (I3) |
| `rtl/am29325_alu.v` | Floating-point ALU (wires the stages) |
| `rtl/am29325_unpack.v` | Operand decode (IEEE or DEC) |
| `rtl/am29325_operation.v` | Operation stage: add/subtract, multiply, conversions, special operands |
| `rtl/am29325_rounding.v` | Rounding stage (Table 5) |
| `rtl/am29325_exception.v` | Exception stage and status flag generator |
| `rtl/am29325_output_regs.v` | Register F and the flag register (ENF, FT1) |
| `rtl/am29325_f_bus.v` | F bus enables (OE, 16-bit mode halves) |
| `tb/tb_am29325.v` | Pin-level test, both clock edges |
| `tools/am29325_model.py` | Model (exact rational arithmetic) |

`make` runs lint and the pin-level test. `make synth` synthesizes for
`FPGA ?= ecp5` and writes a timestamped log. All storage is edge-triggered,
including the falling-edge holding registers. FT0 and FT1 bypass the
registers with muxes, so there are no latches and no _CLK part.

## Pins

F0-F31 are `F_out` with two enables: `F_oe_lo` for F0-F15 and `F_oe_hi`
for F16-F31. The enables differ only in the 16-bit I/O mode. `I[4:0]` is
I4..I0, `IEEE` is IEEE/DEC, `RND` is {RND1, RND0}, `PROJ` is PROJ/AFF,
`S16` is S16/32. The six flags are plain outputs.

## Decisions

- **ALU stages.** The operation stage forms the exact result (sign,
  exponent, a 64-bit normalized mantissa and a sticky bit). The rounding
  stage rounds it to 24 bits, with an unbounded exponent, or to an integer.
  The exception stage applies the range checks and the flags.
- **Add/subtract alignment.** Alignment keeps 27 bits below the smaller
  mantissa plus a sticky bit. For effective subtraction, a set sticky bit
  borrows 1, so the integer part and the "nonzero below" information stay
  exact.
- **IEEE mode.**
  - Denormal inputs are zeros of the same sign.
  - A rounded result with |r| >= 2^128 gives +/-infinity, with OVERFLOW and
    INEXACT, whatever the rounding mode (Appendix A).
  - 0 < |r| < 2^-126, judged after rounding to 24 bits, gives +/-0, with
    UNDERFLOW, INEXACT and ZERO.
  - NAN inputs: the result is the R NAN if R is one, otherwise the S NAN,
    with bit 22 LOW, bit 21 HIGH and sign 0. INVALID is set if any NAN
    input is signalling (bit 22 HIGH, as in Figure 7 and the examples).
  - Invalid operations (Table 4) give 7FA00000.
  - Projective mode makes inf + inf (and inf - (-inf)) invalid.
  - Zero signs follow the "Sign Bit" section, with -0 only for round toward
    -inf.
  - Round to nearest breaks ties to even.
- **DEC mode.** The value is 0.1f x 2^(e-128). e = 0 is zero (sign 0, any
  fraction) or a reserved operand (sign 1).
  - A reserved input is passed through, R's if both are reserved, with only
    NAN set.
  - |r| >= 2^127 gives 80000000 (OVERFLOW, INEXACT, NAN). |r| < 2^-128
    gives 0 (UNDERFLOW, INEXACT, ZERO).
  - Round to nearest breaks ties away from zero.
- **FP-TO-INT** rounds by the mode first, then range-checks: 2^31 - 1 to
  -2^31. Out of range gives 7FA00000 (IEEE) or 80000000 (DEC), with
  INVALID and NAN, and INEXACT LOW. An IEEE NAN input gives that NAN made
  quiet, with INVALID (Table 4 note 2). Infinity gives 7FA00000.
- **IEEE-TO-DEC and DEC-TO-IEEE** ignore IEEE/DEC and the rounding mode.
  The exponent moves by 2, and the special cases follow the "IEEE-TO-DEC
  and DEC-TO-IEEE Operations" section.
- **Data path.**
  - The holding registers take R0-R31 and S0-S31 on every falling CLK edge.
  - 16-bit mode: register R loads {R16-R31, held R0-R15} at the rising edge,
    and S likewise.
  - Single-bus mode: S loads the held S bus, and R the R bus at the rising
    edge.
  - FT0 HIGH reads R and S straight from the buses (the data book requires
    I4 LOW then). I3 HIGH selects register F's stored value (I3 must be LOW
    while FT1 is HIGH).
  - The flag register loads with register F (ENF) and is transparent with
    it (FT1). The 1988 Am29300 Demonstration System Application Note: "If
    the FPP "F" register is made transparent, the status flag register is
    also transparent. If the F register is clocked, so is the status
    register." It does not mention ENF.
- **Power-up.** The registers aren't initialized by the chip; the test
  starts them at zero.

## Testing

- **selftest** covers:
  - the data book's NAN and DEC-reserved examples;
  - the +3.5 and -11.375 format examples;
  - Table 4 cases, signs of zero, and overflow in every rounding mode;
  - the rounding examples of Figures 10-16;
  - 3000 multiplies and adds checked against the host's float32;
  - IEEE <-> DEC round trips.
- **gen** draws:
  - operands: specials, NANs, denormals, reserved operands, integers,
    exponent extremes, short fractions (exact and halfway results), and
    near-cancelling pairs;
  - controls: every control combination the data book allows, the three
    I/O modes with the halves wired in parallel as the data book requires,
    feedthrough, and the register enables;
  - directed lines that put special pairs straight into the ALU.
- **Results:**
  - 50,000 cycles, 0 mismatches (seeds 1 and 7);
  - every flag occurs for each operation where the data book allows it;
  - over 800 exact rounding ties across all modes.
- **Mutation pass:** 30 mutations, 30 caught.
- **Synthesis** (ECP5, yosys): 3620 LUT4, 251 CCU2C, 1224 PFUMX,
  598 L6MUX21, 4 MULT18X18D, 150 FF, no latches.
