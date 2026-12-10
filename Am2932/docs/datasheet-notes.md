# Am2932 replica: datasheet notes and decisions

Source: `Am2932_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-257..5-267). Table I (instruction set) was
read from the page image (page 5 of the PDF).

## What the Am2932 is

The Am2932 is the 20-pin member of the Am2930 family. It has the same full
adder, PC incrementer, 17 x 4 LIFO stack and auxiliary register R, and the
architecture text is word for word the Am2930's. The differences:

- 16 instructions (I0–I3) instead of 32, none of them conditional.
- No CC, IEN, RE, OE, G, P or EMPTY pins. R changes only under instruction
  control. Only SUSPEND turns the Y outputs off.

Every row of Table I matches an Am2930 instruction with CC LOW, IEN LOW,
RE HIGH and OE LOW:

| Am2932 | | Am2930 | | Am2932 | | Am2930 |
|---|---|---|---|---|---|---|
| 0 PRST | → | 0 PRST | | 8 FR | → | 2 FR |
| 1 PSUS | → | 31 PSUS | | 9 FPR | → | 6 FPR |
| 2 PSHD | → | 12 PSHD | | 10 FPLR | → | 8 FPLR |
| 3 POPS | → | 13 POPS | | 11 JMPR | → | 16 JMPR |
| 4 FPC | → | 1 FPC | | 12 JPPR | → | 21 JPPR |
| 5 JMPD | → | 17 JMPD | | 13 JSBR | → | 22 JSBR |
| 6 PSHP | → | 11 PSHP | | 14 JSPR | → | 27 JSPR |
| 7 RTS | → | 28 RTS | | 15 PLDR | → | 10 PLDR |

So `rtl/am2932.v` is `../Am2930/rtl/am2930.v` behind this opcode map, the
same way the Am2911 reuses the Am2909. Every decision in
`../Am2930/docs/datasheet-notes.md` applies here:
- adder pass-through with Cn inhibited
- the stack limits
- S reads 0 when the stack is empty
- FULL includes "the push that fills it"
- RESET (instruction 0) is the only reset

Table I has no misprints. The two Am2930 misprints are in instructions the
Am2932 does not have.

## Files

| File | Contents |
|---|---|
| `rtl/am2932.v` | Opcode map plus an `am2930` instance (`u_core`) |
| `tb/tb_am2932.v` | `NS` slices: 1, or 4 for 16 bits (CN4 → CN, CI4 → CI) |
| `tools/am2932_model.py` | Table I transcribed on its own, run on the Am2930 model's table-driven engine |

The Makefile builds with `../Am2930/rtl/am2930*.v` (the Am2930 top and its
block modules). To reuse the Am2932, include those files and `rtl/am2932.v`.

## Pins

`CP`, `I[3:0]`, `D[3:0]`, `CN`, `CI` in; `Y[3:0]`, `Y_oe`, `CN4`, `CI4`,
`FULL_n` out. `Y_oe` is LOW only during SUSPEND.

## Verification

- **Model independence.** The model does not use the RTL's opcode map. It
  runs the Am2932's own Table I, so a wrong map entry shows up as a mismatch.
- **Simulation.** Compared each cycle with the model, with 0 mismatches:
  - one slice, 50,000 random cycles
  - four-slice 16-bit cascade, 50,000 random cycles
- **Planted bugs.** Five wrong map entries were planted and all were caught:
  - FPR → FETCH PC + D
  - JPPR → JSB PC + R
  - RTS → POP S
  - LOAD R → FETCH D
  - SUSPEND → conditional HOLD
- **Synthesis (ECP5, yosys).** 70 LUT4, 12 CCU2C, 18 FF, 2 DPR16X4,
  no latches.
- No third-party Am2932 Verilog was found to compare against.
