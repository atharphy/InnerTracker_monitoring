# Portcard count audit — 9 October 2026

No current installation table is available. This audit separates explicit source numbers, arithmetic and unresolved conflicts; it does not claim an inferred split is the current final design.

| Source/design | TBPX | TFPX | TEPX | IT total |
| --- | ---: | ---: | ---: | ---: |
| ITServices v2020.1, table 7 | 136 | 256 | 160 | 552 |
| Stella Orfanelli local presentation, p.20, 2018 two-lpGBT design | — | — | — | approximately 750 |
| Basti May 2021, pp.33–34 | 136 (derived below) | — | — | — |
| Orfanelli electronics development 2021/2022 | — | eight per double-Dee cartridge | — | — |
| Liechti TEPX 2022/2023 | — | — | up to twelve per double-Dee | — |
| CMS CR2022_276; Damenti status 2025 | — | — | — | 680 |

The scene now uses the **explicit 552-card service-table population** (136/256/160), replacing the previous sparse illustrative TFPX/TEPX placements. It is a documented design snapshot, not confirmation of the present-day full system. No count claim is shown in the dashboard UI.

## What is directly established

- [ITServices v2020.1, table 7, page 18](https://www.physik.uzh.ch/~leac/CMSPixel/Phase2/ITServices_v2020.1.pdf): per quarter TBPX has 35 at Z+ or 33 at Z−; TFPX 64; TEPX 40. Thus TBPX is 2×35+2×33=136, TFPX 4×64=256 and TEPX 4×40=160, totaling 552.
- Local Basti pp.33–34 independently specifies TBPX windows 18+17 at Z+ and 17+16 at Z−, with two cartridge bands between TFPX disks 5–6 and three between 6–7. The 136 total counts both X halves and both Z ends, not 136 per half. Fine angular ordering within a band is not an installation map.
- [Orfanelli, CMS CR2021_211, sections 3.4–3.5](https://cds.cern.ch/record/2797677/files/CR2021_211.pdf): redesign from two to three lpGBTs per portcard and from twelve to eight cards per TFPX cartridge; the number of lpGBTs does not change. This makes board count distinct from lpGBT, fiber or cable count. Eight cards across 32 half-double-disk cartridges gives 256.
- [Liechti, TEPX design, section 2.1](https://cds.cern.ch/record/2843742/files/2301.10567.pdf): **up to** twelve cards per double-Dee. Sixteen double-Dees means capacity up to 192, not a statement that 192 are installed. It cannot by itself replace the explicit 160-card table with an exact new total.
- [CMS CR2022_276, section 2.5](https://cds.cern.ch/record/2846683/files/CR2022_276.pdf?version=1) and [Damenti's 2025 status presentation](https://indico.cern.ch/event/1455346/contributions/6323040/attachments/3008750/5305514/Status_CMSPh2Tracker_Damenti.pdf) quote 680 for the whole IT but do not provide a reconciled subsystem population in the material examined.

## A numerical clue, not proof

Keeping TBPX=136 and the old TEPX=160 while restoring the old TFPX twelve-card cartridge gives 136 + (32×12) + 160 = **680**. Replacing twelve with eight reduces this by 128 to **552**. This exactly matches the documented cartridge redesign, and is a plausible source of a historical total being carried forward. However, the 680-count publications do not state that breakdown, so it is not proven that this is their explanation. In particular, 680 minus arbitrary combinations must not be presented as a verified current subsystem count.

The local Stella talk's approximately 750 corresponds to an earlier two-lpGBT design. The 2026 antler talk's 18/32/10+10 figures are service-cable counts, not portcards. FBCM service boards and production spares must also not be silently counted as pixel-detector portcards.

## Remaining uncertainty

The latest exact TFPX/TEPX allocation requires a dated authoritative installation/readout table or approved current CAD/BOM. Public sources establish design changes and explain why the quoted totals are not interchangeable, but they do not certify one current complete breakdown. The model's source-based population is editable in `src/geometry/componentLayout.ts` when that evidence becomes available.
