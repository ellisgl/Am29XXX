# Am2940 replica: datasheet notes and decisions

Source: `Am2940_1985-databook.pdf` (AMD 1985 Bipolar Microprocessor Logic
and Interface databook, pp. 5-268..5-278).

## Files

| File | Contents |
|---|---|
| `rtl/am2940.v` | Top: wires the blocks of the block diagram (the blocks are shared with the Am2942) |
| `rtl/am2940_address_counter.v` | Address counter with its input multiplexer |
| `rtl/am2940_control_register.v` | Control register |
| `rtl/am2940_data_mux.v` | Data multiplexer |
| `rtl/am2940_decoder.v` | Instruction decoder (Table I) |
| `rtl/am2940_register.v` | Eight-bit register: the address register and the word count register |
| `rtl/am2940_transfer_complete.v` | Transfer complete circuitry (Figure 1) |
| `rtl/am2940_word_counter.v` | Word counter with its input multiplexer |
| `tb/tb_am2940.v` | `NS` slices: 1, or 2 for a 16-bit address and count (carries rippled, DONE wired-AND) |
| `tools/am2940_model.py` | Independent model: Table I and Figure 1 as data, cascade built from per-slice instances. `Slice(table)` also runs the Am2942 model |

`make` runs lint, the one-slice test and the two-slice cascade.
`make synth` writes a timestamped log.

## Pins

| Pin | Port | Notes |
|---|---|---|
| I0–I2 | `I[2:0]` | 0 WRCR, 1 RDCR, 2 RDWC, 3 RDAC, 4 REIN, 5 LOAD, 6 LDWC, 7 ENCT |
| D0–D7 | `D_in`, `D_out`, `D_oe` | Driven only by the three read instructions |
| A0–A7 | `A`, `A_oe` | Always the address counter; `A_oe = ~OEA_n` |
| ACI, ACO, WCI, WCO | `ACI_n`, `ACO_n`, `WCI_n`, `WCO_n` | Active LOW, as on the pins |
| DONE | `DONE_out` | Open collector: LOW pulls the line LOW. Wire-AND the slices |

To cascade, wire ACO_n → ACI_n and WCO_n → WCI_n of the next slice, and tie
the DONE lines together. Tie the LSS's ACI_n and WCI_n LOW to count every
ENABLE COUNTERS cycle (or drive them from a microcode CNT bit, as in the
datasheet's Figure 3).

## Decisions and readings

1. **Carry outputs.** The datasheet does not define ACO/WCO in words. The
   combinational-delay table lists ACI → ACO and WCI → WCO/DONE paths, but
   no path from the instruction inputs. So the carries do not depend on the
   instruction. The replica uses:
   - **ACO** is LOW when ACI is LOW and the address counter is at its
     terminal count: FF counting up (CR2 LOW), 00 counting down.
   - **WCO** is LOW when WCI is LOW and the word counter is at its terminal
     count: 00 in mode 0 (counts down), FF in modes 1 and 3 (count up).
   - **WCO in mode 2** stays HIGH, because the word counter holds in that
     mode.
2. **DONE** (Figure 1) is combinational on the current counters. Each slice
   compares only its own byte, and WCI chooses between the two printed
   conditions:
   - mode 0: WC = 1 / WC = 0
   - mode 1: WC + 1 = WCR / WC = WCR
   - mode 2: WC = AC
   - mode 3: always LOW

   With WCI chained from the lower slice's WCO, the wired-AND gives the right
   16-bit answer. The selftest checks this with complete transfers.
3. **READ CONTROL REGISTER** puts CR on D0–D2 with D3–D7 HIGH (Table I,
   Note 1).
4. **Mode-dependent instructions use the control mode before the edge.**
   WRITE CONTROL REGISTER changes the mode for the next cycle.
5. **No reset**, because the chip has none. The testbench starts from zero.

## Verification

- **Model selftest.**
  - Table I consistency: reads change nothing, only WRCR writes CR, and only
    reads drive the data lines.
  - Complete 16-bit DMA transfers on two slices: 320 transfers covering all
    four modes, up and down, with lengths 1–599. Each must produce exactly
    the expected address sequence and stop on DONE (or on WCO in mode 3) at
    the right word.
- **Simulation.** Compared each cycle with the model, with 0 mismatches:
  - one slice, 50,000 random cycles
  - two-slice cascade, 50,000 random cycles

  The streams hit ACO, WCO and DONE hundreds of times each.
- **Planted bugs.** Six were planted and all were caught:
  - mode 0 DONE ignores WCI
  - mode 1 DONE ignores WCI
  - REINITIALIZE in mode 1 restores WC
  - mode 2 word counter counts
  - ACO ignores the count direction
  - RDCR drives D3–D7 LOW
- **Synthesis (ECP5, yosys).** 145 LUT4, 16 CCU2C, 35 FF, no latches.
- No third-party Am2940 Verilog was found to compare against.
