# Am2968: datasheet readings

Source: `Am2968_1985-databook.pdf` (preliminary), with a text layer. Table 1
and the Address, RAS and CAS Output Function Tables define the outputs
completely; the replica transcribes them.

- **Refresh counter order.** The datasheet says the counters "are advanced
  at the HIGH-to-LOW transition of RASI". It does not say how the row,
  column and bank counters chain in scrubbing mode. The replica steps the
  row counter every cycle, the column counter when the row counter wraps,
  and the bank counter when both wrap. Every word is then scrubbed once
  per 512 × 512 × 4 cycles, and every row is refreshed every 512 cycles.
  Refresh without scrubbing steps only the row counter. Listed in
  [../../docs/open-issues.md](../../docs/open-issues.md).
- **Clear Refresh Counter** clears all three counters on RASI's HIGH-to-LOW
  transition, as the table says. Read/Write leaves the counters alone.
- **CS** only blocks Read/Write ("the device will not enter the Read/Write
  mode"). The tables give Q = 0 and all RAS and CAS HIGH for Read/Write
  with CS HIGH, and the other modes unchanged.
- **OE** puts every output (Q, RAS, CAS) in high impedance. The replica
  shows this as one `OUT_oe`.
- The **CNTR1-CNTR0** of the CAS table are the bank counter.

The input latches are level sensitive and the counters are clocked by RASI,
so there is an [Am2968_CLK](../../Am2968_CLK/docs/am2968_clk.md) on one
clock.

## Test results

- `make`: lint, the selftest (read/write, refresh, a scrub across a bank
  wrap, CS and OE), then 50000 random settled lines against the model: 0
  mismatches. The testbench starts the counters at row 1F0, column 1FF, so
  the bank counter steps during the run.
- `make synth` (ECP5): 87 LUT4, 10 CCU2C, 20 flip-flops and 20 latch bits.
- `make logisim`: 3000 lines (12000 vector rows), 0 failures.
