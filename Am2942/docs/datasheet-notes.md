# Am2942 replica: datasheet notes and decisions

Source: `Am2942_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-279..5-290). Figure 4, the function table, was
read from the page image (page 6 of the PDF).

## What the Am2942 is

The Am2942 is the 22-pin Am2940. It keeps the same registers, control modes
(Figure 1), carries and DONE logic, and adds a timer/counter instruction
group. The differences:

- **No address pins.** The data multiplexer output (Y0–Y7) is driven onto
  D0–D7 whenever OED is LOW, whatever the instruction. The address leaves
  the chip on the DATA lines.
- **I3** selects the DMA group (0–7, the Am2940's instructions) or the
  timer/counter group (8–F).
- **IE** HIGH disables I0–I2 (not I3). The chip then acts as ENABLE
  COUNTERS. The multiplexer shows the address counter when I3 is LOW and the
  word counter when I3 is HIGH.
- **Instructions 8–F** enable whichever counter they do not load or
  reinitialize. A T/C program can read, load or restart one counter while
  the other keeps counting.
- **The multiplexer output** is defined for every instruction:

  | Output | Instructions |
  |---|---|
  | Forced HIGH (FF) | 0, 6, E |
  | Control register | 1, 8 |
  | Word counter | 2, 5, A, D, F |
  | Address counter | 3, 4, 7, 9, B, C |

## Files

| File | Contents |
|---|---|
| `rtl/am2942.v` | Top: the Am2940 blocks (`../Am2940/rtl`) with the Am2942 decoder |
| `rtl/am2942_decoder.v` | Instruction decoder (Figure 4) |
| `tb/tb_am2942.v` | `NS` chips: 1, or 2 for 16 bits (carries rippled, DONE wired-AND) |
| `tools/am2942_model.py` | Figure 4 transcribed as data, run on the slice engine in `../Am2940/tools/am2940_model.py` |

The RTL stands alone. Only the model reaches into ../Am2940, for the
Figure 1 engine.

## Pins

| Pin | Port | Notes |
|---|---|---|
| I0–I3, IE | `I[3:0]`, `IE_n` | |
| D0–D7 | `D_in`, `D_out`, `D_oe` | `D_out` is the multiplexer output; `D_oe = ~OED_n` |
| ACI, ACO, WCI, WCO | `ACI_n`, `ACO_n`, `WCI_n`, `WCO_n` | Active LOW |
| DONE | `DONE_out` | Open collector; wire-AND between chips |

## Decisions and readings

1. **ENABLE in mode 2.** Rows 8–F of Figure 4 say the word counter is
   enabled in all four modes. Figure 1 and the architecture text say the
   word counter is disabled (holds) in mode 2, and rows 7 and "instruction
   disable" split out mode 2 to show this. The replica therefore never
   counts the word counter in mode 2. It can still be loaded or
   reinitialized in mode 2.
2. **The control register output** (instructions 1 and 8) drives Y3–Y7
   HIGH, as the text says for instruction 1. Figure 4 does not say this for
   instruction 8, but it uses the same multiplexer input.
3. **No guard on the DATA lines.** The chip does nothing to stop OED being
   LOW during a load: the multiplexer output is driven anyway. That is the
   microprogram's job. The replica drives D_out and leaves the choice to the
   caller, through D_oe.
4. **Same readings as the Am2940:**
   - the ACO/WCO terminal counts (`../Am2940/docs/datasheet-notes.md`);
   - DONE taken per byte and wired-AND;
   - mode-dependent instructions use the mode before the edge;
   - no reset.

## Verification

- **Model selftest.**
  - Figure 4 rows 0–7 equal the Am2940's Table I (Note 2).
  - Both "instruction disable" rows equal ENABLE COUNTERS.
  - 240 complete 16-bit DMA transfers on two chips, all modes, up and down,
    counting with IE HIGH, with the address read off the DATA lines.
  - 50 mode-3 timer runs: LOAD WORD COUNT T/C with −N, count with READ
    WORD COUNTER T/C, WCO must fall on count N, and REINITIALIZE WORD
    COUNTER restarts an identical second period.
- **Simulation.** Compared each cycle with the model, with 0 mismatches:
  - one chip, 50,000 random cycles
  - two-chip cascade, 50,000 random cycles

  The streams hit ACO, WCO and DONE over a thousand times each.
- **Planted bugs.** Seven were planted and all were caught:
  - disabled-with-I3-HIGH shows AC
  - LOAD ADDRESS shows AC
  - REINITIALIZE ADDRESS COUNTER missing
  - WRITE CONTROL REGISTER T/C holds WC
  - LOAD WORD COUNT T/C holds AC
  - IE HIGH doesn't count
  - OED gated by IE
- **Synthesis (ECP5, yosys).** 135 LUT4, 16 CCU2C, 35 FF, no latches.
- No third-party Am2942 Verilog was found to compare against.
