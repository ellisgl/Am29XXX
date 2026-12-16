# Am29C660 replica: datasheet notes and decisions

Source: `Am29C660_1990-databook.pdf` (AMD 1990 data book, pp. 6-189..6-221).
The block diagram, Tables 3, 4-1/4-2, 5, 7-1..7-4, 8 and 11 were read from
page images (150-300 dpi), because the text layer garbles them.

The architecture is the Am2960's, at 32 bits ([../Am2960](../Am2960)). The
32/39 code (Tables 4-1/4-2) is cell for cell the Am2960's 32-bit code
(Table X), and the 64/72 code (Tables 7-1..7-4) is the Am2960's Table XII.
Unlike the Am2960, the datasheet gives no per-slice equations, so each
slice's share of the 64-bit code is a reading (below).

## Files

One module per block of the block diagram. The logic between the latches is
in `am29c660_core.v`, which the clocked part shares.

| File | Contents |
|---|---|
| `rtl/am29c660.v` | Top: the four latches, the byte buffers, the core |
| `rtl/am29c660_latch.v` | Transparent latch (Data Input with clear, Check Bit Input, Diagnostic, Data Output) |
| `rtl/am29c660_core.v` | The blocks between the latches |
| `rtl/am29c660_control_logic.v` | Control logic (Tables 1-3, Internal Control) |
| `rtl/am29c660_check_bit_gen.v` | Check bit generation (Tables 4 and 7) |
| `rtl/am29c660_check_mux.v` | MUX: Check Bit Input Latch or Diagnostic Latch into the syndrome generation |
| `rtl/am29c660_syndrome_gen.v` | Syndrome generation |
| `rtl/am29c660_output_mux.v` | MUX in front of the SC drivers |
| `rtl/am29c660_error_detect.v` | Error detection (ERROR, MULT ERROR) |
| `rtl/am29c660_decode_mux.v` | MUX in front of the bit-in-error decode (syndrome or CB pins) |
| `rtl/am29c660_bit_in_error_decode.v` | Bit-in-error decode |
| `rtl/am29c660_correction_logic.v` | Correction logic |
| `rtl/am29c660_codes.vh` | The code tables as masks (included) |
| `tb/tb_am29c660.v` | One chip, pin by pin |
| `tb/tb_am29c660_cascade.v` | Figure 8: two chips as a 64-bit EDC |
| `tools/am29c660_model.py` | Model: the codes as data, decode derived, modes per slice, 64-bit word check |

`make` runs lint, the single-chip test and the 64-bit test. `make synth`
synthesizes for `FPGA ?= ecp5` and writes a timestamped log.

## Pins

| Pin | Port | Notes |
|---|---|---|
| DATA0-31 | `DATA_in`, `DATA_out`, `DATA_oe[3:0]` | `DATA_out` is the Data Output Latch; `DATA_oe[i] = ~OE_BYTE_n[i]` |
| CB0-7 | `CB` | |
| SC0-7 | `SC`, `SC_oe` | SC0..SC7 = SX S0 S1 S2 S4 S8 S16 S32 (or CX..C32) |
| ERROR, MULT ERROR | `ERROR_n`, `MULT_n` | Active LOW |
| LEOUT/GENERATE | `LE_OUT_GENERATE` | HIGH: Data Output Latch open; LOW: Generate, latch holds |
| LE IN, LE DIAG | `LE_IN`, `LE_DIAG` | HIGH = transparent |
| CODE ID0-1, DIAG MODE0-1, CORRECT | `CODE_ID`, `DIAG_MODE`, `CORRECT` | |

The four latches are transparent latches, as on the chip (`always_latch`,
read with `read_verilog -sv`). [../Am29C660_CLK](../Am29C660_CLK) is the
clocked part.

## How the two sides were written

- **The model** holds the code tables as data (bit lists per check bit)
  and derives the syndrome decode from them. The selftest checks the
  derived decode against every cell of Table 5 and Table 8, and checks all
  five Table 11 examples (check bits CX first).
- **The RTL** has the tables as masks, with one comparator per data bit for
  the bit-in-error decode and the MULT ERROR classification.
- **The single-chip test** checks every mode and CODE ID pin by pin
  against the model's per-slice readings.
- **The 64-bit test** checks two chips as words against the 64/72 code
  alone. A slice that takes the wrong share of the code shows up there.

## Decisions and readings

1. **Modes (Tables 2 and 3).**
   - DIAG MODE 11 is Pass-Thru (CORRECT LOW) or Initialize (CORRECT HIGH),
     whatever GENERATE is. With GENERATE LOW the Data Output Latch simply
     holds.
   - Otherwise GENERATE LOW gives Generate, or Diagnostic Generate with
     DIAG MODE 01. GENERATE HIGH gives Detect, or Diagnostic Detect with
     DIAG MODE 10. Both correct when CORRECT is HIGH.
   - So DIAG MODE0 matters only while generating and DIAG MODE1 only while
     detecting, as Table 3 lists.
2. **ERROR and MULT ERROR are HIGH** in Generate, Pass-Thru, Initialize and
   Diagnostic Generate (Table 3 shows "—" for Diagnostic Generate).
3. **MULT ERROR** is LOW for a non-zero syndrome that is neither a data
   bit's column nor a single check bit (Table 5/8 entries "T" and "M").
4. **Initialize clears the Data Input Latch** ("held to a logic zero", as in
   the Am2960 replica). The clear is a level: an Initialize state that
   lasts only part of a cycle still clears the latch (see the testbench
   notes).
5. **The 64-bit configuration (Figure 8).** The datasheet gives no
   per-slice tables, so:
   - The lower slice (CODE ID 10) generates plain XOR partials over data
     bits 0-31 (the 64/72 code's columns). In the Detect modes it XORs them
     with its check bit input: the CB latch, or its Diagnostic Latch's
     check bits.
   - The upper slice (CODE ID 11) generates over bits 32-63, applies the
     odd-parity (XNOR) inversion, and always XORs in its Check Bit Input
     Latch, which holds the lower slice's SC. This holds in Generate and
     Initialize too, and in the diagnostic modes, since its own Diagnostic
     Latch's check bit byte is "Don't Care" (Table 9). In Pass-Thru and
     Diagnostic Generate it passes that latch to SC.
   - The lower slice corrects from its CB pins through the decode
     multiplexer (block diagram; Table 10's "Check Bit to Data, CODE ID 10"
     path). Those pins carry the upper slice's syndrome while the board
     buffer is switched over (Figure 8).
   - Its own SC and flags are partial results, and are not used.
6. **SC7 is HIGH in the 32-bit code** in every mode; CB7 is ignored there.
7. **Internal Control** takes CODE ID, DIAG MODE and CORRECT from Diagnostic
   Latch bits 8-12 (Tables 6 and 9; in the 64-bit word each slice uses its
   own bits 8-12, i.e. word bits 8-12 and 40-44). A CODE ID of 01 read from
   the latch is treated as 00.
8. **The check bit inversion** sits in the upper slice. This is invisible
   in the 64-bit results; it shows only on the lower slice's partial SC.

## Second source: IDT49C460

The IDT49C460 (1990 IDT Logic Data Book, section 5.11; pin-for-pin the same 68-pin layout and Diagnostic Latch coding as the Am29C660) answers three readings, all as the replica already has them:

- Lower slice correction: "The MUX shown on the functional block diagram is
  used to select the CB0-7 pins as the syndrome bits rather than internally
  generated syndrome bits." The CB pins run straight to that MUX in its
  block diagram.
- ERROR and MULT ERROR are "forced HIGH in the Generate Mode"; its Table 3
  gives "High" for Diagnostic Generate.
- Initialize: "The Data Input Latch outputs are forced to zeros and latched
  upon removal of Initialize Mode" (LE_IN LOW).

Its Table 2 decodes DIAG MODE 11 by CORRECT alone (Pass-Thru or Initialize),
with no GENERATE condition, which supports the DIAG MODE 11 reading above.
Its block diagram also has a MUX choosing the CB pins or the Check Bit Input
Latch, which AMD's diagram does not show; its select is not described.

## Verification

- **Model `selftest`:** the charts have distinct odd-weight columns, the
  derived decode matches Tables 5 and 8 in every cell, the Table 11
  examples encode correctly, and the two-slice split equals the 64-bit
  code.
- **`make top`:** 50,000 random lines on one chip. They cover every mode
  and CODE ID (00, 10, 11, Internal Control through the Diagnostic Latch),
  0-3 bit errors on code words, and about 5,000 corrections, with all
  outputs and the three latches checked.
  - The latches are level-sensitive, so each line is applied in steps:
    close latches, change data and check bits, change controls, open
    latches.
  - The model follows the same steps. This matters for one real effect: a
    passing Initialize state clears the Data Input Latch.
- **`make cascade`:** Figure 8, 50,000 lines (about 8,800 corrections). Each
  line latches the data with the memory check bits on the lower slice's CB
  lines, then switches those lines to the upper slice's SC. It is checked
  as words against the 64/72 code: upper SC, ERROR, MULT ERROR and the
  64-bit Data Output Latch.
- **Mutation pass** (scratch copy, shared with Am29C660_CLK): 20 mutations
  (code masks, inversion placement, the three multiplexers, SC7, MULT
  classification, decode width, control decode, Initialize clear, the CLK
  storage), all caught.
- **`make synth`** (ECP5): latches as on the chip; 495 LUT4, 153 PFUMX,
  69 L6MUX21.
