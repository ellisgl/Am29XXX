# Am29C660_CLK: clocked Am29C660 EDC

The Am29C660 ([../../Am29C660/docs/am29c660.md](../../Am29C660/docs/am29c660.md))
with clocked storage for synchronous FPGA designs: the same pins plus CLK.
See [datasheet-notes.md](datasheet-notes.md).

Each of the four latches (Data Input, Check Bit Input, Diagnostic, Data
Output) becomes `am29c660_clk_latch`, a register with a flow-through path:
while the enable is HIGH the output follows the input combinationally;
otherwise it shows the value captured at the last rising CLK edge with the
enable HIGH. The logic between them is `../Am29C660/rtl/am29c660_core.v`.

## Block diagram

```mermaid
flowchart TB
    DATA[/"DATA0-31 in"/] --> dil["clk_latch: Data Input (LE IN)"]
    DATA --> dl["clk_latch: Diagnostic (LE DIAG)"]
    CB[/"CB0-7"/] --> cl["clk_latch: Check Bit Input (LE IN)"]
    dil --> core["../Am29C660 am29c660_core"]
    dl --> core
    cl --> core
    CB --> core
    core --> SC[/"SC0-7, ERROR-bar, MULT ERROR-bar"/]
    core --> dol["clk_latch: Data Output (LEOUT/GENERATE-bar)"]
    dol --> DOUT[/"DATA0-31 out"/]
    CLK[/"CLK"/] -.-> dil
    CLK -.-> dl
    CLK -.-> cl
    CLK -.-> dol
```

Storage element: Q = CLR ? 0 : (EN ? D : R); R takes Q on each rising edge.

## Files

| File | Contents |
|---|---|
| `rtl/am29c660_clk.v` | Top |
| `rtl/am29c660_clk_latch.v` | Register with flow-through path |
| `logisim/am29c660_clk.circ`, `tools/am29c660_clk_logisim.py` | Logisim Evolution circuit (block level, one subcircuit per RTL submodule) and its generator; `make logisim` |
