# Am2901 datasheet notes and design decisions

Where the datasheet is unclear or silent, or where the FPGA replica must
differ from the original, this file records what the replica does and why.

## Sources

| Short name | Document | File |
|---|---|---|
| **DS** | Am2901B/Am2901C datasheet, AMD 1985 Bipolar Microprocessor Logic and Interface databook, pp. 5-1 to 5-18. Primary reference. | `Am2901B-C_1985-databook.pdf` (text layer) |
| DS-S | The same datasheet, standalone scan (chipdb `290x/amd-2901b-c.pdf`). Cleaner images of Figures 3-9. | `Am2901B-C_datasheet.pdf` |
| KS | Ken Shirriff, "Inside the Am2901: AMD's 1970s bit-slice processor", righto.com, April 2020 (die analysis). | https://www.righto.com/2020/04/inside-am2901-amds-1970s-bit-slice.html |

Page and figure numbers below are DS's printed numbers.

## Files

One module per block of the datasheet block diagram.

| File | Contents |
|---|---|
| `rtl/am2901.v` | Top: wires the blocks of the block diagram |
| `rtl/am2901_alu.v` | ALU |
| `rtl/am2901_decode.v` | Microinstruction decode |
| `rtl/am2901_out_sel.v` | Output data selector |
| `rtl/am2901_q_register.v` | Q register |
| `rtl/am2901_q_shift.v` | Q shift |
| `rtl/am2901_ram.v` | 16-word x 4-bit two-port register stack |
| `rtl/am2901_ram_shift.v` | RAM shift |
| `rtl/am2901_source_sel.v` | ALU data source selector (Figure 3) |

## Decisions

### 1. All state changes on the rising edge of CP

- **DS p5-5** "Architecture": the RAM is written while CP is LOW (CP LOW is
  the write enable), and the A and B port outputs pass through latches that
  are open while CP is HIGH and closed while it is LOW. The Q register loads
  on the LOW-to-HIGH edge.
- **Replica**: the RAM and Q both load on the rising edge of CP; RAM reads
  are combinational (`rtl/am2901_ram.v`).
- **Why**: FPGAs have no clean way to build write-while-LOW RAM with output
  latches. The latches exist so that a read-modify-write of one word sees the
  old value throughout the cycle; a combinational read with an edge write
  gives the same result. The only visible difference is when the inputs are
  sampled: the original writes whatever F is while CP is LOW, the replica
  takes F at the rising edge. A design that holds its inputs stable through
  the clock-LOW phase, as the datasheet's timing requires, sees no
  difference.
- The ECP5 build maps the register stack to two `TRELLIS_DPR16X4`
  distributed RAMs (one per read port).

### 2. Figure 9, row 7 (EXNOR): the Cn+4 overbar covers both lines

- **DS p5-8 Figure 9**: the EXNOR Cn+4 entry is printed on two lines, an
  overbarred `G3 + P3G2 + P3P2G1` and below it `+ P3P2P1P0(G0 + Cn-bar)`.
  The rule between them could be read as only a table line.
- **Replica**: the whole expression is complemented:
  `Cn+4 = NOT[G3 + P3G2 + P3P2G1 + P3P2P1P0(G0 + Cn-bar)]`.
- **Why**: KS reports that the silicon computes EXNOR as R-bar XOR S-bar XOR 1
  with the adder circuit, carries blocked from F. The carry-out circuit then
  sees the addition R-bar + S-bar + Cn, whose carry-out is exactly the
  complemented reading above (identity: R-bar + S-bar = 30 - (R + S)). The
  rest of the row agrees: P-bar, G-bar and the OVR note are the ADD row's
  equations evaluated on R-bar and S-bar. Likewise the OR row is the AND row
  on R-bar and S-bar, matching KS's "OR = (R-bar AND S-bar) XOR 1". Reading
  the second line without the bar would break this.
- A second check: with this reading, every row of Figure 9 satisfies
  Cn+4 = G + P.Cn on the slice's own P and G outputs, which is what lets an
  Am2902 look-ahead stand in for ripple carry. The other reading breaks
  that for EXNOR. `am2901_model.py selftest` checks it for all inputs.
- Third-party replicas differ here. SilviuDairrow/Proiect_Am2901 agrees with
  this reading. The two Alliance-course designs (mounirnasrallah/Amd2901_VLSI,
  naominitel/amd2901) leave Cn+4 uncomplemented in rows 6-7, set OVR to its
  inverse instead of the note's formula, and use `NOT(G3+G2+G1+G0) + Cn-bar`
  for OVR in rows 4-5, where Figure 9 prints `G3+G2+G1+G0+Cn`. The replica
  follows Figure 9.

### 3. Flags in the logic functions follow Figure 9 exactly

- The datasheet says (p5-8) that G, P, Cn+4 and OVR "are designed to
  indicate carry and overflow conditions when the Am2901 is in the add or
  subtract mode", but Figure 9 still defines them for all eight functions.
- **Replica**: implements every row as printed (`rtl/am2901_alu.v`), so that
  microcode relying on the flags after a logic operation behaves as on the
  original.
- AND-row OVR (`G3+G2+G1+G0+Cn`) is not what C3 XOR C4 of the adder would
  give with P forced high; the replica still follows the table.

### 4. Flags as additions (reference model)

`tools/am2901_model.py` does not copy Figure 9's equations; it computes each
row as an integer addition, so that it checks the RTL independently:

| Rows | P-bar | G-bar | Cn+4 | OVR |
|---|---|---|---|---|
| 0-2 (on R, S or the complemented operand) | NOT(R OR S = 1111) | NOT carry(R + S) | carry(R + S + Cn) | signed overflow of R + S + Cn |
| 3 | 0 | (R OR S = 1111) | NOT(R OR S = 1111) OR Cn | same as Cn+4 |
| 4-5 | 0 | (R AND S = 0) | (R AND S != 0) OR Cn | same as Cn+4 |
| 6-7 | (R AND S != 0) | carry(R + S + 1) | NOT carry(R + S + NOT Cn) | signed overflow of R-bar + S-bar + Cn |

`am2901_model.py selftest` checks this table against a literal transcription
of Figure 9 for all 8 x 16 x 16 x 2 inputs.

### 5. Pin conventions

Three-state, bidirectional and open-collector pins are split into plain
ports; the board-level wrapper builds the pads:

- **Y**: `Y` always carries the selected value; drive the pins while `Y_OE`
  (= NOT `OE_n`) is HIGH.
- **F=0**: open collector on the original, to be wire-ANDed across slices.
  `F_ZERO` is HIGH when F = 0; AND the slices' `F_ZERO` together (or drive
  an open-drain pad LOW while it is LOW).
- **RAM0, RAM3, Q0, Q3**: `*_oe` is HIGH in the destination codes where
  Figure 5 shows the slice driving the pin; then the pin carries `*_out`.
  Otherwise it is an input read from `*_in`. `*_out` always carries the value
  (F0, F3, Q0, Q3) even when `*_oe` is LOW. Wire each slice's RAM3/Q3 to the
  next more significant slice's RAM0/Q0; within one instruction the two ends
  never drive at once (`tb/tb_am2901_cascade.v` checks this).
- **Q0 in RAMD (code 5)** and **Q3 in RAMU (code 7)**: Figure 5 shows the
  pin driven although Q does not shift; the replica drives it.

### 6. No reset

The original has no reset input and powers up with unknown RAM and Q
contents. The replica has none either. The testbenches force all state to
zero first, matching the model.

## Verification

- `make top`: model selftest; 50,000 random single-slice cycles; a sweep
  that loads RAM[k] = k, then runs every ALU function on every R, S pair with
  both carries (R = D, S = A via source DA), then every one of the 512
  instruction words four times from random state.
- `make cascade`: 50,000 random cycles of four slices as a 16-bit ALU with
  ripple carry and linked shift pins, against the model's cascade.
- Planting a bug in the EXNOR Cn+4 or the Q0 enable makes the sweep fail.
- Am2902 look-ahead cascading is tested in `Am2902/` (`make lookahead`).
- Not covered: timing.
