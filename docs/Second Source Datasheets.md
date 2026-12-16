There might be copy and paste of errors from other whitesheets, such as "The Am2952 and Am2953 do not have on-chip flag flip-flops or handshake pins—the mention of flags in their general description is a copy-paste error from the Am2950/Am2951 datasheet."

https://datasheet4u.com/pdf/921462/AM2952.pdf
https://deramp.com/downloads/mfe_archive/050-Component%20Specifications/Cypress%20Semiconductor/1988_Cypress_CMOS_Data_Book.pdf
https://www.rsp-italy.it/Electronics/Databooks/Cypress/_contents/Cypress%20High-Performance%20Data%20Book%201995%20(919%20pp).pdf
https://datasheets.chipdb.org/IDT/BitSlice/49c402.pdf
http://bitsavers.informatik.uni-stuttgart.de/components/idt/_dataBooks/1991_IDT_SRAM_Databook.pdf
https://www.datasheetarchive.com/?q=idm2901a
https://bitsavers.trailing-edge.com/components/motorola/_catalogs/1978_Motorola_Semiconductors_The_European_Selection.pdf
https://resources.ampheo.com/static/datasheets/rochester-electronics-llc/2903afm-b.pdf
https://bitsavers.trailing-edge.com/components/signetics/_dataBooks/1991_Signetics_Master_Product_Catalog.pdf

## Checked (2026-12-15)

Used to settle open issues:
* Cypress 1988 CMOS Data Book: CY7C516/CY7C517 (Am29516/Am29517 rounding, #67).
* Cypress 1995 High-Performance Data Book: CY29FCT52T (Am2952, #82) and CY29FCT520T (Am29520, #77).
* http://bitsavers.trailing-edge.com/components/idt/_dataBooks/1990_IDT_Logic_Data_Book.pdf - IDT49C460 (pin-for-pin Am29C660 equivalent, #21, #23, #25); IDT7216/IDT7217 (Am29516/Am29517, same FT wording as AMD; output registers are "positive edge-triggered D-type" flip-flops); application note AN-32 (FIR filters with the IDT7216, FT held HIGH throughout, so nothing on changing FT, #68); IDT29FCT52/520/521; IDT39C60 (Am2960).
* http://bitsavers.trailing-edge.com/components/idt/_dataBooks/1992_IDT_High_Performance_Logic_Data_Book.pdf - the same IDT parts.
* The AMD sheets' own block diagrams settled the Am2906/2907/2916A/2917A parity (#79, #80).
* http://bitsavers.trailing-edge.com/components/amd/bitslice/1986_Am29500_Family_Handbook_Array_Processing_and_Digital_Signal_Processing.pdf - its FFT board microcode and "One-chip FFT sequencer" article settled the Am29540 shading address (#73, replica changed) and the Am29501 R/S operand sources (#69); support for the Am29501 borrow sense (#70).
* http://bitsavers.trailing-edge.com/components/amd/Am29000/1990_AMD_29K_Family_Data_Book.pdf - the Am29027 arithmetic accelerator (pp. 1-111..1-183) is the 29K version of the Am29C327 ALU (same opcodes and flag table; its Appendix C still says "Am29C327"). Settled the Am29327 shift encoding (#48, replica changed); support for #47, #53, #55, #58, #59, #61. Lead found via a GitHub search (below).
* http://bitsavers.trailing-edge.com/components/amd/bitslice/_dataSheets/1987_29114.pdf - December 1987 Rev C Am29114 sheet with switching characteristics: RESET turns the D bus off (replica changed), support for CASOUT1 (#66). Copied to Am29114/docs.
* http://bitsavers.trailing-edge.com/components/amd/bitslice/1988_AMD_Am29300_Demonstration_System_Application_Note.pdf - Am29331 interrupt cycle (#28); Am29325 flags follow F's transparent/clocked mode (#38); a reset/CIN remark (#30).

Nothing for the open issues:
* datasheet4u Am2952, IDT 49C402, Rochester 2903AFM-B: image-only scans.
* 1991 IDT SRAM Databook: lists the logic parts in its index only.
* Motorola 1978 European Selection: MC2901/MC2911 only. Signetics 1991 catalog and 1984 Bipolar LSI manual: 2901, 2960, 2964, 2970 only.
* AMD 1978 Schottky book: Am26S10/11 are only "bus compatible" with the Am2905-2907.
* datasheetarchive.com link: a search page, no datasheet.
* AMD 1986 Am2968A sheet (bitsavers amd/_dataSheets): no counter carries drawn (#78). AMD 1981 Am2960 Series Dynamic Memory Support Handbook: predates the Am2968.
* The other AMD single sheets in bitsavers amd/bitslice/_dataSheets (1984/1986 Am29325, 1986 Am29203, 29331, 29334, 29337, 29C323; 1987 Am29332, 29338, 29501A, 29C327, 29C331, 29C334; 1988 Am29C516, 29C660): image-only scans (OCR'd); their wording matches the data books already used.
* Already the project's sources, nothing more: AMD 1985 Am29300 Family Handbook, 1987 Am29332 Instruction Manual, 1988 Am29C300/29300 Data Book.

Second sources still worth finding: TRW MPY016K (Am29516 FT), and any equivalents of the Am29323, Am29325, Am29327, Am29331/332/334/337/338, Am29114, Am29501 or Am29540.

GitHub search (2026-12-15): code and repository searches for every open part
found no projects that use the real chips (no schematics, microcode or
emulators). The one hit, hevangel/ai_hw_engineer (design/amd_am29xxx), is
another set of models written from the same data books, so it can't settle
anything itself; its Am29C327 notes pointed to the Am29027 above.

## Die shots (checked 2026-12-15)

Looked for die photos of the parts with open issues:
* siliconpr0n.org (map index via the Wayback Machine; the live site blocks scripts): AMD Am2903ADC, Am2903DC, Am2910ADC, Am2960DC-B and Am2964BPC only. Nothing in its IDT, Cypress, TMC, Rochester, Signetics, MMI or Soviet folders for these parts.
* CPU Graveyard (https://happytrees.org/dieshots/, all 1525 pages listed): AMD Am29116A and **AMD Am29203** (https://happytrees.org/dieshots/AMD_-_Am29203, Pauli Rautakorpi, CC BY 3.0). The Am29203 image is a 2709 x 2160 overview of the top metal: the blocks are visible, but not the transistors or wiring, so it can't settle #5-#9.
* Zeptobars, chipdb.org: Soviet 1804-series copies of the Am2901/Am2903 only.

None of the open questions can be answered from a die photo found so far. That would need high-magnification, stitched (ideally delayered) images of the specific part.

## Soviet copies (checked 2026-12-15)

Equivalence tables (https://www.ecworld.ru/support/ssf/K1804.htm,
https://www.rlocman.ru/comp/koz/adv/advh2.htm) list Soviet copies only for the
Am2900 family (K1804 series) and some multipliers (K1802 series). The ones
touching parts with open issues:
* 1804ИР3 = Am2950 (#81). Descriptions found online (student design reports)
  only restate AMD's text: RFLA "positive edge" clears FLA, writing sets it.
  Nothing on a clear and a set in the same step.
* 1802ВР5 = TRW MPY016HJ (the Am29516's TRW equivalent, #68). Pin lists call
  pin 65 the "product register transparency control" (CORGP, the FT pin);
  no description of whether the registers still load.
* Others in the series (1804ВА3 = Am2916, 1804ВМ1 = Am29116, 1804ИР4 =
  Am29705, 1804ВЖ1-3 = Am2960/61/62, 1804ВТ1-3 = Am2964/65/66) have no open
  issues.
No Soviet copies were found of the Am29203, Am29300 family (29323-29338),
Am29114, Am29501, Am29516/517, Am29520, Am29540, Am2968 or Am29C660. Full
Soviet data sheets (TU documents) and handbooks such as Mursaev's
"Mikroprotsessornye komplekty povyshennogo bystrodeystviya" weren't found online.

## Retro computing forums (checked 2026-12-15)

Searched VCFed, classiccmp/cctalk, EEVblog, anycpu.org,
retrocomputingforum.com, hackaday.io and zx-pk.ru (Russian, for the
1804ИР3/1802ВР5) for the parts with open issues. No forum thread was found
that discusses any of them in enough detail to help. The hits are part
lists, classiccmp posts on the 29116, 29501 and 2903/29203 at the overview
level (the 29501 as a byte slice meant to pair with the 29516/7), and
hackaday.io bit-slice builds
using the Am2900 parts (2901/2909/2910), not the later ones.

One lead came out of the searches:
AMD's *1990 Dynamic Memory Design Data Book/Handbook*
(http://bitsavers.org/components/amd/_dataBooks/1990_AMD_Dynamic_Memory_Design_Handbook_and_Data_Book.pdf).
Its Am2968A sheet (Rev. D) is no more specific about the refresh counters
than the 1986 one, but its Am29C668 sheet (p. 6-241) says the row counter
feeds the column counter's low bit and the column counter feeds the bank
counter's. That is the order the Am2968 replica uses (#78, comment only:
it is the successor's sheet, not the Am2968's).
