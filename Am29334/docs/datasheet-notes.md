# Am29334 replica: datasheet notes and decisions

Source: `Am29334_1988-databook.pdf` (AMD 1988 data book, pp. 3-74..3-88).
The block diagram is on p. 3-74; the pin and functional descriptions are on
pp. 3-79..3-80, and Figure 2 (read and write in one cycle) is on p. 3-81.

## Files

One module per block of the block diagram.

| File | Contents |
|---|---|
| `rtl/am29334.v` | Top: wires the blocks of the block diagram, pins |
| `rtl/am29334_write_enable.v` | Write enable gates (WEC and a byte enable, per byte, per side) |
| `rtl/am29334_address_mux.v` | Address multiplexer (read address while WEC is HIGH, write address while LOW) |
| `rtl/am29334_ram.v` | Dual-access RAM, 64 x 18 as two 9-bit bytes, level-written latches |
| `rtl/am29334_latch.v` | Output data latch (transparent while LE is HIGH) |
| `tb/tb_am29334.v` | One chip against the model, input state by input state |
| `tools/am29334_model.py` | Model built from the pin and functional descriptions |

`make` runs lint and the test. `make synth` synthesizes for `FPGA ?= ecp5`
and writes a timestamped log.

## Pins

- YA and YB are three-state: `YA`/`YA_oe`, `YB`/`YB_oe`. OE only gates the
  pins; the latch keeps working while the output is off.
- The chip has no clock. The RAM bytes and the output latches are
  level-sensitive, as on the original, so this part keeps them
  (`always_latch`, read with `read_verilog -sv`).
  [../Am29334_CLK](../Am29334_CLK) is the clocked part for synchronous FPGA
  designs.

## Decisions and readings

1. **One RAM address per side.** The block diagram has one multiplexer per
   side, feeding the RAM from ARA while WEAC is HIGH and from AWA while it is
   LOW. So while a side writes, it reads the word it is writing ("the value
   read is the value being written"), and with LEA HIGH the new data appears
   at YA (the "transparency mode" paragraph).
2. **Bytes.** The low byte is bits 0-8 and the high byte bits 9-17, each
   written while WEC and its byte enable are both LOW.
3. **Both sides writing one byte.** The datasheet says the value written is
   "undefined, but the operation is not harmful". The replica lets side B
   win, so results are repeatable.
4. **Timing.** Writes are level-sensitive: a byte follows its data while it
   is enabled. Stimulus must respect the setup and hold times, as on the
   chip. The testbench changes each line's inputs in three steps:
   1. end the byte writes and close the latches that are closing;
   2. change the addresses, the data and WEC, and open latches;
   3. start the new byte writes.

   The datasheet says the chip is "designed so that there is no race
   condition between the write address and the write enable". The replica
   gets the same effect only if the byte enables are released before WEC
   changes the address.
5. **Power-up.** The RAM starts with unknown contents, so a word should be
   written before it is read (the datasheet says the same for the
   four-read-port extension). The testbench clears the RAM and latches
   through hierarchy for a known start.

## Verification

- `make top`: 50,000 random input states. Half follow Figure 2 (WEC and LE
  toggling together with CP, writes in the LOW half); the rest are any mix of
  enables. A few busy words make collisions and read-while-write common.
  The outputs and the whole RAM are checked against the model after every
  state.
- Mutation pass (scratch copy, shared with Am29334_CLK): 11 mutations
  (address mux, byte enables, B priority, latch enable, OE, read address),
  all caught.
- `make synth` (ECP5): synthesizes, with latches as on the chip (4,522 LUT4;
  64 x 18 RAM latches plus the two output latches).
