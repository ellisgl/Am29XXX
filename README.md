# AMD Am29XX / Am29XXX Chip Families in Verilog

I had Claude create Verilog modules of the old AMD Am29XX and Am29XXX family of chips. Since some things don't translate exactly in FPGA land, it should be fairly close. There are some parts that will be postfixed with `_CLK` that indicate a clocked variation, which better fits FPGA usage. The modules are also split into submodules to match the datasheets block diagrams.

Other things I had it create:
* Markdown documents with Mermaid diagrams. A lot of the available documentation are rough and/or low resolution scans.
* Logisim Evolution circuits of every built chip, so you can get an inside view of the workings.
  * Gate level for the simpler chips (Am2901, Am2902, Am2909, Am2910, Am2911, Am2964, Am29337); block level for the rest, one subcircuit per RTL submodule.
* Logisim JAR Library that has most the chips and shouldn't slow down the system, but no peeking!
  * All built chips, `_CLK` variants included: one component per chip, a Java port of its RTL. In Logisim: Project → Load Library → JAR Library → `logisim-lib/am29xxx.jar`. Build it with `make` in `logisim-lib/` (needs `LOGISIM_JAR`); `make test` runs every chip's Logisim test vectors on its component.

Not all chips are covered yet. Chips marked **[built]** have RTL, a testbench and a Python reference model, all passing. The rest have a folder and a datasheet so far. Each built chip also has a Markdown document with Mermaid diagrams (block diagram, pins, function tables), linked as [docs].

### Am29XX:
* Am2901 - 4-bit bipolar microprocessor slice **[built]** ([docs](Am2901/docs/am2901.md))
* Am2902 - High-speed look-ahead carry generator (for the Am2901/Am2903) **[built]** ([docs](Am2902/docs/am2902.md))
* Am2903 - 4-bit bipolar microprocessor "superslice": expandable register file, plus multiply, divide and normalize support **[built]** ([docs](Am2903/docs/am2903.md))
* Am2909 - 4-bit microprogram sequencer (with OR inputs) **[built]** ([docs](Am2909/docs/am2909.md))
* Am2910 - 12-bit microprogram controller (sequencer, 4K words of microcode) **[built]** ([docs](Am2910/docs/am2910.md))
* Am2911 - 4-bit microprogram sequencer (Am2909 without the OR inputs) **[built]** ([docs](Am2911/docs/am2911.md))
* Am2930 - 4-bit slice program control unit **[built]** ([docs](Am2930/docs/am2930.md))
* Am2932 - 4-bit slice program control unit / push-pop stack **[built]** ([docs](Am2932/docs/am2932.md))
* Am2940 - DMA address generator **[built]** ([docs](Am2940/docs/am2940.md))
* Am2942 - Programmable timer/counter / DMA address generator **[built]** ([docs](Am2942/docs/am2942.md))
* Am2960 - 16-bit error detection and correction (EDC) unit **[built]** ([docs](Am2960/docs/am2960.md))
  * Am2960_CLK - the Am2960 with clocked registers instead of latches, for FPGA use **[built]** ([docs](Am2960_CLK/docs/am2960_clk.md))
* Am2964 - Dynamic memory controller (16K/64K DRAMs) **[built]** ([docs](Am2964/docs/am2964.md))
  * Am2964_CLK - the Am2964 with clocked input registers and a sampled refresh counter, for FPGA use **[built]** ([docs](Am2964_CLK/docs/am2964_clk.md))

### Am29XXX:
* Am29101 - 16-bit microprocessor slice (datasheet is the CMOS Am29C101) **[built]** ([docs](Am29101/docs/am29101.md))
* Am29112 - 8-bit slice microprogram sequencer **[built]** ([docs](Am29112/docs/am29112.md))
* Am29116 - 16-bit bipolar microprocessor **[built]** ([docs](Am29116/docs/am29116.md))
* Am29117 - 16-bit microprocessor (Am29116 with two data ports) **[built]** ([docs](Am29117/docs/am29117.md))
* Am29203 - 4-bit bipolar microprocessor slice (an Am2903A plus BCD arithmetic and BCD/binary conversion) **[built]** ([docs](Am29203/docs/am29203.md))
* Am29323 - 32-bit parallel multiplier **[built]** ([docs](Am29323/docs/am29323.md))
* Am29325 - 32-bit floating-point processor **[built]** ([docs](Am29325/docs/am29325.md))
* Am29327 - Double-precision floating-point processor (datasheet is the CMOS Am29C327) **[built]** ([docs](Am29327/docs/am29327.md))
* Am29331 - 16-bit microprogram sequencer **[built]** ([docs](Am29331/docs/am29331.md))
* Am29332 - 32-bit arithmetic logic unit **[built]** ([docs](Am29332/docs/am29332.md))
* Am29334 - 64 x 18 four-port, dual-access register file **[built]** ([docs](Am29334/docs/am29334.md))
  * Am29334_CLK - the Am29334 with an edge-written RAM and clocked output registers, for FPGA use **[built]** ([docs](Am29334_CLK/docs/am29334_clk.md))
* Am29337 - 16-bit bounds checker **[built]** ([docs](Am29337/docs/am29337.md))
* Am29338 - 32-bit byte queue **[built]** ([docs](Am29338/docs/am29338.md))
  * Am29338_CLK - the Am29338 on one clock, with the RAM written on the edge, for FPGA use **[built]** ([docs](Am29338_CLK/docs/am29338_clk.md))
* Am29C660 - CMOS cascadable 32-bit error detection and correction (EDC) circuit **[built]** ([docs](Am29C660/docs/am29c660.md))
  * Am29C660_CLK - the Am29C660 with clocked registers instead of latches, for FPGA use **[built]** ([docs](Am29C660_CLK/docs/am29c660_clk.md))

Each chip folder has the same layout:
* `rtl/` - the module. The top level is the bare part name (`am2901`), and submodules are `<part>_<unit>` (`am2901_alu`).
* `tb/` - testbenches (`tb_<part>...`).
* `tools/<part>_model.py` - an independent reference model, written from the datasheet tables, that checks the RTL's trace cycle by cycle.
* `docs/` - datasheet pages plus `datasheet-notes.md`, which records every reading of an unclear spot and every place the replica differs from the original.
* `logisim/<part>.circ` - the Logisim Evolution circuit. It is generated by `tools/<part>_logisim.py` (with the shared `tools/logisim/circ.py`), so edit the generator, not the `.circ`.
* `Makefile` - `make` runs lint and all tests. `make synth FPGA=ecp5` (also `ice40`, `gowin`, `xilinx` or `generic`) runs Yosys with a timestamped log. `make logisim` regenerates the Logisim circuit and runs it in Logisim against the reference model; it needs `LOGISIM_JAR` set to the Logisim Evolution 5.1 jar, and Java.

Unclear datasheet readings we want to revisit are listed in [docs/open-issues.md](docs/open-issues.md).

Tri-state and bidirectional pins are split into `_in` / `_out` / `_oe` ports. Storage is clocked on the rising edge, except in chips whose storage is level-sensitive (no clock, or a RAM written while a clock is LOW): those (Am2960, Am2964, Am29334, Am29338, Am29C660) keep their transparent latches and asynchronous edges, as on the original. Each of them also has a `<Part>_CLK` folder: the same logic with clocked storage, for synchronous FPGA designs.

## Why?

My mind does strange things and this is the result of that. However, I figure if one person finds this useful in anyway, my tokens have been well spent. Bonus points for anything created with thess modules or for any corrections.

## External Resources:

* Datasheets: [bitsavers (trailing-edge mirror)](http://bitsavers.trailing-edge.com/components/amd/), [chipdb AMD datasheets](https://datasheets.chipdb.org/AMD/) and datasheet4u.com. See [docs/README.md](docs/README.md) for which book and pages each chip came from.
* [Ken Shirriff's Am2901 die analysis](https://www.righto.com/), used to settle an ambiguous flag equation in the Am2901 datasheet.
* [dparnell/Centurion](https://github.com/dparnell/Centurion) - Verilog Am2901, Am2909 and Am2911 from a working Centurion CPU6 reproduction. Our Am2901 matches its Am2901 cycle for cycle (outside its two documented simplifications).
* Other Am2901 implementations used for cross-checking: [Amrnasr/AM2901](https://github.com/Amrnasr/AM2901), [naominitel/amd2901](https://github.com/naominitel/amd2901), [mounirnasrallah/Amd2901_VLSI](https://github.com/mounirnasrallah/Amd2901_VLSI), [jackrarndt/AM2901](https://github.com/jackrarndt/AM2901), [Vergosss/Modern-Topics-In-Computer-Architecture-AM2901](https://github.com/Vergosss/Modern-Topics-In-Computer-Architecture-AM2901), [SilviuDairrow/Proiect_Am2901](https://github.com/SilviuDairrow/Proiect_Am2901).

## Wishlist:

* Get real parts for verification - would need time and money for that. Any takers?
* Magic VLSI layouts for modern replacements in SKY130 and GF180MCU PDKs (lol). Maybe someone will make a SoC from them?
* Someone to pay me to stop creating these AI sloprojects.
