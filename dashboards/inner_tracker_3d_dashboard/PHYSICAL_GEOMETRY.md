> Current local revision (2026-10-14): restored the two-sided Dee population,
> nominal ring radii and original Z staggering. Total: 3,892 modules. The temporary
> 2,324-module single-sided layout and arbitrary 1 mm radial gaps are withdrawn.
> Projected ring overlap is retained; overlapping rings occupy separate Z planes.
> Visible image bounds still fit the physical module envelope without bitmap padding.

# Physical geometry used by the 3D dashboard (0.1.19)

This is an interactive nominal-geometry visualization, not an as-built CAD or
survey model. X, Y and Z use the same scale: **1 scene unit = 500 mm**. No radial
exaggeration or compressed longitudinal spacing is applied. The resulting full
tracker is long and slender; the close-up buttons provide detail without changing
its proportions. The beam axis is Z and the interaction point is the origin.

## References inspected

Local construction presentations:

- `Documentation/InnerTracker_structure/PSD14_CMSIT_Bardelli.pdf`, pages 4–5:
  dimensioned transverse layout; carbon-fibre mechanics; two-faced dees;
  carbon foam, titanium cooling, module/flex layers; TBPX window, forward,
  adapter and endcap service-cylinder sections. Pages 8, 12, 16–17: AlN/Airex,
  portcards with optical transceivers, power flexes, integration mock-ups and
  separately installed TEPX assemblies.
- `Documentation/InnerTracker_structure/CMS_Phase2_Inner_Tracker_system_tests_semifinal-010926-1722.pdf`,
  pages 2 and 4: population and photographs of modules, mechanics, power flexes,
  TBPX I/O cartridges, portcards and dees. Pages 9–11: carbon-foam ladders and
  the cooling/thermal interface chain.

Supplementary primary sources (retrieved 2026-10-09):

- [CMS IT711 pixel geometry](https://github.com/cms-sw/cmssw/blob/master/Geometry/TrackerCommonData/data/PhaseII/Tracker_DD4hep_compatible_IT711_2023_05/pixel.xml),
  generated 2024-01-11, tkLayout revision master-3588. `Box` module dimensions,
  `ITDisc*` translations, `DDTrackerRingAlgo` radii and alternating Z offsets,
  and barrel rod radii and axial pitches are the nominal numerical basis.
- [CMS forward envelope](https://github.com/cms-sw/cmssw/blob/master/Geometry/TrackerCommonData/data/PhaseII/Tracker_DD4hep_compatible_2021_02/pixfwd.xml):
  `ZPixelForward = 291 mm`, added to the local disk translations.
- [IT services v2020](https://www.physik.uzh.ch/~leac/CMSPixel/Phase2/ITServices_v2020.1.pdf),
  pages 2–4: double-dee construction and multiplicities. Its service-placement
  examples are historical context, not an assertion of final cable locations.

## Nominal active dimensions (mm)

| Component | Values |
|---|---|
| TBPX nominal layer radii | 30, 61.5, 104.5, 146.5 |
| TBPX alternating radial stagger | ±2.5 |
| TBPX axial pitches | 44.4 (L1); 44.75 (L2–L4) |
| TBPX module width × length | 18.8 × 44 (L1), 18.8 × 44.35 (L2), 35.85 × 44.35 (L3–L4) |
| TFPX disk centre \|z\| | 253, 322.95, 412.23, 526.2, 671.68, 842.38, 1109.42, 1397 |
| TFPX ring centre radii | 52.725, 70.725, 104.925, 138.265 |
| TFPX ring-plane offsets | odd +6.25 / even −6.25, plus alternating ±2.75 |
| TEPX disk centre \|z\| | 1750, 2009.59, 2307.69, 2650 |
| TEPX ring centre radii | 84.625, 122.275, 159.575, 196.175, 232.225 |
| TEPX ring-plane offsets | odd −2 / even +2, plus alternating ±4 |
| Disk module tangential × radial size | 18.8 × 44.45 (double); 35.85 × 44.45 (quad) |
| Module envelope thickness | 1.15 |

Offsets are expressed along outward Z; the complete arrangement is reflected
on the negative side. Each ring has two angularly interleaved populations,
yielding four module planes and two support dees per double disk. Modules are
rectangular and do not expand to fill angular wedges.

| Region | Modules | Chips |
|---|---:|---:|
| TBPX | 756 | 2,376 |
| TFPX | 1,728 | 5,248 |
| TEPX | 1,408 | 5,632 |
| Total | 3,892 | 13,256 |

The previous 2,324 total omitted half the disk populations. `moduleIndex` is
unique within side/disk/ring/half and now spans the full half-disk population.
Existing barrel hardware IDs and mappings remain supported. Disk placements
are a visualization indexing convention, not a CMSSW DetId conversion or an
as-built serial-number placement database; verify disk hardware maps against
the installation database before using new indices for live hardware.

## Explicit approximations

The presentations do not specify every mechanical coordinate. The model does
**not** claim that the following are engineering dimensions:

- Barrel ladders use regular angular cells and nominal alternating radii.
  Special seam ladders and exact per-ladder rotations from CMSSW are not
  reproduced. The existing 4/5-module side convention is retained; a 0.2 mm
  centre-side offset assigns the central module without duplicating it.
- Disk azimuths use regular staggered cells; support thicknesses, frame rims,
  cover/PCB sheets and cooling routes are representative. Thin silicon,
  glue, TIM and individual wire bonds are not resolved.
- The service shell uses illustrative radii of 190 mm around TBPX/TFPX and
  275 mm around TEPX, with a transition over |z| = 1450–1660 mm and ends at
  2730 mm. These are clearance envelopes chosen to match the construction
  concept, not surveyed cylinder dimensions or the full PP-2 assembly.
- Cable bundles, cooling lines, cartridge/portcard bodies, shield cans and
  TEPX trays show their construction roles and approximate routing. Their
  counts and sizes are illustrative; the full 680-portcard system is not
  modeled component by component. Cutaway removes the viewer-side shell.
- The beam pipe is a simplified constant 23 mm outer-radius tube. Its actual
  forward transitions, flanges, and variable wall materials require beam-pipe
  engineering geometry and are not represented.

Exact current mechanical fidelity requires the released assembly CAD and
survey/placement tables. Do not infer installation clearances from this model.

## Verification

Geometry tests check the 3,892 modules / 13,256 chips, unique identities,
physical rectangular module dimensions, nonuniform disk locations, four
staggered module planes, two support planes, and existing measurement mappings.
Browser inspection covers full and regional views, chip picking, materials,
and visibility. Hardware retains its visibility keys so hidden sections do not
leave floating module frames or ladder mechanics behind.

Reference XML SHA-256 (downloaded copies used for this revision):

- `cms-pixel.xml`: `716ad7a5ffafc35ad2c3958d5e2500ccc6336ea329ba5a2e09a4aae621eb1c71`
- `cms-pixfwd.xml`: `7876b67475a4583c70f8fd38789dedcc4bbeeb83f52c62586512e493503bb6fc`

## Component appearance revision 0.1.20

Reference: `PSD14_CMSIT_Bardelli.pdf`, page 5 (TBPX inward/outward ladder mounting,
TFPX sandwich and TEPX PCB/skin/K9/foam/titanium-pipe stack; service-cylinder
fan-out antlers), page 8 (six module photographs), page 12 (distinct portcards).
`CMS_Phase2_Inner_Tracker_system_tests_semifinal-010926-1722.pdf`, pages 2 and 4,
provides the populated internal cartridges and TEPX portcard photographs.

The Photos switch uses six separate AI-cleaned photographic illustrations:
TBPX L1, L2, quad; TFPX double, quad; TEPX quad. Originals are retained alongside
`*-ai.png` in `src/img/components`. The built-in image generation tool produced
the selected illustrations; prompts and original output paths are recorded in
`src/img/components/AI_PROMPTS.json`. AI cleanup may alter small markings,
components and circuitry, so these are visual textures, not metrology or PCB
inspection references. Native transparency is retained. TBPX/TFPX portcard
front/back uses the PDF's original embedded transparency; TEPX front uses its
separate AI-cleaned image and the reverse uses the original photo.

Chip view restores the status rendering. Photo view overlays measured chip
borders; unmeasured chips do not obscure the photo. Selection still uses the
physical chip instances and the same measurement mapping.

Service cartridges populate the spaces between TFPX disks and the TEPX trays
on both Z sides. Their positions/counts in `componentLayout.ts`, approximate
38 x 48 mm portcard envelopes, cable fan-out paths, connector sizes and shell
clearances are visual reconstructions, not a surveyed installation database.
The antlers are branching blue/green service bundles and terminal connectors,
not the end support plates. Both cylindrical halves exist at both ends: the
cutaway option hides the near half of each shell to expose the detector.

Barrel ladder module faces alternate inward/outward; the associated support
beams and cooling lines follow the mounting side without changing the nominal
module centre radii. Disk core, skins, PCB/flex faces, peripheral frames and
serpentine cooling remain within thin sandwich envelopes. Individual layer
thicknesses and cooling paths are illustrative; the presentation does not
provide enough dimensions for exact mechanical CAD. Buried layers are naturally
occluded in the assembled view. Nominal disk/module coordinates are unchanged.

## Interaction and antler revision 0.1.21

The end harnesses now form four dense fan-out looms per end, with three coloured
parallel strands per channel, grouped terminal connectors and retaining collars.
This replaces the sparse radial strands. Diameters and fan-out envelope remain
visual estimates from the page-5 service-cylinder illustration. Static harness
geometry is batched by material to reduce draw calls.

Independent controls cover TBPX/TFPX portcards, TEPX portcards, cartridge backing
trays, TEPX rails, detector mechanics and installed-module outlines. The cyan
installation outline is independent of good/bad measurement colours and is
visible through intervening geometry, but always obeys its layer/quarter switch.
The inventory source and installation flags are described in MODULE_GEOMETRY_README.md.

## Exterior service-cylinder revision 0.1.22

Following the supplied enlarged page-5 illustration, both Z ends now have dense
blue/green axial cable banks over the forward, tapered adapter and endcap shell.
Purple transverse PP-2 routing, seam junction blocks, retaining straps, saddles
and fasteners sit outside the shell. Exterior half-shells are separately batched
and follow the cutaway setting. The **Exterior / services** view restores the
complete shell and service runs; **Exterior cables / PP-2** toggles these details.

Antlers continue from the endcap service envelope into longer blue and shorter
green branch banks. Three-channel terminal housings are separate, with recessed
socket faces, contacts and latch blocks; endpoints are staggered rather than
forming one continuous comb. Lane/connector counts, cross sections and fan-out
lengths remain reference-based visual estimates, not extracted CAD dimensions.


## Service routing and inventory revision 0.1.23 (supersedes earlier antler approximations)

Primary mechanical reference: `Documentation/InnerTracker_structure/2026-02-03 Antler Updates.pdf`, Smolenski/Filenius. Pages 3–15 show the TFPX/TBPX assembly: a machined, perforated aluminum base plate, tin-plated grounding areas, filter cards with short grounding jumpers, PEEK brackets, stainless capillaries and VCR fittings, titanium distribution lines, fiber channels and 8-mm return-line clamps. The scene uses those material families and assembly features; plate thickness, detailed placement, coil sizes and envelope remain visual estimates, not surveyed CAD. Unspecified cover materials are not asserted. TEPX routing remains separate; this TFPX/TBPX design is not claimed to be the final TEPX antler.

Exterior cables and antler inputs use the same `SERVICE_LANES` and radial profile, so their endpoints coincide. Page 2 supplies 18 TBPX, 32 TFPX and 10+10 TEPX cable groups per quarter. These are cable counts, not portcards or a channel-to-module wiring netlist. Runs are indicative bundles; no undocumented electrical connectivity is implied. Old independent decorative axial runs were removed.

Portcards occupy both X halves at both Z ends. TBPX has 136 modeled cards: 35 per Z+ half and 33 per Z− half (18+17 and 17+16 window allocations). Sources: Basti, 2021 mechanical forum, slide 33; Bianchi, 2023 Forum on Tracking Detector Mechanics, published barrel count 136. TFPX (88 shown) and TEPX (120 shown) remain explicitly illustrative. The published 680 total is not a verified current subsystem allocation; the user has no current installation table. No claim that the model displays all 680 cards is made.

- TBPX allocation: https://indico.cern.ch/event/1017981/contributions/4348707/attachments/2245973/3808929/18_05_21%20Basti%20-%20TBPX%20-%20Forum%20on%20Tracking%20Detector.pdf
- TBPX 2023 count: https://indico.cern.ch/event/1228295/timetable/?view=standard_inline_minutes
- IT 680 total: https://cds.cern.ch/record/2846683/files/CR2022_276.pdf?version=1

Left (−X) and right (+X) shell controls apply to both Z ends and their exterior harnesses. Portcards remain independently selectable when shells are removed. Labeled red X, green Y and blue Z axes have independent controls; Z follows the beam. Installation now means a valid YAML placement unless explicitly `installed: false`; connection requires its separate optional boolean flag. Broad blue area highlights replace cyan wire outlines, remain independent of measurement values, and obey module-part visibility.


## Inventory simplification 0.1.24

Supersedes the previous installation-flag rules: every valid YAML placement means installed, regardless of legacy installed/connected flags. The inventory defaults to Installed and offers Data in selected range as its only other filter. Connection status and the redundant all-mapped filter are removed. Appearance controls are labeled Modules and Chips; saved internal appearance values remain compatible.


## TBPX mechanics and installed-only view, 0.1.25

The local Basti talk (18 May 2021), pages 9–15, 19 and 32–35, supplies the added ladder sheets and foam ribs, short back pillars and rings, slotted end flanges and adapter boards. The barrel uses 1/2/3/4 separate stainless cooling loops per layer in each mechanical quarter (40 across TBPX), with 1.8-mm barrel tube OD. The external half-cylinder has 162-mm inner and 167-mm outer radii, 215-mm half length and visible core edges. Small fasteners, plate thicknesses and cable trajectories remain reconstructions. Module centres and hardware mapping IDs are unchanged.

Orfanelli's local `267-Orfanelli-CMSInnerTrackerv1.pdf`, especially pages 17 and 20–23, informs HDI-to-HDI serial-power pigtails and module-to-portcard electrical routing. E-link lines are schematic bundles, not a per-channel netlist or optical fibers at the modules. They collect into two flange slots and route to the service windows; optical conversion remains at the remote portcards. Full final cabling connectivity is not available in these talks.

TBPX cartridges are corrected to the D5–D6 and D6–D7 gaps: two and three axial cartridge bands per quarter respectively. The old z=1235-mm TBPX placement was not supported by Basti p.34 and is removed. Every TFPX disk now has its peripheral cartridge on both halves and Z ends. Every TEPX double-Dee has its separate supply-tray cards. See PORTCARD_AUDIT.md for the chosen historical population and conflicting totals; it is not a certified current installation inventory.

Installed modules only filters the module images, individual chip surfaces and module backing/frame instances, preserving chip instance indices for measurements and picking. Hidden modules cannot receive tooltips. Installed markers still obey the layer/quarter controls. Detector supports and service hardware retain their independent switches. An empty YAML installation displays no module images; changing the mapping updates the filter; switching back restores all module instances. The mode starts in Modules appearance, and also works if Chips is subsequently selected. The dashboard does not show image-processing or portcard-reference notes.


## Connector routing revision (0.1.27)

Module sockets are measured in the normalized displayed image coordinates and transformed with
the identical module-face matrix. Paddle geometry and cable paths share these endpoints.
TBPX/TFPX portcards have three electrical connector housings. The TEPX image has one long
connector; its logical lpGBT banks do not imply three separate physical connector bodies.

TBPX/TFPX e-links are rendered as paired insulated conductors with seated polyimide paddles;
TBPX runs follow the ladder and flange then the service envelope to a cartridge.
TEPX short flexes and flat PCB routes follow the disk, not a bundle through the detector volume.
Power connections terminate on separate local distribution adapters.
Cooling stays in carbon/foam support structures with continuous paths and inlet/outlet fittings;
pipes are not connected to HDI electrical sockets. External inlet/return fittings represent
interfaces to the rest of the cooling system, not a complete external hydraulic model.

Sources: local Basti pp.15,32–35; local system-test slides pp.4–5;
[CMS CR2024_258](https://cds.cern.ch/record/2916173/files/CR2024_258.pdf) for twisted pairs,
paddles and three lpGBTs; [Orfanelli CR2021_211](https://cds.cern.ch/record/2797677/files/CR2021_211.pdf)
sections 3.4–3.5 for outer-radius cartridges, TBPX windows and TEPX service-cylinder placement;
[Reimers TWEPP2021](https://arxiv.org/pdf/2111.06805) section 2 for TEPX disk-PCB power/data.

Connector centers, paddle sizes, bends and support/manifold details are visual reconstructions.
Nominal module-to-card routing chooses a nearby slot in the same subsystem, mechanical half,
Z end and disk; it is not a validated netlist, cable-length model, pinout or CAD clearance study.
Explicit YAML overrides select the board and logical lpGBT bank; only these count as connected.
The reconstructed paths are not certified installation instructions.


## Disk-face audit (0.1.28, local)

Two populated faces are intentional, but coincident copies of a module are not.
TFPX assigns odd/even rings to different Dee support planes and staggers successive
azimuthal modules across each support's faces. TEPX assigns odd rings to the
interaction-point-facing surface and even rings to the opposite surface of each Dee;
the two Dees have interleaved azimuthal populations. Every disk module has one
physical descriptor, one image instance and a unique projected centre within its disk.

The audit found a rendering error: module images used DoubleSide, and negative-Z-facing
disk images had not been rotated to face away from their supports. Module images now
use FrontSide and the shared face transform follows the physical outward normal.
Connector anchors follow the same transform. No module IDs, counts or centre positions
were changed. This removes the mirrored front image when viewing a module from behind.

TEPX reference: Reimers, arXiv:2111.06805, section 2.
TFPX reference: Orfanelli, “Pixel detector for CMS upgrade”, CDS 2687320,
description of odd/even-ring Dees and overlap in radius and azimuth.
This revision is built locally; deployment is deferred until cmxitpc72 is available.

    
## Cabling review (0.1.29)

Inspection uses the real panel component in a local preview because the live Grafana
page requires an authenticated browser session. The previous implementation used
global Catmull-Rom curves and beam-axis approaches to portcards. Those could create
overshooting bends and sideways socket entry. Cable paths now use local quadratic
corner rounding bounded by their neighbouring waypoints; the final approach is normal
to the portcard face after passing around its edge. Flat flexes use a support-normal
frame to avoid uncontrolled twist. Endpoints and YAML connectivity are unchanged.

This addresses rendering/path construction, not a full CAD clearance audit. The
nearest-slot demonstration, disk routing corridors, power-distribution layout and
external hydraulic interfaces remain approximate. Real installation netlists and
surveyed cable guides are still needed to certify the full routing.


### Connector appearance update (0.1.30)

The user-supplied bench photographs guide the amber polyimide flat-flex appearance,
parallel conductor traces and glossy finish for both central e-link and separate
side power connections. Cooling tubes and their unions use the requested copper
appearance; structural hardware retains its existing finish. The 3 mm data and
5 mm power ribbon widths are visualization estimates, not dimensions measured
from these photographs. Existing routing corridors and logical assignments remain
illustrative until an installation wiring map and mechanical routing are supplied.

## Dee inspection controls (0.1.33)

Each disk Z side and spatial half offers Dee 1 (closer to the interaction point)
and Dee 2 (farther away), derived from the support plane rather than ring count.
Filtering applies to module and chip instances, backing plates, Dee supports,
chip dividers and local module electrical routes. Portcards remain half/disk-level
components because their individual Dee assignment is not established.

With Disk / ladder supports disabled, module images render from either viewing
side for inspection. This does not create additional module instances. Enabling
supports restores front-face image rendering. Chip divider outlines are shown
only in Chips mode. Installed-only filtering intersects the selected Dee filters.
