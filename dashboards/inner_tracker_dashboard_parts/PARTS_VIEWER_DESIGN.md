# Detector Parts Viewer Design

## Purpose

The Parts dashboard is a comparison workspace for selected CMS Phase-2 Inner
Tracker regions. One Grafana Business Charts panel owns the selection controls
and all detector cards, allowing each card to retain a different geometry
selection.

## State

The ECharts chart instance and browser local storage keep:

- the current subdetector, layer/disk, and part selection;
- the selector that is currently open;
- the independently added detector cards;
- each card's Small, Medium, or Large size preset;
- a stable identifier for each card.

Grafana data refreshes reuse this state. The storage key includes the dashboard
path and register, so navigation, browser reloads, and reopening the dashboard
restore the same cards. Delete updates the saved workspace immediately.

## Geometry choices

- TBPX exposes Layers 1--4, a complete-layer view, and four
  signed-ladder/Z quadrants.
- TEPX exposes Disks 1--4, a complete-disk view, left/right halves, and both
  detector sides.
- TFPX exposes Disks 1--8, a complete-disk view, left/right halves, and both
  detector sides.

The complete TBPX view renders one continuous coordinate plane containing both
ladder signs and both Z sides. Central horizontal and vertical gutters preserve
the visual boundary between its four quadrants without turning them into
separate cards. A vertical signed-ladder axis and a horizontal zero-axis cross
inside those gutters, with ticks aligned to every ladder and module boundary,
matching the Interactive layer view. Complete TEPX and TFPX views render the
full circular `+Z` and `-Z` detector sides together. They retain the same YAML
mapping, hover details, module boundaries, chip links, and color rules as
focused part views.

Left and Right are separated by the vertical Y axis. The renderer applies the
same disk rotation, module gap factor, Inner Disk colors, Outer Disk colors,
module outlines, chip divisions, and monitoring colors as the interactive
detector viewer.

The established YAML hardware mappings and detector layout constants remain
the geometry source. Barrel cards render signed-ladder and Z-module axes. Ring
cards use the established ring radii, module counts, module types, and half-disk
orientation.

## Monitoring actions

Chip interiors link to the shared chip-detail dashboard with one chip selected.
The stronger module perimeter links to the same dashboard with `chip=All`.
Both links include the module serial, chip eFuse, local chip ID, time range,
and originating detector-dashboard URL.

## Layout

Cards use two columns on wide displays and one column on narrower displays.
Each card provides persistent minus/plus controls for Small, Medium, and Large
size presets. Large cards span the full row; Small and Medium cards may share a
row. A single card uses the full available width so its geometry remains
readable.
The Grafana panel is intentionally tall so multiple detector parts can remain
readable. Add and Delete actions update only ECharts graphics and do not modify
Grafana's outer dashboard grid.
