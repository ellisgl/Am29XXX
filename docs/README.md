# Am29XXX datasheet sources

The full databooks live in `docs/databooks/`. Each chip folder's `docs/`
holds the pages cut from them, plus any standalone datasheet found.
Page numbers are PDF page numbers in the source book.

## Source books

| Short | File | From |
|---|---|---|
| BIP85 | `1985_AMD_Bipolar_Microprocessor_Logic_and_Interface.pdf` (1230 pp) | bitsavers `components/amd/_dataBooks/` |
| H85 | `1985_AM29300_Family_Handbook.pdf` (129 pp) | bitsavers `components/amd/bitslice/` |
| B88 | `1988_AMD_32-Bit_Microprogrammable_Products_Am29C300_29300_Data_Book.pdf` (691 pp) | bitsavers `components/amd/bitslice/` |
| BIP83 | `1983_AMD_Bipolar_Microprocessor_Logic_and_Interface.pdf` (1226 pp) | bitsavers `components/amd/_dataBooks/` |
| DM90 | `1990_AMD_Dynamic_Memory_Design_Handbook_and_Data_Book.pdf` (579 pp) | bitsavers `components/amd/_dataBooks/` |
| F79 | `1979_AMD_2900family.pdf` (524 pp, scan only, no text layer) | bitsavers `components/amd/bitslice/` |

bitsavers.org refuses scripted downloads; the files came from the mirror
http://bitsavers.trailing-edge.com/. Standalone sheets came from
https://datasheets.chipdb.org/AMD/ and datasheet4u.com.
chipdb `293xx/1988_29C3xx_Series.pdf` is another scan of B88 with no text
layer, so it was not kept.

## Per chip

| Chip | File(s) | Source |
|---|---|---|
| Am2901 | `Am2901B-C_1985-databook.pdf`; `Am2901B-C_datasheet.pdf` | BIP85 230–247; chipdb `290x/amd-2901b-c.pdf` |
| Am2902 | `Am2902A_1985-databook.pdf` | BIP85 248–253 |
| Am2903 | `Am2903A_1985-databook.pdf` | BIP85 254–276 |
| Am2909 | `Am2909A-2911A_1985-databook.pdf` (shared sheet) | BIP85 322–337 |
| Am2910 | `Am2910A_1985-databook.pdf` | BIP85 395–412 |
| Am2911 | `Am2909A-2911A_1985-databook.pdf` (shared sheet) | BIP85 322–337 |
| Am2930 | `Am2930_1985-databook.pdf` | BIP85 474–485 |
| Am2932 | `Am2932_1985-databook.pdf` | BIP85 486–496 |
| Am2940 | `Am2940_1985-databook.pdf` | BIP85 497–507 |
| Am2942 | `Am2942_1985-databook.pdf` | BIP85 508–519 |
| Am2960 | `Am2960-2960A_1985-databook.pdf`; `Am2960_1987-datasheet.pdf` | BIP85 112–150; bitsavers `_dataSheets/1987_2960.pdf` |
| Am2964 | `Am2964B-C_1985-databook.pdf` | BIP85 159–172 |
| Am29101 | `Am29C101_datasheet_Apr87.pdf` (**CMOS Am29C101**) | datasheet4u.com `pdf/921460/AM29C101.pdf` (same 1987 scan as chipdb `290x/29C101_dataSheet_Apr87.pdf`, but with a text layer) |
| Am29112 | `Am29112_1985-databook.pdf` | BIP85 603–618 |
| Am29116 | see `Am29116/docs/datasheet-notes.md` | |
| Am29117 | `Am29117_datasheet.pdf` | chipdb `29116/amd_Am29117.pdf` |
| Am29203 | `Am29203_1985-databook.pdf` | BIP85 565–583 |
| Am29323 | `Am29323_1985-Am29300-handbook.pdf`; `Am29C323_1988-databook.pdf` | H85 46–51; B88 266–288 |
| Am29325 | `Am29325_1988-databook.pdf`; `Am29C325_1988-databook.pdf` | B88 289–342; B88 343–397 |
| Am29327 | `Am29C327_1988-databook.pdf` (**CMOS Am29C327**) | B88 398–446 |
| Am29331 | `Am29331_1988-databook.pdf` | B88 128–162 |
| Am29332 | `Am29332_1988-databook.pdf` | B88 163–200 |
| Am29334 | `Am29334_1988-databook.pdf` | B88 201–215 |
| Am29337 | `Am29337_1988-databook.pdf` | B88 231–241 |
| Am29338 | `Am29338_1988-databook.pdf` | B88 242–265 |
| Am29C660 | `Am29C660_1990-databook.pdf` (CMOS cascadable 32-bit EDC; replaces the Am29360, see below) | DM90 398–430 |
| Am2904 | `Am2904_1985-databook.pdf` | BIP85 277–293 |
| Am2905 | `Am2905_1985-databook.pdf` | BIP85 294–301 |
| Am2906 | `Am2906_1985-databook.pdf` | BIP85 302–309 |
| Am2907 | `Am2907-2908_1985-databook.pdf` | BIP85 310–321 |
| Am2914 | `Am2914_1985-databook.pdf` | BIP85 351–359 |
| Am2914 | `Am2914_1983-databook-and-appnotes.pdf` (detailed logic description, application notes) | BIP83 311–342 |
| Am2915 | `Am2915A_1985-databook.pdf` | BIP85 360–366 |
| Am2916 | `Am2916A_1985-databook.pdf` | BIP85 367–374 |
| Am2917 | `Am2917A_1985-databook.pdf` | BIP85 375–382 |
| Am2918 | `Am2918_1985-databook.pdf` | BIP85 383–394 |
| Am2920 | `Am2920_1985-databook.pdf` | BIP85 420–425 |
| Am2921 | `Am2921_1985-databook.pdf` | BIP85 426–431 |
| Am2922 | `Am2922_1985-databook.pdf` | BIP85 432–438 |
| Am2950, Am2951 | `Am2950-2951_1985-databook.pdf` (shared sheet) | BIP85 538–547 |
| Am2952, Am2953 | `Am2952-2953_1985-databook.pdf` (shared sheet) | BIP85 548–554 |
| Am2954, Am2955 | `Am2954-2955_1985-databook.pdf` (shared sheet) | BIP85 555–559 |
| Am2956, Am2957 | `Am2956-2957_1985-databook.pdf` (shared sheet) | BIP85 560–564 |
| Am2958 | `Am2958-2959_1983-databook.pdf` | BIP83 508–511 |
| Am2968 | `Am2968_1985-databook.pdf` | BIP85 179–195 (bitsavers `_dataSheets/1986_2968A.pdf` is a scan of the 2968A) |
| Am29114 | `Am29114_datasheet.pdf` (10-page scan, no text layer); `Am29114_1985-advance-info.pdf` | datasheet4u.com `pdf/502739/AM29114.pdf`; BIP85 619 |
| Am29501 | `Am29501_1985-databook.pdf` | BIP85 676–687 |
| Am29516, Am29517 | `Am29516-29517_1985-databook.pdf` (shared sheet) | BIP85 711–726 |
| Am29520, Am29521 | `Am29520-29521_1985-databook.pdf` (shared sheet) | BIP85 727–736 |
| Am29540 | `Am29540_1985-databook.pdf` | BIP85 742–769 |
| Am29705 | `Am29705_1983-databook.pdf` | BIP83 574–585 |
| Am29818 | `Am29818_1985-databook.pdf` | BIP85 784–793 |

## Still missing

- **Am29433** (ECL 32x32-bit FP multiplier): dropped from the project on
  2026-12-10. No datasheet in any book searched (BIP85, H85, B88, DM90, the
  1986 Am29500 / array-processing handbooks) or online.
- **Am29360** (32-bit EDC with built-in memory timing controller): only a
  1-page 1985 advance-information summary (BIP85 104) exists and it seems never
  to have shipped. Dropped in favour of the **Am29C660**, which shares its EDC
  code (modified Hamming, 7 check bits on 32 bits) but has no memory timing,
  refresh or power-up logic, and cascades to 64 bits.
- **Am29101, Am29327**: only the CMOS (Am29C) version's sheet.
