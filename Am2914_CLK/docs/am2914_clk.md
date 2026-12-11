# Am2914_CLK: clocked Am2914 vectored priority interrupt controller

A clocked version of the Am2914 ([../../Am2914/docs/am2914.md](../../Am2914/docs/am2914.md))
for synchronous FPGA designs. The pins and the logic are the Am2914's (the
logic is `../Am2914/rtl/am2914_core.v` and its blocks). Only the interrupt
latches differ. See [datasheet-notes.md](datasheet-notes.md).

## Storage element

The eight level-sensitive latches become `am2914_clk_intr_latches`: a
register CATCH that stands in for the latches, and the INR register as
before. Both load on the rising CP edge.

```mermaid
flowchart LR
    P[/"NOT P"/] --> lb{"LB?"}
    CATCH["CATCH<br/>(rising CP)"] --> keep["AND NOT CLR"]
    CLR[/"CLR"/] --> keep
    keep --> or["OR NOT P"]
    P --> or
    or --> lb
    lb -->|"lat"| CATCH
    lb -->|"lat AND NOT CLR"| INR["INR<br/>(rising CP)"]
```

lat = LB ? NOT P : NOT P | (CATCH & NOT CLR). CATCH takes lat and INR takes
lat & NOT CLR on each rising CP edge.

## Block diagram

```mermaid
flowchart TB
    P[/"P0-7, LB"/] --> lat["clk_intr_latches<br/>CATCH, INR"]
    lat -->|"INR"| core["../Am2914 am2914_core<br/>decode, mask, priority encoder,<br/>status, vector hold, clear,<br/>group enable, request"]
    core -->|"CLR"| lat
    IN[/"I0-3, IE, M, S, ID, GAR, GE"/] --> core
    core --> OUT[/"M, S, V, IR, PD, RD, GAS, GS, SO"/]
    CP[/"CP"/] -.-> lat
    CP -.-> core
```

## Files

| File | Contents |
|---|---|
| `rtl/am2914_clk.v` | Top (module `am2914_clk`): the clocked latches and the Am2914 core |
| `rtl/am2914_clk_intr_latches.v` | Clocked interrupt latches |
| `../Am2914/rtl/am2914_*.v` | The core and its blocks (all but `am2914.v` and `am2914_intr_latches.v`) |
| `tools/am2914_clk_model.py` | Wrapper around the Am2914 reference model |
| `logisim/am2914_clk.circ`, `tools/am2914_clk_logisim.py` | Logisim Evolution circuit and its generator; `make logisim` |
