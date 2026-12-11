# Am2922: datasheet readings

Source: `Am2922_1985-databook.pdf` (BIP85 5-203 to 5-209), with a text
layer. The block diagram, function table and pin description agree. No
reading needed judgement:

- **Multiplexer disabled (ME HIGH).** The output is "determined only by the
  polarity control bit". The function table gives Y = H after a clear
  (QPOL LOW) and Y = L with QPOL HIGH: the disabled multiplexer output is
  LOW, and the XNOR inverts it when QPOL is LOW. The block diagram draws
  exactly this: ME gates all eight ANDs.
- **Clear** is asynchronous and resets the polarity bit too. After a clear
  the output is the inverted D0.
- **The register** has no hold path of its own. The block diagram's AND-OR
  in front of each flip-flop recirculates the output while RE is HIGH. That
  is an enable, written as one in the RTL.

The only asynchronous input is CLR, an ordinary asynchronous reset on an
FPGA, so there is no `_CLK` part.

## Test results

- `make`: lint, the selftest (every function table row, all selects and
  data values), then 50000 random cycles against the model with 0
  mismatches.
- `make synth` (ECP5): 11 LUT4 and 4 flip-flops.
- `make logisim`: 4000 cycles (8000 vector rows), 0 failures.
