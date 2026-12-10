# Am29323 datasheet notes

32 x 32-bit parallel multiplier with a 67-bit accumulator, two input
registers per operand bus, an instruction register, byte parity and a
master/slave hard error check.

## Sources

- **H85**: `Am29323_1985-Am29300-handbook.pdf`, Am29300 handbook 1985,
  advance information (pp. 45-50).
- **C88**: `Am29C323_1988-databook.pdf`, Am29C323 CMOS databook 1988,
  preliminary. The same function plus fuller pin descriptions, the shift and
  accumulate and rounding text, slave mode, and the detailed block diagram
  (BD003049, p. 4-2). The text below cites C88 unless it says H85.

## Files

One module per block of the detailed block diagram (BD003049).

| File | Contents |
|---|---|
| `rtl/am29323.v` | Top: wires the blocks, pins |
| `rtl/am29323_parity_check.v` | Byte parity checker (X and Y) |
| `rtl/am29323_register.v` | Data register with active-LOW enable: XA, XB, YA, YB, product (67), temporary |
| `rtl/am29323_instruction_register.v` | Instruction register: XSEL YSEL TCX TCY ACC0 ACC1 RND, FTI feedthrough |
| `rtl/am29323_input_mux.v` | Multiplier input multiplexer (X and Y): A, B or the bus (FTX/FTY) |
| `rtl/am29323_multiplier_array.v` | 32 x 32 multiplier array, signed/unsigned/mixed |
| `rtl/am29323_shifter.v` | 32-bit shifter: product register feedback for Table 1 |
| `rtl/am29323_adder.v` | 67-bit adder with rounding |
| `rtl/am29323_t_mux.v` | Temporary register input multiplexer (Table 2) |
| `rtl/am29323_output_mux.v` | Output multiplexer (Table 3) with the FTP bypass |
| `rtl/am29323_parity_gen.v` | Output byte parity generator |
| `rtl/am29323_hard_error.v` | Hard error detector (HDERR) |
| `tb/tb_am29323.v` | One chip, stimulus file in, trace out; resolves the bidirectional pins |
| `tools/am29323_model.py` | Independent model; random and Table 5 stimulus; checker |

No `_CLK` variant: every register is clocked on the rising edge of CLK.

## Pins

| Pin | Port | Notes |
|---|---|---|
| X31-X0, Y31-Y0 | `X`, `Y` | Operand buses |
| PX3-PX0, PY3-PY0 | `PX`, `PY` | Even byte parity in |
| P31-P0 | `P_in` / `P_out` / `P_oe` | Three-state, an input in slave mode |
| PP3-PP0 | `PP_in` / `PP_out` / `PP_oe` | Even byte parity of P, three-state |
| PRERR | `PRERR_in` / `PRERR_out` / `PRERR_oe` | Input parity error, HIGH = error |
| HDERR | `HDERR` | Hard error, HIGH = error |
| ENXA, ENXB, ENYA, ENYB, ENI, ENP, ENT, OE | `*_n` | Active LOW |
| FTX, FTY, FTI, FTP, RND | same | Active HIGH |

## Decisions and readings

### 1. Timing: one register stage per register

Each register loads on the rising edge of CLK while its enable is LOW. The
instruction register holds XSEL, YSEL, TCX, TCY, ACC0, ACC1 and RND (the
seven lines into it on the block diagram, "7" on its bus), so with FTI LOW
an instruction acts in the cycle after it is presented. TSEL, FA, PSEL,
FTP and OE act at once. This is the reading under which Table 5's microcode
gives Table 4's data movement: the model runs the microcode with random
operands and gets exact 128-bit products (`selftest`, and `make mpy64` on
the RTL). Table 4 lists register contents after each cycle's clock edge
and the bus contents during the cycle.

### 2. Where the T register and the output multiplexer read

The block diagram: the T multiplexer reads the product register output;
the output multiplexer reads T (32 bits), the product register (64) and the
adder output (64). FTP selects the adder ("The product from the multiplier
can be fed directly to the output by using the FTP control line"). So FTP
does not affect T. The upper three product register bits (overflow room)
reach only the shifter.

### 3. Products and extension

TCX, TCY HIGH = two's complement, LOW = unsigned. The array product is
extended to 67 bits with its sign when either input is two's complement
("The output format is two's complement when either or both inputs are"),
with zeros when both are unsigned. SHIFT AND ACCUMULATE shifts the product
register right 32 places with sign extension, from bit 66.

### 4. ACC1 ACC0 = 10 (INVALID)

Table 1 calls it INVALID. The replica decodes ACC0 as "add the feedback"
and ACC1 as "shift it", so 10 is PASS. The model reads it the same way and
the random test uses it; a design should not.

### 5. Rounding position

"If rounding is used (RND = 1), then a '1' is added to the most significant
of the lower 32 bits": the replica adds 2^31 in the adder, whatever FA. With
FA = 0 (upper word = product bits 62..31) that adds one LSB of the upper
word instead of rounding it; C88 says no more than the sentence above, so
the literal reading stands.

### 6. FA = 0 formats

P(i-1) (FA = 0, lower word) is product bits 30..0 with a 0 shifted in
(footnote **: "This bit position equals zero"). P(i+31) is bits 62..31.
The same windows feed T (Table 2).

### 7. Parity, PRERR

Even parity per byte on X, Y (checked) and P (generated, from the output
multiplexer before the drivers). PRERR is combinational from the buses
("as soon as the operands are put on the input buses"), HIGH on an error,
driven unless in slave mode.

### 8. Output enables

PSEL = 11 disables "P and PP"; OE is described for "the P output port".
The replica gates both P and PP with both PSEL and OE, and turns all three
ports into inputs in slave mode.

### 9. Hard error detector

Combinational. It compares P and PP pins with this chip's values while
those ports are enabled (by PSEL and OE, whether or not SLAVE turns the
drivers off), and the PRERR pin with this chip's PRERR always. Not
specified beyond the block diagram and the slave mode paragraph.

## Verification

- `make top`: 50,000 random cycles against the model: every control,
  random enables, feedthroughs, parity errors, slave mode with a correct or
  faulty master, shorts on driven pins.
- `make mpy64`: Table 5 microcode, 2,000 signed and 2,000 unsigned 64 x 64
  products, pipelined; checked against the model and against exact 128-bit
  products read off the P port.
- Model `selftest`: unclocked multiplies in every format, FA, rounding,
  parity, accumulation into the 67-bit overflow room, Table 5 products.
- Mutation pass (scratch copy): 21 RTL mutations (shifter sign, rounding
  position, extension, T and output windows, FTP, enables, parity, hard
  error terms, FTI, FTX, PRERR enable) all caught.
- `make synth` (ECP5): no latches; 234 FFs, 4 MULT18X18D, 941 LUT4.
