# Am29705: datasheet readings

Source: `Am29705_1983-databook.pdf` (BIP83 574-585), the Am29705 / Am29705A /
Am29707 data sheet, with a text layer.

- **A-LO** "forces the outputs of the A-port latches LOW independent of the
  Latch Enable or A address". "Once the A latches are forced LOW, they
  remain LOW independent of the A-LO input if the latches are closed." The
  replica reads this as a clear of the latch: with LE LOW, the latch stays
  LOW after A-LO returns HIGH.
- **Write-through.** The write control table gives "A data (A ≠ B)" and
  "Input Data (A = B)" for the A port during a write, and input data for the
  B port. A word being written reads as the data being written.
- **Level write.** The RAM is written while both write enables are LOW; the
  word follows D. As with the Am29334, the testbench applies each line in
  an order that the setup and hold times allow:
  1. End the write and close any latch that closes.
  2. Change the addresses, data and the other controls.
  3. Start the write.

  The model settles each line as one static state.
- **The edge-triggered connection** (WE1 = LE = clock) is what the
  selftest exercises: reads in the clock's HIGH half, writes in the LOW
  half while the latches hold the operands, as a register file.
- The Am29705A is the same circuit, faster. The **Am29707** has separate
  ALE and WE/BLE latch enables and is not built.

## Test results

- `make`: lint, the selftest (5000 register-file cycles and A-LO), then
  50000 random input states against the model, outputs and the whole RAM:
  0 mismatches.
- `make synth` (ECP5): 299 LUT4. The 64 RAM bits and 8 latch bits are
  latches, mapped into LUTs. `../Am29705_CLK` is the FPGA version.
- `make logisim`: 3000 states (9000 vector rows), 0 failures.
