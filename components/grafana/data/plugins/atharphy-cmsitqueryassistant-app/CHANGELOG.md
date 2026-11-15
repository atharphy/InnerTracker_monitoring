# Changelog

## 1.3.11

- Add optional per-panel population metadata so one automatic response can
  contain any number of independently thresholded measurements.
- Apply each panel's threshold, time window, and ever/always condition using
  stable hardware-identity matching without leaking filters across panels.
- Support threshold populations based on physical registers, virtual
  registers, and calculated instant-vector expressions.
- Retain request-level population inference only for backward compatibility
  with older Assistant responses.

## 1.3.10

- Scope threshold-selected populations to panels for the matching register
  instead of filtering unrelated quantities in the same automatic panel set.
- Preserve detector maps that explicitly request all chips or modules while
  using status color bounds to mark bad values.
- Associate a threshold with its chip/module selection clause so a separate
  color-rule threshold does not override the selected historical population.

## 1.3.9

- Normalize decimal monitoring windows into exact integer Prometheus
  durations, including `1.5h` to `90m`, before updating Grafana or building
  panel queries.
- Repair decimal range and subquery durations returned by the Assistant so
  they work with Prometheus versions that reject decimal duration literals.
- Instruct the Assistant to generate integer PromQL duration units directly.

## 1.3.8

- Prevent time-window wording from producing invalid arithmetic between
  PromQL range vectors; ordinary arithmetic now uses instant vectors while
  Grafana controls the displayed time range.
- Preserve valid range selectors inside range functions and reject remaining
  direct range-vector arithmetic before a panel is created.
- Match multi-register arithmetic by board, optical group, hybrid, and chip.
- Apply one stable threshold-selected chip population across detector maps,
  time series, histograms, and other generated panels.
- Use `max_over_time` for exceeded-at-any-time conditions and
  `min_over_time` for constantly-above conditions, with range-panel
  membership fixed using `@ end()`.
- Keep nonmatching detector-map cells neutral/no-data and recognize common
  population wording such as `chips where`, `chips with`, and symbolic
  comparisons.

## 1.3.7

- Execute table visualizations as instant Prometheus table queries so ranking
  results contain one row per chip instead of one row per timestamp.
- Preserve instant-table behavior in downloaded Grafana dashboard JSON.
- Instruct the Assistant to retain hardware identity labels and use PromQL
  `sort` or `sort_desc` for requested chip rankings.

## 1.3.6

- Show detector-map editing controls whenever an automatic panel set contains
  a detector map, even if that map is not the first generated panel.
- Prefer the first generated detector map in the editable fields while
  preserving the Assistant's original panel order in the workspace.

## 1.3.5

- Add an independent `Show values on chips` checkbox to every generated
  detector-map panel.
- Persist per-panel value-label choices and include them in downloaded
  dashboard JSON.
- Identify ad hoc multi-register PromQL calculations as derived expressions
  and list their physical or virtual source registers.
- Keep configured virtual registers selectable as ordinary mapped values while
  using the complete PromQL result to color derived detector maps.

## 1.3.4

- Repair range selectors applied to calculated or parenthesized PromQL
  expressions by converting them to valid subquery syntax.
- Prevent derived detector maps such as physical or virtual register ratios
  from failing with `ranges only allowed for vector selectors`.
- Strengthen Assistant instructions for range selectors on derived values.

## 1.3.3

- Prevent detector layer, disk, ring, ladder, and module identifiers from
  becoming nonexistent Prometheus labels or inferred hardware filters.
- Preserve `board`, `optical_group`, `hybrid`, and `chip` filters only when
  the user literally requests the corresponding hardware term.
- Convert outer detector-map threshold comparisons into good/bad color bounds
  so nonmatching modules remain visible instead of disappearing from the
  Prometheus result.
- Strengthen Assistant instructions to separate detector geometry from
  hardware labels and to return unfiltered values for threshold maps.

## 1.3.2

- Give every detector-map panel a persistent unique runtime key so saved state
  from an older panel cannot suppress its generated initial detector view.

## 1.3.1

- Add single-panel and automatic-panel-set output modes.
- Allow one Assistant request to create an unrestricted mixed visualization
  panel set, including one detector map per requested layer or disk.
- Validate and build the complete generated set before adding any panel.
- Reject empty sets, oversized sets, malformed members, and duplicate titles.
- Repair equal or reversed detector-map color bounds using threshold wording
  and safe observed-range fallbacks.
- Render known detector layouts as empty maps when their hardware mapping is
  not yet available, without rejecting the rest of an automatic panel set.
- Let automatic mode choose the panel count and visualization type for every
  result without inheriting a preferred visualization.
- Clear the previous generated title, PromQL, unit, and register as soon as the
  monitoring request is edited.
- Synchronize Grafana's time picker with relative intervals in the request and
  enable one-second refresh for live or real-time plots.
- Persist the selected output mode with the Assistant workspace.
- Bump the plugin version so Grafana and browser caches cannot reuse an older
  1.3.0 frontend bundle after deployment.

## 1.2.3

- Automatically normalize every input in multi-register PromQL to the
  board, optical-group, hybrid, and chip identity labels.
- Strengthen Assistant instructions for arithmetic and comparisons across
  physical or virtual registers.
- Make detector maps use the latest sample in Grafana's selected range when
  no explicit query window was supplied.
- Show an actionable message when a detector-map query returns no mappable
  samples instead of displaying only an empty geometry.

## 1.2.2

- Hide numeric chip labels on detector maps by default.
- Add a `Show values on chips` checkbox to detector-map controls.
- Persist the chip-label preference and include it in dashboard exports.

## 1.2.1

- Preserve the Assistant form, generated panels, and panel heights when
  navigating to chip details and returning to the app.
- Change per-panel downloads into complete one-panel Grafana dashboard JSON.
- Add a Prometheus datasource input to downloaded dashboards so Grafana asks
  for the correct datasource during import.
- Add tests for workspace persistence and dashboard JSON structure.

## 1.2.0

- Add a per-panel download button for importable Grafana panel JSON.
- Keep good/bad green/red as the default detector-map color mode.
- Add COLZ, viridis, plasma, and grayscale detector-map palettes.
- Add optional good-range or continuous-scale bounds.
- Show status or numeric color legends directly on detector maps.
- Add tests for palette parsing, generated legends, and panel JSON exports.

## 1.1.1

- Load the live physical and virtual register catalog from Prometheus.
- Resolve register names across case, spacing, and underscore differences.
- Suggest close register names instead of creating silently empty queries.
- Make detector-map color scaling work for arbitrary numeric registers.
- Report missing hardware-to-geometry coverage instead of silently rendering
  an empty map.
- Add tests for register normalization, fuzzy matching, and query repair.

## 1.1.0

- Added selectable standard Grafana visualizations.
- Added complete and quadrant detector-map panels based on the parts dashboard.
- Added editable detector region, scope, aggregation, and resize controls.
- Added physical and virtual register support through generated PromQL.
- Added detector-map asset synchronization and unit tests.
- Hardened installation, clean-clone validation, and deployment documentation.

## 1.0.2

Initial release.
