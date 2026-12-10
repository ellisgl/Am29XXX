# Am2902A datasheet notes and design decisions

## Sources

| Short name | Document | File |
|---|---|---|
| **DS** | Am2902A datasheet, AMD 1985 Bipolar Microprocessor Logic and Interface databook, pp. 5-19 to 5-24. | `Am2902A_1985-databook.pdf` |

## Decisions

### 1. Pin polarities and names

- **DS p5-21** truth table: the G and P inputs and outputs are active LOW
  (they connect directly to the Am2901's active-LOW G and P outputs); Cn and
  Cn+x, Cn+y, Cn+z are active HIGH. The p5-19 equations are written in
  active-HIGH terms.
- **Replica**: ports carry pin levels. Inputs `Gi_n[3:0]`, `Pi_n[3:0]`
  (index = slice), `CN`; outputs `CNX`, `CNY`, `CNZ`, `G_n`, `P_n`.
- DS p5-19 also says the part works with active-LOW operand ALUs "by
  reinterpreting the carry functions"; the logic is the same, so the replica
  needs nothing extra.

### 2. Two descriptions, checked against each other

The RTL implements the p5-19 equations; `tools/am2902_model.py` is the
p5-21 truth table transcribed row by row. The model's selftest confirms the
table is complete and consistent (every input matches at least one row per
output, and all matching rows agree) and equal to the equations for all
512 inputs. `tb/tb_am2902.v` then checks the RTL against the table for all
512 inputs.

### 3. Look-ahead equals ripple carry, in every Am2901 function

Every row of the Am2901's Figure 9 satisfies Cn+4 = G + P.Cn on the slice's
own P and G outputs, including the logic functions. So four Am2901s with an
Am2902 give exactly the same results and flags (including the top slice's
Cn+4 and OVR) as the same slices with ripple carry. The model's selftest
checks this for all eight functions, and it also confirms the reading of
the Am2901's Figure 9 EXNOR row (Am2901/docs/datasheet-notes.md, decision 2).

## Verification

- `make unit`: model selftest; all 512 input combinations against the truth
  table.
- `make lookahead`: 50,000 random cycles of four Am2901 slices with Am2902
  carries (wired as the DS application), against the Am2901 and Am2902
  models. Uses `../Am2901/rtl` and `../Am2901/tools`.
- Removing one term from CNY makes both tests fail.
- Not covered: two-level look-ahead (Am2902 driving Am2902), and timing.
