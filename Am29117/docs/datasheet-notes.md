# Am29117 datasheet notes and design decisions

Source: `Am29117_datasheet.pdf` (AMD, preliminary, 35 pages, chipdb
`29116/amd_Am29117.pdf`). It is a scan with no text layer, so it was read
through OCR (tesseract, 300 dpi) and the page images.

## Same as the Am29116

The general description says the Am29117's "architecture and instruction
set are identical to the Am29116's except for the I/O bus structure". The
replica therefore reuses the Am29116 replica's core
(`../Am29116/rtl/am29116_core.v`) and its reference model
(`../Am29116/tools/am29116_model.py`).

To check that claim, the instruction tables of both datasheets were OCRed
and compared by (opcode, mnemonic) pair: 99 pairs match, and every pair
found in only one datasheet was checked by hand and is an OCR misread of the
same entry (for example "4111 NEG" for "1111 NEG"). The Am29116 replica's
datasheet readings (`../Am29116/docs/datasheet-notes.md`) apply here too.

## The difference: separate D and Y ports

| Am29116 | Am29117 |
|---|---|
| Y0-Y15 bidirectional. With OEy HIGH they are inputs to the data latch | Y0-Y15 output only, enabled by OEy LOW |
| No D port | D0-D15 input, feeding only the data latch |

Pin description: "DLE: when DLE is HIGH, the 16-bit data latch is transparent
and is latched when DLE is LOW." (OCR reads this as "when OEy is HIGH", but
the functional description says "the latch is transparent when the DLE input
is HIGH".) The Am29117 latch never sees the chip's own output, so the
Am29116's own-output case (`am29116_dle.v`) does not arise.

## Files

| File | Contents |
|---|---|
| `rtl/am29117.v` | Top: the Am29116 core, the D-port data latch, Y_oe |
| `rtl/am29117_dle.v` | Data latch on the D port (Figure 1 "D-LATCH") |
| `tb/tb_am29117.v` | Whole-chip test against the model |
| `tools/am29117_model.py` | Runs the Am29116 model with its data latch fed from D |

The data latch is a register with a bypass, as on the Am29116: transparent
while DLE is HIGH, holding the value from the last rising edge of CP with DLE
HIGH. That matches the latch when DLE changes in step with CP.

## Tests

- **`make top`.** 50,000 random cycles, then all 65,536 instruction words
  (76,377 cycles with the immediate-data cycles). 0 mismatches. OEy is
  random and independent of DLE, so the tests would catch a latch that
  depended on OEy, as the Am29116's does.
- **Planted bugs.** 6 of 6 caught: latch bypass removed, latch loading with
  DLE LOW, latch never holding, Y_oe inverted, latch gated by OEy, a data-latch
  bit lost in the core.
- **`make synth` (ECP5).** 1764 LUT4, 57 FF, 9 CCU2C, 8 TRELLIS_DPR16X4, no
  latches.
