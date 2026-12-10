# Am2903 replica: datasheet notes and decisions

Source: `Am2903A_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-26..5-48). Tables 3, 4 and 5 and Figure B
were read from page images (300–600 dpi renders), because the text layer
garbles them.

## Files

| File | Contents |
|---|---|
| `rtl/am2903.v` | Top: wires the blocks of the block diagram, pins |
| `rtl/am2903_alu.v` | ALU |
| `rtl/am2903_alu_shifter.v` | ALU shifter (Tables 3 and 4) |
| `rtl/am2903_flags.v` | Flag outputs (Table 5) |
| `rtl/am2903_pla.v` | Instruction PLA |
| `rtl/am2903_q_register.v` | Q register |
| `rtl/am2903_q_shifter.v` | Q shifter |
| `rtl/am2903_r_mux.v` | R multiplexer (Table 1) |
| `rtl/am2903_ram.v` | 16-word x 4-bit two-port register stack |
| `rtl/am2903_s_mux.v` | S multiplexer (Table 1) and the DB port |
| `rtl/am2903_sign_compare.v` | Sign compare flip-flop (Figure B) |
| `rtl/am2903_zero.v` | Zero detect and the Z pin (Table 5) |
| `tb/tb_am2903.v` | One slice, with its position (LSS/IS/MSS) taken from the stimulus |
| `tb/tb_am2903_cascade.v` | 16-bit array: LSS, IS, IS, MSS, with the board wiring spelled out |
| `tools/am2903_model.py` | Independent model built from the tables as data, plus microprogram checks |

`make` runs lint, the single-slice tests and the cascade test. `make synth`
synthesizes for `FPGA ?= ecp5` and writes a timestamped log.

## Pins

Each bidirectional pin is split into `_in`, `_out` and `_oe`, with `_oe` HIGH
when the chip drives the pin. This applies to Y, DB, SIO0, SIO3, QIO0, QIO3
and WRITE/MSS.

- **Reading its own pins.** The real chip reads its own pins in three places,
  and the replica copies them:
  - The RAM is written from the **Y pins**: `Y_out` while OEY is LOW, `Y_in`
    otherwise. Driving `Y_in` with OEY HIGH is how external data is written
    into the RAM.
  - Zero detect looks at the **Y pins** in the same way.
  - The S operand from "DB" is the **DB pins**: RAM B while OEB is LOW,
    `DB_in` otherwise.
- **Z** is open collector.
  - `Z_out` = 0 means "pull the line LOW". `Z_out` = 1 means released, which
    is also what a slice does when Table 5 lists Z as an input.
  - `Z_in` is the line itself, i.e. the AND of every `Z_out` and any other
    driver. Tie it to the line, not to the slice's own `Z_out`.
- **Slice position.**
  - `LSS_n` LOW makes the slice the LSS and turns WRITE/MSS into the WRITE
    output (`WRITE_MSS_oe` = 1).
  - With `LSS_n` HIGH, `WRITE_MSS_in` selects the position: HIGH gives an IS,
    LOW gives the MSS.
  - The datasheet adds that WRITE/MSS must not be tied to LSS directly.
- **WE_n** is a separate input, as on the chip. Normally it is wired to WRITE
  of the LSS (the cascade testbench does this).
- **G/N and P/OVR** are `G_n_N` and `P_n_OVR`.
  - At the IS and LSS they carry Ḡ and P̄ (active LOW, as on the pins).
  - At the MSS they carry N and OVR.
- Shift lines between slices: SIO3/QIO3 of slice k connect to SIO0/QIO0 of
  slice k+1. The slices decide the direction, so exactly one end drives. The
  cascade testbench reads an undriven line as HIGH, like a floating TTL input,
  and flags any line driven from both ends.

## Timing

As in the Am2901 replica, the RAM, Q register and sign compare flip-flop all
change on the rising edge of CP. Reads are combinational.

The original writes the RAM while CP is LOW and holds the RAM outputs in
latches. Read-modify-write of one word in a single cycle behaves the same in
both. There is no reset, because the chip has none.

## Decisions and readings

1. **Table 1 L/L/L row.** With OEB LOW the chip drives RAM B onto DB, so
   "RAM output B" and "DB pins" are the same thing. The model reads it that
   way; the RTL takes S from the DB pins in both rows.
2. **Logic-function Gi/Pi.** Table 5 gives Gi/Pi for the logic functions that
   don't follow from F. For example, OR has Gi = R̄·S̄ and XOR has Gi = R̄·S,
   Pi = R+S. They only show up on the Ḡ and P̄ pins (Cn+4 and OVR are 0 for
   logic functions). They are copied exactly as printed; the page images were
   checked at 450 dpi for the overbars.
3. **Increment (special 4).** Table 4 says F = S + 1 + Cn for the whole
   array. Table 5 Notes 1 and 2 put the +1 at the LSS only (G0 = S0, P0 = 1);
   other slices compute S + Cn.
4. **Sign compare flip-flop (Figure B).** The gates load
   Q ← R3 ⊻ F3 when special function A or C runs with IEN LOW, and hold
   otherwise. The sign compare signal is Q̄. At the MSS it drives Z during
   special functions C and E. So Z is HIGH (subtract) when the partial
   remainder and divisor signs match, which is the non-restoring rule.
5. **Invalid special codes.** The datasheet marks I8–5 = 1, 3, 7, 9, B, D, F
   with I4–0 = 0 as "not valid". The replica runs them as a no-op:
   - F = S + Cn, shown on Y.
   - All shift pins released.
   - WRITE HIGH.
   - Q and the sign flip-flop held.
   - Z is zero detect.
6. **I4–1 = 8 with I0 LOW** (F = 0). It is not a special function (I4 is
   HIGH), so it follows Tables 2 and 3. Table 5 marks only destination codes
   1 and 9 with it as "not valid". The replica does not single them out.
7. **Z glitches in simulation.** In special functions 0, 2, 5, 6, C and E the
   ALU reads Z. `Z_out` is therefore one continuous expression, with no
   default inside an `always` block. A transient zero-detect value would loop
   forever in an event-driven simulator, even though real gates settle.

## Carry-in in microprograms

Special functions 6, C and E subtract with S − R − 1 + Cn. For a true
subtract, Cn must be 1 exactly when Z is HIGH, so the carry-in of the LSS
follows Z on those cycles. The cascade testbench has a `CNZ` switch for this.
On a real board the Am2904 or the microprogram supplies it.

## Verification

- **Model selftest:**
  - Tables 2/4 (integer formulas) agree with Table 5 (Gi/Pi plus the
    look-ahead footnote equations) for every arithmetic row, every R, S, Cn
    and Z, at the LSS and elsewhere.
  - Microprograms on a 16-bit array, checked against Python arithmetic:
    - Unsigned and two's complement multiply, 16 × 16 → 32 (special
      functions 0, 2, 6).
    - Increment by one and by two (4).
    - Sign/magnitude ↔ two's complement in both directions (5).
    - Single-length normalize with a shift count (8).
    - Double-length normalize (A).
    - Divide (A, then 15 × C, then E).
  - Divide note: these special functions stop before AMD's final fix-up
    microinstructions, which the datasheet does not give. The test checks
    the non-restoring identity n = (Q | 1)·D + A with |A| < |D|, and it
    holds for every case tried.
- **Single slice:** 50,000 random cycles plus a 12,288-cycle sweep (every
  I × every position × 8 operand sets), compared each cycle with the model.
  Result: 0 mismatches.
- **Cascade:** 50,000 random array cycles with the microprograms mixed in,
  compared with the model. Result: 0 mismatches.
- **Mutation checks.** Seven planted bugs were each caught by both suites:
  - logic XOR Gi
  - MSS SIO3 on arithmetic 2F
  - sign compare polarity
  - +1 at every slice for increment
  - parity without SIO3
  - WRITE for destination D
  - Note 2 Y3
  
  While bringing up the testbench, a real decode bug in the RTL also showed
  up: special 5 was treated as invalid. The simulation hung on a Z loop.
- **Synthesis (ECP5, yosys):** 387 LUT4, 5 FF, 2 DPR16X4, no latches.

No third-party Am2903 Verilog was found to compare against.
