# Am2960_CLK: clocked Am2960 error detection and correction unit

A clocked version of the Am2960 ([../../Am2960/docs/am2960.md](../../Am2960/docs/am2960.md))
for synchronous FPGA designs. The pins and logic are the Am2960's (the logic
is `../Am2960/rtl/am2960_core.v`); only the storage differs, and the CLK pin
is added. See [datasheet-notes.md](datasheet-notes.md).

## Storage element

Each of the four transparent latches becomes `am2960_clk_latch`: a register
with a flow-through path. While the enable is HIGH the output follows the
input combinationally, as the latch would; otherwise it shows the value
captured at the last rising CLK edge with the enable HIGH. There are no
latches, no combinational loops and no added latency.

```mermaid
flowchart LR
    D[/"D"/] --> mux{"EN?"}
    R["register R<br/>(rising CLK)"] --> mux
    mux --> clr{"CLR?"}
    zero[/"0"/] --> clr
    clr --> Q[/"Q"/]
    clr -->|"captured each CLK"| R
```

Q = CLR ? 0 : (EN ? D : R); R takes Q on each rising edge of CLK.

## Block diagram

```mermaid
flowchart TB
    DATA[/"DATA0-15 in"/] --> dil["clk_latch: Data Input<br/>(LE IN, cleared in Initialize)"]
    DATA --> dl["clk_latch: Diagnostic (LE DIAG)"]
    CB[/"CB0-6"/] --> cl["clk_latch: Check Bit<br/>(LE IN, open in CODE ID 011)"]
    dil --> core["../Am2960 am2960_core<br/>control, check bits, syndrome,<br/>detect, correct"]
    cl --> core
    dl --> core
    core --> SC[/"SC0-6, ERROR-bar, MULT ERROR-bar"/]
    core --> dol["clk_latch: Data Output (LE OUT)"]
    dol --> DOUT[/"DATA0-15 out"/]
    CLK[/"CLK"/] -.-> dil
    CLK -.-> cl
    CLK -.-> dl
    CLK -.-> dol
```

## Pins

As the Am2960, plus `CLK` (in, 1 bit). Drive the latch enables and data
synchronously to CLK.

## Difference from the chip

With the enables and data synchronous to CLK it behaves cycle for cycle like
the chip. The one difference: a Diagnostic Latch change seen before LE DIAG
opens (a glitch the chip itself can't avoid) — see the notes.

## Files

| File | Contents |
|---|---|
| `rtl/am2960_clk.v` | Top |
| `rtl/am2960_clk_latch.v` | Register with flow-through path |
| `tb/tb_am2960_clk.v`, `tb/tb_am2960_clk_cascade.v` | Testbenches |
| `logisim/am2960_clk.circ`, `tools/am2960_clk_logisim.py` | Logisim Evolution circuit (block level, one subcircuit per RTL submodule) and its generator; `make logisim` |
