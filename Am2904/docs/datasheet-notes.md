# Am2904 replica: datasheet notes and decisions

Source: `Am2904_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic and
Interface data book, pp. 5-48 to 5-64). Tables 4 and 6 were read from page
images (pp. 5-56 and 5-57), because the text layer loses the overbars and
the shift table. Table 7 was also read from its image (p. 5-58).

## Files

One module per block of the block diagram.

| File | Contents |
|---|---|
| `rtl/am2904.v` | Top: wires the blocks and pins |
| `rtl/am2904_micro_sr.v` | Micro status register (Table 1) |
| `rtl/am2904_machine_sr.v` | Machine status register (Table 2), bit enables, shift MC load |
| `rtl/am2904_cc_mux.v` | Condition code multiplexer (Table 4) |
| `rtl/am2904_shift_mux.v` | Shift linkage multiplexer (Table 6) |
| `rtl/am2904_carry_mux.v` | Carry-in multiplexer (Table 7) |
| `rtl/am2904_y_mux.v` | Y output multiplexer (Table 3) |
| `tb/tb_am2904.v` | The chip against the model |
| `tools/am2904_model.py` | Model from Tables 1-7 |

`make` runs lint and the random test. `make synth` synthesizes for
`FPGA ?= ecp5` and writes a timestamped log. The chip is fully clocked, so
there is no `_CLK` part.

## Decisions and readings

1. **Bidirectional pins.** Y and the four shift pins are split into
   `_in` / `_out` / `_oe`. A pin that the chip does not drive is read from
   `_in`: the shift pins in the other direction, and Y for I5-0 = 00.
2. **Y as an input.** Table 3 note 1: for I5-0 = 00 Y is an input and OEY is
   don't care, so `Y_oe` is LOW for that code. Otherwise Y drives while OEY
   is LOW, from the uSR (I5 = 0), the MSR (I5 = 1, I4 = 0) or the I inputs.
3. **Codes 00 and 02 for the uSR.** Both load the uSR from the MSR (Table 1:
   "LOAD MSR TO µSR" and "REGISTER SWAP"). They differ only in what the MSR
   does (Y or uSR). Each register is gated by its own enable, so a swap with
   one register disabled copies one way, as the datasheet says.
4. **Bit enables.** A MSR bit changes only when CEM and its own enable (EZ,
   EC, EN, EOVR) are LOW. They apply to every MSR code, including load,
   set, reset, invert and swap.
5. **Shift loads of MC override everything** (Table 6 note 3): when the shift
   code loads MC and SE is LOW, MC takes the shift value even with CEM or
   EC HIGH. With SE HIGH there is no shift load (note 2).
6. **Codes 8 and 9 with I5 = I4 = 1.** The table prints C̄ + Z and C·Z̄, the
   same as codes C and D, with note 2 "Correct code as stated". The replica
   follows the table. In the other three columns codes 8 and 9 are C + Z and
   C̄·Z̄.
7. **Codes E and F with I5 = I4 = 0** test IN ⊕ MN and its complement (for
   normalizing), not the uSR's N bit.
8. **Code 04 (MSR).** MZ and MN load from IZ and IN, and MC and MOVR swap
   (the "shift through overflow" helper). Bit enables apply.
9. **Carry invert codes.** The uSR inverts the carry for 30, 31, 50, 51, 70,
   71; the MSR also for 10 and 11. In the uSR, 10 and 11 are bit operations
   instead (reset and set Z).
10. **Pins that are not driven** carry the table value on `_out` anyway;
    only `_oe` says whether the pin is driven. The tests compare an output
    only while it is enabled.
11. **Power-up.** The registers have no reset. The testbench clears them; the
    Logisim registers start at 0.

## Verification

- `make top`: 50,000 random lines (instructions weighted to the register,
  bit and carry-invert codes; random enables, Y and shift pins). Outputs
  before the edge and both registers after it are checked against the model.
- Model `selftest`: Table 5. After A − B on a 4-bit ALU, for every A and B,
  the CT codes Table 5 lists give the right relation (unsigned and two's
  complement) from the I inputs, the MSR and the uSR.
- Logisim: 4,000 cycles in Logisim (`make logisim`); the shift linkage ROM is
  read from the RTL's case table.
- `make synth` (ECP5): no latches; 138 LUT4, 8 FFs.
