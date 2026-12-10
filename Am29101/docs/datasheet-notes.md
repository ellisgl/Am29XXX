# Am29101 datasheet notes and design decisions

Source: `Am29C101_datasheet_Apr87.pdf` (AMD, April 1987, 24 pages). The only
datasheet on hand is for the CMOS Am29C101. It describes the part as "a
low-power CMOS 16-bit version of the Am2901C", so the replica is the Am2901
widened to 16 bits, with the differences below.

## Files

| File | Contents |
|---|---|
| `rtl/am29101.v` | Top: wires the blocks of the block diagram |
| `rtl/am29101_alu.v` | 16-bit ALU |
| `rtl/am29101_decode.v` | Microinstruction decode |
| `rtl/am29101_out_sel.v` | Output data selector |
| `rtl/am29101_q_register.v` | Q register |
| `rtl/am29101_q_shift.v` | Q shift |
| `rtl/am29101_ram.v` | 16-word x 16-bit two-port register stack |
| `rtl/am29101_ram_shift.v` | RAM shift |
| `rtl/am29101_source_sel.v` | ALU data source selector (Table 1) |
| `tb/tb_am29101.v` | One slice against the model |
| `tb/tb_am29101_cascade.v` | Four slices and an Am2902 (`../Am2902`) as a 64-bit ALU |
| `tools/am29101_model.py` | Independent model, parameterised by width |

## Decisions

### 1. Rising-edge state, combinational reads

As in the Am2901 (`../Am2901/docs/datasheet-notes.md`, decision 1). The chip
writes the RAM while CP is LOW and holds the port outputs in latches that
close while CP is LOW. The replica writes the RAM and Q on the rising edge
and reads combinationally. A read-modify-write of one word sees the old
value, as on the chip. No `_CLK` variant is needed: the part already is.

### 2. Flags in the logic functions are fixed

Table 7 and switching-characteristics note 5: in the five logic functions
(OR, AND, NOTRS, EXOR, EXNOR) G and P are held HIGH, Cn+16 and OVR LOW.
The Am2901 instead gives operand-dependent values (its Figure 9). The
replica follows the Am29C101.

### 3. G and P

Table 7 for the arithmetic functions:
- P (active LOW pin) = NOT (P0 P1 ... P15), with Pi = Ri + Si;
- G (active LOW pin) = NOT (G15 + P15 G14 + ... + P1..15 G0), with Gi = Ri Si;
- S minus R and R minus S substitute R-bar or S-bar for R or S.

So G is the carry out of the 16-bit sum with no carry in. The RTL computes it
as an add; the model builds it term by term from the definitions. The model's
selftest checks that four slices combined as an Am2902 does give the 64-bit
sum, carry and G/P.

### 4. OVR

"Cn+15 and Cn+16 are not the same polarity" (functional description), i.e.
C15 XOR C16 in Table 7's definitions.

### 5. Q15 shift pin for code 7 (RAMU)

Table 3 shows "X" in the Q15 column for RAMU, but the pin description says
the Q15/RAM15 outputs are enabled "when the destination code ... indicates an
up shift (octal 6 or 7)". The replica drives Q15 for both 6 and 7, as the
Am2901 does with Q3, and drives Q0 for both down shifts (4 and 5).

### 6. Table 5 transcription

In the PDF's text layer, Table 5 rows 6 7, 3 7 and 7 7 read as "0" where the
source is D (code 7 is the pair D, 0). Table 6 and Table 4 give D, and the
model uses D.

## Pins

| Original | Replica |
|---|---|
| Y0-Y15 (three-state) | `Y[15:0]`, `Y_OE` = !OE_n |
| F = 0 (open drain) | `F_ZERO` HIGH when F = 0; AND them across slices |
| RAM0, RAM15, Q0, Q15 (bidirectional) | `*_in`, `*_out`, `*_oe` |
| Cn+16 | `CN16` |
| G, P (active LOW) | `G_n`, `P_n` |

## Tests

- `make top`: 50,000 random cycles on one slice, 0 mismatches.
- `make cascade`: 50,000 cycles of the 64-bit array (four slices, Am2902
  look-ahead, linked shift pins), checked against the 64-bit model, 0
  mismatches. It also fails if both ends of a shift link drive at once.
- Planted bugs: 8 of 8 caught (OVR, G with carry in, P before the operand
  complement, NOTRS operands, logic-mode flags, Q down-shift input, Q15
  enable for RAMU, S source for code 4/5).
- `make synth` (ECP5): 314 LUT4, 16 FF, 18 CCU2C, 8 TRELLIS_DPR16X4 (the
  register stack in distributed RAM), no latches.
