# Am2960 replica: datasheet notes and decisions

Source: `Am2960-2960A_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor
Logic and Interface databook, pp. 4-5..4-37). Tables IV, V, X, XII, XIII,
XV–XXVI and the TOME table were read from the page images. The text layer is
too garbled for tables.

## Files

| File | Contents |
|---|---|
| `rtl/am2960.v` | Top: the four latches and the pins |
| `rtl/am2960_check_bit_gen.v` | Check bit generation logic |
| `rtl/am2960_control_logic.v` | Control logic |
| `rtl/am2960_core.v` | The logic blocks wired together (shared with Am2960_CLK) |
| `rtl/am2960_error_correct.v` | Error correction logic (Tables XX-XXVI) |
| `rtl/am2960_error_detect.v` | Error detection logic |
| `rtl/am2960_latch.v` | Transparent latch |
| `rtl/am2960_syndrome_gen.v` | Syndrome generation logic |
| `tb/tb_am2960.v` | One chip, pin by pin |
| `tb/tb_am2960_cascade.v` | `W` = 32 (two chips, Figure 8) or 64 (four chips plus the external XOR network, Figure 10) |
| `tools/am2960_model.py` | Independent model built from the word-level encode charts and decode tables |

`make` runs lint, the one-chip test and both cascades. `make synth` writes a
timestamped log.

## Latches, not flip-flops

The Am2960 has no clock. Its four storage elements are transparent latches:

| Latch | Bits | Enable | Notes |
|---|---|---|---|
| Data Input Latch | 16 | LE IN | Forced to zero in Initialize mode |
| Check Bit Latch | 7 | LE IN | Forced transparent in CODE ID 011 |
| Diagnostic Latch | 16 | LE DIAG | |
| Data Output Latch | 16 | LE OUT | |

The replica keeps them as latches, using SystemVerilog `always_latch`. Build
with `iverilog -g2012` and read it in yosys with `read_verilog -sv`. The
yosys build used here treats a latch inferred from a plain `always` block as
an error, but accepts `always_latch` as intentional.

On ECP5, yosys builds the latches from LUT feedback, because the flow has
no latch primitive. For FPGA designs use `../Am2960_CLK`: the same logic
(`rtl/am2960_core.v`) with clocked, flow-through registers in place of the
latches.

The testbenches apply each stimulus line in three phases: latch enables LOW,
then the other inputs, then the line's latch enables. The model follows the
same order. This matters for Initialize mode, which clears the data input
latch as soon as it is selected.

## Pins

| Pin | Port | Notes |
|---|---|---|
| DATA0–15 | `DATA_in`, `DATA_out`, `DATA_oe0`, `DATA_oe1` | `DATA_out` is the Data Output Latch; `DATA_oe0/1 = ~OE_BYTE0/1_n` |
| CB0–6 | `CB` | |
| SC0–6 | `SC`, `SC_oe` | SC0..SC6 = SX, S0, S1, S2, S4, S8, S16 (or CX..C16) |
| ERROR, MULT ERROR | `ERROR_n`, `MULT_n` | Active LOW |
| GENERATE | `GENERATE_n` | LOW = Generate |
| CORRECT, PASS THRU, DIAG MODE0-1, CODE ID0-2 | same names | |
| LE IN, LE OUT, LE DIAG | `LE_IN`, `LE_OUT`, `LE_DIAG` | HIGH = transparent |

## How the two sides were written

- **The RTL** follows the per-slice functional equations:
  - partial parities PA..PG4;
  - Tables XV–XIX: SC outputs for every mode and CODE ID;
  - the TOME table;
  - the ERROR and MULT ERROR equations;
  - Tables XX–XXVI: data correction per CODE ID.
- **The model** knows nothing about slices. It holds:
  - Tables IV, X and XII (the 16/22, 32/39 and 64/72 encode charts);
  - a syndrome decode derived from those charts.

  The derived decode is checked against Table V (all of it), every numbered
  cell of Table XIII, and the two worked examples in the text.
- **The tests:**
  - one chip is tested pin by pin as a 16-bit EDC;
  - the 32- and 64-bit arrays are tested as words.

  A slice that gets its share of a code wrong shows up as a wrong check bit,
  syndrome, flag or corrected word.

## Decisions and readings

1. **CB versus C.** TOME and the correction tables for CODE IDs 010 and
   100–111 read the syndromes from the CB pins, not the Check Bit Latch.
   The TOME footnote says "S6←C6 …", but in the correct phase LE IN is LOW
   and the latch holds the memory check bits, so only the pins can carry
   the syndromes. Tables XXI and XXIII–XXVI also say CB.
2. **PASS THRU overrides Initialize** (Table III: "When PASS THRU is asserted
   the operating mode is defaulted to Pass Thru"). DIAG MODE 11 with PASS
   THRU does not clear the data input latch.
3. **"Unspecified" outputs.** The chip leaves three Data Output Latch inputs
   unspecified:
   - in Generate mode;
   - in Correct mode with two or more errors;
   - in the 32/64-bit correct step before the syndromes are on the CB lines.

   The replica passes the latched data, or applies whatever the correction
   tables select. The model treats those values as unknown and does not
   check them.
4. **The 64-bit XOR network** (Figure 10 is illegible in the scan) was
   reconstructed from the tables:
   - SX..S8 are the XOR of the four chips' SC0..SC5;
   - S16 = SC6(0/1) ⊕ SC5(2/3) ⊕ SC6(4/5) ⊕ SC5(6/7);
   - S32 = SC6(0/1) ⊕ SC5(2/3) ⊕ SC5(4/5) ⊕ SC6(6/7);
   - memory C16 goes to slice 4/5's CB6 and C32 to slice 6/7's CB6;
   - the syndromes go back to every chip as CB6..CB0 = S16 S8 S4 S2 S1 S0
     S32. Correction ignores SX.

   This reproduces Table XII exactly. It also gives the "appear inverted"
   behavior of Figure 10's notes 1 and 2 in Pass Thru and Diagnostic
   Generate.
5. **64-bit MULT ERROR** comes from each chip's TOME on the fed-back
   syndromes (seven of the eight; SX is not fed back). The test checks:
   - three or more errors → LOW on all four chips;
   - zero or one error → HIGH;
   - two errors → not checked. The datasheet says "some DOUBLE ERROR
     combinations" give LOW.

   ERROR and DOUBLE ERROR are external MSI on the real board. The test
   checks the syndromes they would be built from.
6. **CODE ID 011's forced-transparent Check Bit Latch can't be observed.**
   In CODE ID 011 every table reads the CB pins directly. The replica still
   forces the latch transparent, as the datasheet says.
7. **The double-error walk-through** under "Correction of Double-Bit Errors"
   doesn't match this code in any bit order (searched exhaustively). It is
   only an illustration.
8. **No reset**, because the chip has none. The testbenches start the latches
   at zero and each cascade Diagnostic Latch at its slice's CODE ID.

## Verification

- **Model selftest:**
  - charts: odd-weight distinct columns, and all-0 / all-1 words detected;
  - Table V and Table XIII match the derived decode;
  - both worked examples decode correctly.
- **One chip, 50,000 random pin-level cycles: 0 mismatches.** The stream
  includes:
  - every mode;
  - internal control through the Diagnostic Latch;
  - 0–3 bit errors;
  - about 3,200 checked corrections.
- **32-bit array, 50,001 cycles: 0 mismatches.** The two chips share the code
  (Figure 8). About 2,700 checked corrections.
- **64-bit array, 50,000 cycles: 0 mismatches.** Four chips plus the XOR
  network. About 3,000 checked corrections, and 789 MULT checks on
  three-or-more-error syndromes.
- **Planted bugs.** 13 were planted and 12 were caught, at least one by
  each test:
  - a TOME row cleared;
  - TOME read from the internal syndromes;
  - CODE ID 010 low byte ignores CB6;
  - CODE ID 100 low byte ignores CB0;
  - CODE ID 110/111 SC0 formula;
  - CODE ID 011 SC6 formula;
  - CODE ID 111 Diagnostic using DL6;
  - Initialize leaving the data latch;
  - Initialize beating PASS THRU;
  - ERROR ignoring S6;
  - MULT parity ignoring S6;
  - bit 15's fix landing on bit 14.

  The thirteenth (CODE ID 011's latch not transparent) can't be observed;
  see decision 6.
- **Synthesis (ECP5, yosys):** 411 LUT4, 130 PFUMX, 62 L6MUX21. The 54 latch
  bits are built from LUT feedback.
- No third-party Am2960 Verilog was found to compare against.
