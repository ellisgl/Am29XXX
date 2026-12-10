# Am2909 replica: datasheet notes and decisions

Source: `Am2909A-2911A_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor
Logic and Interface databook, pp. 5-93..5-108; one sheet for both chips).
Figures 2 and 3 were read from the page image (page 8 of the PDF).

## Files

| File | Contents |
|---|---|
| `rtl/am2909.v` | Top: wires the blocks of the block diagram (also used by the Am2911) |
| `rtl/am2909_address_reg.v` | Address register / holding register |
| `rtl/am2909_file.v` | 4 x 4 file (the stack) |
| `rtl/am2909_incrementer.v` | Incrementer |
| `rtl/am2909_mux.v` | Multiplexer |
| `rtl/am2909_output.v` | Output gating |
| `rtl/am2909_stack_pointer.v` | Stack pointer |
| `rtl/am2909_upc.v` | Microprogram counter register |
| `tb/tb_am2909.v` | `NS` slices with a ripple carry: 1 for one slice, 3 for the 12-bit sequencer |
| `tools/am2909_model.py` | Independent model; its selftest replays every row of Figure 3 |

The Am2911 (`../Am2911`) reuses `rtl/am2909.v` and this model.

`make` runs lint, the one-slice test and the three-slice cascade.
`make synth` writes a timestamped log.

## Pins

| Pin | Port | Notes |
|---|---|---|
| S1, S0 | `S[1:0]` | 0 uPC, 1 AR, 2 STK0, 3 D (Figure 2) |
| FE, PUP | `FE_n`, `PUP` | FE LOW enables the stack. PUP HIGH pushes, LOW pops |
| RE | `RE_n` | LOW loads AR from R on the clock |
| ORi | `ORI[3:0]` | Renamed because `or` is a Verilog keyword |
| ZERO | `ZERO_n` | LOW forces Y to 0. It overrides ORi |
| OE | `OE_n` | `Y_oe = ~OE_n`. `Y` always carries the internal value |
| Cn, Cn+4 | `CN`, `CN4` | Incrementer carry-in and carry-out |

## Behaviour

- **Y.** Y = (selected source | ORi), or 0 while ZERO is LOW (Figure 2,
  output control).
- **uPC and CN4.** On each rising edge, uPC ← Y + Cn. Holding Cn LOW repeats
  the same microinstruction. CN4 = Cn AND (Y = 1111).
- **Internal Y.** The incrementer and the stack use the internal Y, so OE
  only turns the pins off.
- **Stack.** The stack pointer points at the last word written, STK0.
  - A push increments the pointer and writes the current **uPC** (J in
    Figure 3, not Y).
  - A pop decrements the pointer.
  - The 4-word file is circular. Figure 3 shows a pop moving Ra round to
    STK3, and a fifth push overwrites the oldest word. There is no overflow
    flag.
- **Pop or push in a cycle that reads the stack.** Y shows the STK0 *before*
  the change, e.g. RTS = S 10, FE LOW, PUP LOW gives Y = Ra.
- **Timing.** Everything is on the rising edge, as on the original (it has
  edge-triggered registers, so nothing changes from the datasheet). There is
  no reset, because the chip has none.

## Verification

- **Model selftest.** Replays all 12 rows of Figure 3, with each X tried at
  both values, plus the output-control table.
- **Simulation.** Compared each cycle with the model, with 0 mismatches:
  - one slice, 50,000 random cycles
  - three-slice 12-bit cascade, 50,000 random cycles
- **Planted bugs.** Five were planted and all were caught:
  - push writes Y
  - ZERO applied below the OR inputs
  - CN4 ignores Cn
  - pop increments
  - push-cycle stack read from SP+1
- **Cross-check with [dparnell/Centurion](https://github.com/dparnell/Centurion).**
  It is field-tested Verilog from a working Centurion CPU6 reproduction.
  - Differential simulation against its `Am2909.v` and `Am2911.v` gave
    0 mismatches on Y and Cn+4 over 200,000 random cycles each.
  - One combination was excluded. When S selects the stack (S = 10) during a
    push, Centurion puts the word at SP+1 on Y, which is the slot about to be
    overwritten. Figure 3 row "H L L H" shows Y = Ra, the current STK0. This
    replica follows the datasheet. Centurion's microcode presumably never
    uses that combination.
- **Synthesis (ECP5, yosys).** 40 LUT4, 12 FF, 1 DPR16X4, no latches.
