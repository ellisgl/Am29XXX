# Am2950_CLK: one-clock Am2950

The [Am2950](../../Am2950/docs/am2950.md) on one clock, CLK. CPR and CPS are gone:
at each rising CLK edge R loads while CER is LOW and S loads while CES is
LOW, and each sets its flag. CLRR and CLRS are levels sampled on CLK. A flag
clears at the edge where its CLR is first seen HIGH, which detects the
rising edge the Am2950 clears on. A clear wins over a set at the same edge.
The buses and outputs are the Am2950's.

```mermaid
flowchart LR
    CLK[/"CLK"/] --> R["R register<br/>CER"]
    CLK --> S["S register<br/>CES"]
    CLK --> f["clk_flag x2<br/>CE, CLR edge"]
    f --> F[/"FR, FS"/]
```

| File | Contents |
|---|---|
| `rtl/am2950_clk.v` | Top |
| `rtl/am2950_clk_flag.v` | Flag with CLR edge detect on CLK |
| `../Am2950/rtl/am2950_register.v`, `../Am2950/rtl/am2950_output.v` | Registers and bus outputs |
| `../Am2950/tools/am2950_model.py` | Family model (`check ... 2950 clk`) |
| `logisim/am2950_clk.circ`, `tools/am2950_clk_logisim.py` | Logisim Evolution circuit; `make logisim` |
