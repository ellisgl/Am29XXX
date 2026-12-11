# AMD Am29XX / Am29XXX Chip Families in Verilog

I had Claude create Verilog modules of the old AMD Am29XX and Am29XXX family of chips. Since some things don't translate exactly in FPGA land, it should be fairly close. Some parts have a second version postfixed with `_CLK`: a clocked variation, which better fits FPGA usage. The modules are also split into submodules to match the datasheets' block diagrams.

Other things I had it create:
* Markdown documents with Mermaid diagrams. A lot of the available documentation are rough and/or low resolution scans.
* Logisim Evolution circuits of every chip, so you can get an inside view of the workings.
  * Gate level for the simpler chips (Am2901, Am2902, Am2909, Am2910, Am2911, Am2964, Am29337); block level for the rest, one subcircuit per RTL submodule.
* Logisim JAR Library that has every chip and shouldn't slow down the system, but no peeking!
  * All chips, `_CLK` variants included: one component per chip, a Java port of its RTL. In Logisim: Project → Load Library → JAR Library → `logisim-lib/am29xxx.jar`. Build it with `make` in `logisim-lib/` (needs `LOGISIM_JAR`); `make test` runs every chip's Logisim test vectors on its component.

Every chip listed below is **[built]**: it has RTL, a testbench and a Python reference model, all passing, plus a Logisim circuit and a JAR component. Each also has a Markdown document with Mermaid diagrams (block diagram, pins, function tables), linked as [docs]. Indented entries are the `_CLK` versions.

### Am29XX:
* Am2901 - 4-bit bipolar microprocessor slice **[built]** ([docs](Am2901/docs/am2901.md))
* Am2902 - High-speed look-ahead carry generator (for the Am2901/Am2903) **[built]** ([docs](Am2902/docs/am2902.md))
* Am2903 - 4-bit bipolar microprocessor "superslice": expandable register file, plus multiply, divide and normalize support **[built]** ([docs](Am2903/docs/am2903.md))
* Am2904 - Status and shift control unit: status registers, condition code mux, shift linkage and carry-in mux for Am2901/Am2903 arrays **[built]** ([docs](Am2904/docs/am2904.md))
* Am2905 - Quad two-input open-collector bus transceiver with 3-state receiver **[built]** ([docs](Am2905/docs/am2905.md))
  * Am2905_CLK - Am2905 with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2905_CLK/docs/am2905_clk.md))
* Am2906 - Quad two-input open-collector bus transceiver with parity **[built]** ([docs](Am2906/docs/am2906.md))
  * Am2906_CLK - Am2906 with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2906_CLK/docs/am2906_clk.md))
* Am2907 - Quad bus transceiver with interface logic and parity (also the Am2908 logic) **[built]** ([docs](Am2907/docs/am2907.md))
  * Am2907_CLK - Am2907 with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2907_CLK/docs/am2907_clk.md))
* Am2909 - 4-bit microprogram sequencer (with OR inputs) **[built]** ([docs](Am2909/docs/am2909.md))
* Am2910 - 12-bit microprogram controller (sequencer, 4K words of microcode) **[built]** ([docs](Am2910/docs/am2910.md))
* Am2911 - 4-bit microprogram sequencer (Am2909 without the OR inputs) **[built]** ([docs](Am2911/docs/am2911.md))
* Am2914 - Vectored priority interrupt controller: 8 latched requests, mask register, priority encoder, status register, ripple/parallel cascading **[built]** ([docs](Am2914/docs/am2914.md))
  * Am2914_CLK - Am2914 with clocked interrupt latches, for FPGA use **[built]** ([docs](Am2914_CLK/docs/am2914_clk.md))
* Am2915 - Quad three-state bus transceiver with interface logic (Am2915A: the Am2905 with a three-state bus) **[built]** ([docs](Am2915/docs/am2915.md))
  * Am2915_CLK - Am2915A with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2915_CLK/docs/am2915_clk.md))
* Am2916 - Quad three-state bus transceiver with parity (Am2916A) **[built]** ([docs](Am2916/docs/am2916.md))
  * Am2916_CLK - Am2916A with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2916_CLK/docs/am2916_clk.md))
* Am2917 - Quad three-state bus transceiver with interface logic and parity (Am2917A) **[built]** ([docs](Am2917/docs/am2917.md))
  * Am2917_CLK - Am2917A with its receiver latches as flip-flops on DRCP, for FPGA use **[built]** ([docs](Am2917_CLK/docs/am2917_clk.md))
* Am2918 - Quad D register with standard and three-state outputs **[built]** ([docs](Am2918/docs/am2918.md))
* Am2920 - Octal D flip-flop with clear, clock enable and three-state control **[built]** ([docs](Am2920/docs/am2920.md))
* Am2921 - One-of-eight decoder with three-state outputs and polarity control **[built]** ([docs](Am2921/docs/am2921.md))
* Am2922 - Eight-input multiplexer with select and polarity control register (condition code mux for a sequencer) **[built]** ([docs](Am2922/docs/am2922.md))
* Am2930 - 4-bit slice program control unit **[built]** ([docs](Am2930/docs/am2930.md))
* Am2932 - 4-bit slice program control unit / push-pop stack **[built]** ([docs](Am2932/docs/am2932.md))
* Am2940 - DMA address generator **[built]** ([docs](Am2940/docs/am2940.md))
* Am2942 - Programmable timer/counter / DMA address generator **[built]** ([docs](Am2942/docs/am2942.md))
* Am2950 - Eight-bit bidirectional I/O port with handshake **[built]** ([docs](Am2950/docs/am2950.md))
  * Am2950_CLK - Am2950 on one clock, with the flag clears detected on CLK, for FPGA use **[built]** ([docs](Am2950_CLK/docs/am2950_clk.md))
* Am2951 - Eight-bit bidirectional I/O port with handshake, inverting **[built]** ([docs](Am2951/docs/am2951.md))
  * Am2951_CLK - Am2951 on one clock, with the flag clears detected on CLK, for FPGA use **[built]** ([docs](Am2951_CLK/docs/am2951_clk.md))
* Am2952 - Eight-bit bidirectional I/O port **[built]** ([docs](Am2952/docs/am2952.md))
* Am2953 - Eight-bit bidirectional I/O port, inverting **[built]** ([docs](Am2953/docs/am2953.md))
* Am2954 - Octal register with three-state outputs **[built]** ([docs](Am2954/docs/am2954.md))
* Am2955 - Octal register with three-state outputs, inverting **[built]** ([docs](Am2955/docs/am2955.md))
* Am2956 - Octal latch with three-state outputs **[built]** ([docs](Am2956/docs/am2956.md))
  * Am2956_CLK - Am2956 with its latches as flip-flops on CLK, for FPGA use **[built]** ([docs](Am2956_CLK/docs/am2956_clk.md))
* Am2957 - Octal latch with three-state outputs, inverting **[built]** ([docs](Am2957/docs/am2957.md))
  * Am2957_CLK - Am2957 with its latches as flip-flops on CLK, for FPGA use **[built]** ([docs](Am2957_CLK/docs/am2957_clk.md))
* Am2958 - Octal inverting buffer/line driver with three-state outputs (the Am2959 is the same, non-inverting) **[built]** ([docs](Am2958/docs/am2958.md))
* Am2960 - 16-bit error detection and correction (EDC) unit **[built]** ([docs](Am2960/docs/am2960.md))
  * Am2960_CLK - Am2960 with clocked registers instead of latches, for FPGA use **[built]** ([docs](Am2960_CLK/docs/am2960_clk.md))
* Am2964 - Dynamic memory controller (16K/64K DRAMs) **[built]** ([docs](Am2964/docs/am2964.md))
  * Am2964_CLK - Am2964 with clocked input registers and a sampled refresh counter, for FPGA use **[built]** ([docs](Am2964_CLK/docs/am2964_clk.md))
* Am2968 - Dynamic memory controller (16K/64K/256K DRAMs, four banks, refresh with scrubbing) **[built]** ([docs](Am2968/docs/am2968.md))
  * Am2968_CLK - Am2968 on one clock, for FPGA use **[built]** ([docs](Am2968_CLK/docs/am2968_clk.md))

### Am29XXX:
* Am29101 - 16-bit microprocessor slice (datasheet is the CMOS Am29C101) **[built]** ([docs](Am29101/docs/am29101.md))
* Am29112 - 8-bit slice microprogram sequencer **[built]** ([docs](Am29112/docs/am29112.md))
* Am29114 - Real-time interrupt controller for the Am29112: 8 pulse/level requests, mask and in-service registers, vectored output, cascadable **[built]** ([docs](Am29114/docs/am29114.md))
  * Am29114_CLK - Am29114 with clocked interrupt latches, for FPGA use **[built]** ([docs](Am29114_CLK/docs/am29114_clk.md))
* Am29116 - 16-bit bipolar microprocessor **[built]** ([docs](Am29116/docs/am29116.md))
* Am29117 - 16-bit microprocessor (Am29116 with two data ports) **[built]** ([docs](Am29117/docs/am29117.md))
* Am29203 - 4-bit bipolar microprocessor slice (an Am2903A plus BCD arithmetic and BCD/binary conversion) **[built]** ([docs](Am29203/docs/am29203.md))
* Am29323 - 32-bit parallel multiplier **[built]** ([docs](Am29323/docs/am29323.md))
* Am29325 - 32-bit floating-point processor **[built]** ([docs](Am29325/docs/am29325.md))
* Am29327 - Double-precision floating-point processor (datasheet is the CMOS Am29C327) **[built]** ([docs](Am29327/docs/am29327.md))
* Am29331 - 16-bit microprogram sequencer **[built]** ([docs](Am29331/docs/am29331.md))
* Am29332 - 32-bit arithmetic logic unit **[built]** ([docs](Am29332/docs/am29332.md))
* Am29334 - 64 x 18 four-port, dual-access register file **[built]** ([docs](Am29334/docs/am29334.md))
  * Am29334_CLK - Am29334 with an edge-written RAM and clocked output registers, for FPGA use **[built]** ([docs](Am29334_CLK/docs/am29334_clk.md))
* Am29337 - 16-bit bounds checker **[built]** ([docs](Am29337/docs/am29337.md))
* Am29338 - 32-bit byte queue **[built]** ([docs](Am29338/docs/am29338.md))
  * Am29338_CLK - Am29338 on one clock, with the RAM written on the edge, for FPGA use **[built]** ([docs](Am29338_CLK/docs/am29338_clk.md))
* Am29501 - Multi-port pipelined processor (Byte-Slice): 8-bit ALU, six pipeline registers and three I/O ports under 29 unencoded control bits **[built]** ([docs](Am29501/docs/am29501.md))
* Am29516 - 16 x 16-bit parallel multiplier: two's complement, unsigned or mixed, a clock per register **[built]** ([docs](Am29516/docs/am29516.md))
* Am29517 - 16 x 16-bit parallel multiplier: the Am29516 on one clock with register enables **[built]** ([docs](Am29517/docs/am29517.md))
* Am29520 - Multilevel pipeline register: four 8-bit registers as two 2-level or one 4-level pipeline, any on the output **[built]** ([docs](Am29520/docs/am29520.md))
* Am29521 - Multilevel pipeline register: the Am29520 with first-level-only loads **[built]** ([docs](Am29521/docs/am29521.md))
* Am29540 - Programmable FFT address sequencer: data and coefficient addresses for radix-2/4, DIT/DIF, in-place or not, 2 to 65,536 points **[built]** ([docs](Am29540/docs/am29540.md))
  * Am29540_CLK - Am29540 with its set-up latches as flip-flops, for FPGA use **[built]** ([docs](Am29540_CLK/docs/am29540_clk.md))
* Am29705 - 16-word by 4-bit two-port RAM with output latches (the Am2901 register file as a chip) **[built]** ([docs](Am29705/docs/am29705.md))
  * Am29705_CLK - Am29705 with the RAM written on the clock edge and output registers, for FPGA use **[built]** ([docs](Am29705_CLK/docs/am29705_clk.md))
* Am29818 - SSR diagnostics / WCS pipeline register: 8-bit pipeline register with a serial scan shadow register **[built]** ([docs](Am29818/docs/am29818.md))
* Am29C660 - CMOS cascadable 32-bit error detection and correction (EDC) circuit **[built]** ([docs](Am29C660/docs/am29c660.md))
  * Am29C660_CLK - Am29C660 with clocked registers instead of latches, for FPGA use **[built]** ([docs](Am29C660_CLK/docs/am29c660_clk.md))

Each chip folder has the same layout:
* `rtl/` - the module. The top level is the bare part name (`am2901`), and submodules are `<part>_<unit>` (`am2901_alu`).
* `tb/` - testbenches (`tb_<part>...`).
* `tools/<part>_model.py` - an independent reference model, written from the datasheet tables, that checks the RTL's trace cycle by cycle.
* Families of near-identical parts (Am2905-2907, Am2915-2917, Am2950-2953, Am2954/2955, Am2956/2957, Am29520/29521, and each chip with its `_CLK` part) share RTL blocks, one model, one testbench and one Logisim generator, kept in the first part's folder. The other folders hold their top module, Makefile, docs and Logisim circuit.
* `docs/` - datasheet pages plus `datasheet-notes.md`, which records every reading of an unclear spot and every place the replica differs from the original.
* `logisim/<part>.circ` - the Logisim Evolution circuit. It is generated by `tools/<part>_logisim.py` (with the shared `tools/logisim/circ.py`), so edit the generator, not the `.circ`.
* `Makefile` - `make` runs lint and all tests. `make synth FPGA=ecp5` (also `ice40`, `gowin`, `xilinx` or `generic`) runs Yosys with a timestamped log. `make logisim` regenerates the Logisim circuit and runs it in Logisim against the reference model; it needs `LOGISIM_JAR` set to the Logisim Evolution 5.1 jar, and Java.

Unclear datasheet readings we want to revisit are listed in [docs/open-issues.md](docs/open-issues.md).

Tri-state and bidirectional pins are split into `_in` / `_out` / `_oe` ports (open-collector pins into `_in` and a pull-down output). Storage is clocked on the rising edge, except where the original's storage is level-sensitive or has extra asynchronous edges: transparent latches, RAMs written while a clock is LOW, or edge-triggered inputs other than the clock. Those chips keep that behaviour, as on the original, and each also has a `<Part>_CLK` folder: the same logic with all storage on one clock edge, for synchronous FPGA designs. A clear that is simply asynchronous (Am2920) is kept as it is, since FPGA flip-flops have asynchronous resets.

## Why?

My mind does strange things and this is the result of that. However, I figure if one person finds this useful in any way, my tokens have been well spent. Bonus points for anything created with these modules or for any corrections.

## External Resources:

* Datasheets: [bitsavers (trailing-edge mirror)](http://bitsavers.trailing-edge.com/components/amd/), [chipdb AMD datasheets](https://datasheets.chipdb.org/AMD/) and datasheet4u.com. See [docs/README.md](docs/README.md) for which book and pages each chip came from.
* [Ken Shirriff's Am2901 die analysis](https://www.righto.com/), used to settle an ambiguous flag equation in the Am2901 datasheet.
* [dparnell/Centurion](https://github.com/dparnell/Centurion) - Verilog Am2901, Am2909 and Am2911 from a working Centurion CPU6 reproduction. Our Am2901 matches its Am2901 cycle for cycle (outside its two documented simplifications).
* Other Am2901 implementations used for cross-checking: [Amrnasr/AM2901](https://github.com/Amrnasr/AM2901), [naominitel/amd2901](https://github.com/naominitel/amd2901), [mounirnasrallah/Amd2901_VLSI](https://github.com/mounirnasrallah/Amd2901_VLSI), [jackrarndt/AM2901](https://github.com/jackrarndt/AM2901), [Vergosss/Modern-Topics-In-Computer-Architecture-AM2901](https://github.com/Vergosss/Modern-Topics-In-Computer-Architecture-AM2901), [SilviuDairrow/Proiect_Am2901](https://github.com/SilviuDairrow/Proiect_Am2901).

## Wishlist:

* Datasheets that are clean and high resolution?
* Get real parts for verification - would need time and money for that. Any takers?
* Magic VLSI layouts for modern replacements in SKY130 and GF180MCU PDKs (lol). Maybe someone will make a SoC from them?
* Someone to pay me to stop creating these AI sloprojects.
