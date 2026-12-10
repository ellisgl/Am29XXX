# Am2911 replica: datasheet notes and decisions

Source: `Am2909A-2911A_1985-databook.pdf`, the same sheet as the Am2909
(AMD 1985 Bipolar Microprocessor Logic and Interface databook,
pp. 5-93..5-108).

> "The Am2911A is an identical circuit to the Am2909A, except the four OR
> inputs are removed and the D and R inputs are tied together. The Am2911A
> is in a 20-pin, 0.3" centers package."

So `rtl/am2911.v` is `../Am2909/rtl/am2909.v` wired that way:
- `R` is tied to `D`, so `RE_n` LOW loads the address register from D. That
  is what makes N-way branches to any word possible.
- `ORI` is tied to 0.

Everything else, including behaviour, decisions and pin conventions, is in
`../Am2909/docs/datasheet-notes.md`.

## Files

| File | Contents |
|---|---|
| `rtl/am2911.v` | Wrapper around `am2909` (`u_core`) |
| `tb/tb_am2911.v` | One slice; same stimulus and trace formats as the Am2909 test |
| `tools/am2911_model.py` | Runs `../Am2909/tools/am2909_model.py` in its Am2911 mode (OR = 0, R = D) |

The Makefile builds with `../Am2909/rtl/am2909*.v` (the Am2909 top and its
block modules). To reuse the Am2911, include those files and `rtl/am2911.v`.

## Verification

- **Simulation.** One slice, 50,000 random cycles against the model,
  0 mismatches.
- **Cross-check with Centurion.** Differential simulation against
  [dparnell/Centurion](https://github.com/dparnell/Centurion)'s `Am2911.v`
  gave 0 mismatches on Y and Cn+4 over 200,000 random cycles. As for the
  Am2909, it excluded the one combination where Centurion departs from
  Figure 3 (stack selected during a push).
- **Synthesis (ECP5, yosys).** 47 LUT4, 12 FF, 1 DPR16X4, no latches.
