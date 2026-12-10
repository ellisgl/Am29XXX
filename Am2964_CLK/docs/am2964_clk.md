# Am2964_CLK: clocked Am2964 dynamic memory controller

A clocked version of the Am2964 ([../../Am2964/docs/am2964.md](../../Am2964/docs/am2964.md))
for synchronous FPGA designs. The pins and logic are the Am2964's (the logic
is `../Am2964/rtl/am2964_core.v`), plus CLK. See [datasheet-notes.md](datasheet-notes.md).

## Block diagram

Each box is one RTL module (`rtl/am2964_clk_<unit>.v`, or the shared core).

```mermaid
flowchart TB
    A[/"A0-A15, RSEL0-1"/] --> lat["clk_latch x 3<br/>register with flow-through (LE)"]
    strobes[/"RFSH-bar, RASI-bar, CLR-bar"/] --> rc["clk_refresh_counter<br/>synchronous"]
    lat --> core["../Am2964 am2964_core<br/>refresh address, address mux,<br/>RAS decode, CAS buffer"]
    rc -->|"count"| core
    ctl[/"MSEL, RFSH-bar, RASI-bar, CASI-bar, TC128"/] --> core
    core --> out[/"Q0-Q7, RAS0-3-bar, CAS-bar, TC-bar"/]
    CLK[/"CLK"/] -.-> lat
    CLK -.-> rc
```

## Storage

- **Input latches:** while LE is HIGH the inputs pass straight through;
  otherwise the value captured at the last rising CLK edge with LE HIGH is
  shown. Q = LE ? D : R; R takes Q on each rising edge.
- **Refresh counter:** CLK samples RFSH-bar OR RASI-bar. A sampled
  LOW-to-HIGH change ends a refresh cycle and advances the counter at that
  edge. CLR-bar is sampled too, and clears the counter at the edge.

The strobes must be synchronous to CLK, and each LOW must span at least one
rising edge. The counter changes at the edge that sees the strobe rise, not
at the strobe itself.

## Files

| File | Contents |
|---|---|
| `rtl/am2964_clk.v` | Top |
| `rtl/am2964_clk_latch.v` | Register with flow-through path |
| `rtl/am2964_clk_refresh_counter.v` | Synchronous refresh counter |
| `logisim/am2964_clk.circ`, `tools/am2964_clk_logisim.py` | Logisim Evolution circuit (block level, one subcircuit per RTL submodule) and its generator; `make logisim` |
