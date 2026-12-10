# Am29337 replica: datasheet notes and decisions

Source: `Am29337_1988-databook.pdf` (AMD 1988 data book, pp. 3-104..3-114).
Tables 1 and 2 and Figure 1 were read from a page image (p. 3-109), because
the text layer drops the comparison symbols.

## Files

One module per block of the block diagram.

| File | Contents |
|---|---|
| `rtl/am29337.v` | Top: wires the blocks, pins, and the OOB NAND gate |
| `rtl/am29337_register.v` | Limit register (lower bound, upper bound) |
| `rtl/am29337_comparator.v` | Comparator with carry in (Table 1), signed or unsigned |
| `tb/tb_am29337.v` | One slice against the model |
| `tb/tb_am29337_cascade.v` | Figure 1: 32-bit array of two slices |
| `tools/am29337_model.py` | Model from Tables 1 and 2 |

`make` runs lint, the single-slice test and the cascade test. `make synth`
synthesizes for `FPGA ?= ecp5` and writes a timestamped log. The chip is
fully clocked, so there is no `_CLK` part.

## Decisions and readings

1. **Comparators (Table 1).** COL = L < D, or L ≤ D when CIL is HIGH; COU =
   D < U, or D ≤ U when CIU is HIGH. That is a "less than, with carry in"
   compare: CO = (A < B) or (A = B and CI). Chained from the least
   significant slice, it compares the whole word (Figure 1).
2. **OOB** = NOT(COL AND COU), the NAND gate of the block diagram (Table 2,
   "defined as COL·COU" with an overbar).
3. **SIGNED** makes the slice's 16 bits two's complement. In an array, only
   the most significant slice is set to signed; the others are tied LOW
   (Figure 1).
4. **ENL and ENU are active HIGH.** Their names have no overbar and the block
   diagram shows no inversion bubble. The registers load D on the rising CP
   edge.
5. **Most-significant-first cascading.** The datasheet also says the
   comparison "can start from the most significant slice", with the MS
   slice's carries driving the LS slice. A carry chain only gives a
   whole-word comparison when it runs from the least significant end, so
   the replica does not model this mode specially. Each slice just
   computes Table 1, and the cascade test uses Figure 1's order.

## Verification

- `make top`: 50,000 random lines on one slice, with D near the limits
  (equal, ±1) and random register loads, carries and SIGNED. Outputs before
  the edge and the registers after it are checked against the model.
- `make cascade`: Figure 1, 50,000 lines of 32-bit data (often with equal
  high halves), checked against whole-word signed/unsigned comparisons.
- Model `selftest`: Table 2's region descriptions, and the 32-bit array
  against integer comparisons.
- Mutation pass (scratch copy): 7 mutations (carry use, ≤ / <, sign handling,
  OOB gate, operand order, carry swap, load enable), all caught.
- `make synth` (ECP5): no latches; 52 LUT4, 16 CCU2C, 32 FFs.
