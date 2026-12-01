const cfg = __CONFIG__;

// Disk-face convention shared with the 3D geometry; index is zero-based.
// TFPX: ring parity chooses support, index parity chooses its face.
// TEPX: index parity chooses support, ring parity chooses its face.
function deeFace(region, ring, index) {
  return (region === "TFPX" || region === "Forward")
    ? (index % 2 ? "front" : "back")
    : (Number(ring) % 2 ? "back" : "front");
}
function deeShade(surface, face) {
  const colors = surface === "inner" ? ["#29435f", "#182b40"] : ["#61472d", "#382b20"];
  const base = colors[face === "front" ? 0 : 1];
  return { type: "linear", x: 0, y: 0, x2: 1, y2: 1,
    colorStops: [{ offset: 0, color: base }, { offset: 1, color: "#1d2126" }] };
}

const chart = context.panel.chart;
const MODULE_GAP_FACTOR = 0.82;
const DISK_ROTATION = Math.PI / 2;
const DISK_SURFACE_COLORS = {
  inner: { fill: "rgba(63, 132, 214, 0.09)", line: "rgba(100, 170, 255, 0.58)" },
  outer: { fill: "rgba(224, 145, 63, 0.08)", line: "rgba(255, 180, 95, 0.55)" }
};
const CARD_SIZES = ["small", "medium", "large"];
const detectorGeometry = Object.assign(
  {},
  cfg.barrelGeometry || {},
  cfg.forwardGeometry || {},
  cfg.endcapGeometry || {}
);

function partsStorageKey() {
  const path = typeof window !== "undefined" && window.location
    ? window.location.pathname
    : "dashboard";
  return "cmsit-parts-viewer:" + cfg.register + ":" + path;
}

function loadPartsRuntime() {
  try {
    const saved = window.localStorage.getItem(partsStorageKey());
    if (!saved) return null;
    const parsed = JSON.parse(saved);
    if (!parsed || !Array.isArray(parsed.views) || !parsed.selection) return null;
    const maximumId = parsed.views.reduce(function(maximum, view) {
      return Math.max(maximum, Number(view.id) || 0);
    }, 0);
    return {
      selection: parsed.selection,
      views: parsed.views,
      open: null,
      tooltip: null,
      returnViewId: parsed.returnViewId || null,
      scrollY: Number(parsed.scrollY) || 0,
      nextId: Math.max(Number(parsed.nextId) || 1, maximumId + 1)
    };
  } catch (error) {
    return null;
  }
}

function savePartsRuntime() {
  try {
    window.localStorage.setItem(partsStorageKey(), JSON.stringify({
      selection: runtime.selection,
      views: runtime.views,
      returnViewId: runtime.returnViewId,
      scrollY: runtime.scrollY,
      nextId: runtime.nextId
    }));
  } catch (error) {
    return;
  }
}

const existingRuntime = chart.__cmsitPartsViewer;
const runtime = existingRuntime || loadPartsRuntime() || {
  selection: { subdetector: "TBPX", element: "1", part: "complete" },
  views: [],
  open: null,
  tooltip: null,
  returnViewId: null,
  scrollY: 0,
  nextId: 1
};
chart.__cmsitPartsViewer = runtime;
if (!existingRuntime && runtime.scrollY && typeof window !== "undefined") {
  window.setTimeout(function() {
    window.scrollTo(0, runtime.scrollY);
  }, 250);
}

function fieldValue(field, index) {
  return Number(field.values.get ? field.values.get(index) : field.values[index]);
}

function hardwareKey(labels) {
  return String(labels.module_id || labels.module || "");
}

const valuesByHardware = {};
for (const frame of context.panel.data.series) {
  for (const field of frame.fields) {
    if (field.type !== "number") continue;
    const labels = field.labels || {};
    const key = hardwareKey(labels);
    const chip = String(labels.chip || "0");
    const expectedEfuse = detectorGeometry[key]?.chips?.[chip];
    if (String(expectedEfuse || "") !== String(labels.chip_efuse || labels.efuse || "")) continue;
    for (let index = 0; index < field.values.length; index++) {
      const value = fieldValue(field, index);
      if (!Number.isFinite(value)) continue;
      if (!valuesByHardware[key]) valuesByHardware[key] = {};
      valuesByHardware[key][chip] = {
        value: value,
        module: String(labels.module_id || labels.module || ""),
        efuse: String(labels.chip_efuse || labels.efuse || ""),
        chip: chip
      };
    }
  }
}

function colorFor(value) {
  if (!Number.isFinite(value)) return "#1d2126";
  if (cfg.min !== null && cfg.min !== undefined && value < cfg.min) return "#d84a4a";
  if (cfg.max !== null && cfg.max !== undefined && value > cfg.max) return "#d84a4a";
  return "#329b62";
}

function detailUrl(meta, chip) {
  return "/d/" + cfg.detailsUid + "/" + cfg.detailsSlug + "?" +
    "var-module=" + encodeURIComponent(meta.module || "") +
    "&var-efuse=" + encodeURIComponent(meta.efuse || "All") +
    "&var-chip=" + encodeURIComponent(chip) +
    "&var-return_url=" + encodeURIComponent(window.location.href) +
    "&from=now-15m&to=now";
}

function openDetail(meta, chip, viewId) {
  if (!meta || !meta.module) return;
  runtime.returnViewId = viewId;
  runtime.scrollY = Number(window.scrollY) || 0;
  savePartsRuntime();
  window.location.href = detailUrl(meta, chip);
}

function text(x, y, value, size, weight, align) {
  return {
    type: "text",
    silent: true,
    style: {
      x: x,
      y: y,
      text: value,
      fill: "#dfe4eb",
      font: (weight || "normal") + " " + (size || 12) + "px sans-serif",
      textAlign: align || "left",
      textVerticalAlign: "middle"
    }
  };
}

function rect(x, y, width, height, fill, stroke, lineWidth, radius) {
  return {
    type: "rect",
    shape: { x: x, y: y, width: width, height: height, r: radius || 0 },
    style: { fill: fill, stroke: stroke, lineWidth: lineWidth || 1 }
  };
}

function elementOptions() {
  const count = runtime.selection.subdetector === "TBPX"
    ? 4
    : runtime.selection.subdetector === "TFPX" ? 8 : 4;
  const prefix = runtime.selection.subdetector === "TBPX" ? "Layer " : "Disk ";
  return Array.from({ length: count }, function(_, index) {
    return { value: String(index + 1), label: prefix + (index + 1) };
  });
}

function partOptions() {
  if (runtime.selection.subdetector === "TBPX") {
    return [
      { value: "complete", label: "Complete" },
      { value: "ladder+z+", label: "Ladder (+) Z (+)" },
      { value: "ladder+z-", label: "Ladder (+) Z (-)" },
      { value: "ladder-z+", label: "Ladder (-) Z (+)" },
      { value: "ladder-z-", label: "Ladder (-) Z (-)" }
    ];
  }
  return [
    { value: "complete", label: "Complete" },
    { value: "left+z", label: "Left (+Z side)" },
    { value: "right+z", label: "Right (+Z side)" },
    { value: "left-z", label: "Left (-Z side)" },
    { value: "right-z", label: "Right (-Z side)" }
  ];
}

function optionLabel(options, value) {
  const item = options.find(function(candidate) { return candidate.value === value; });
  return item ? item.label : value;
}

function refresh() {
  chart.setOption(buildOption(), { notMerge: true, lazyUpdate: false });
}

function eventPosition(event) {
  const source = event && event.event ? event.event : event || {};
  return {
    x: Number(source.zrX ?? event.offsetX ?? 0),
    y: Number(source.zrY ?? event.offsetY ?? 0)
  };
}

function tooltipGraphic() {
  const tooltip = runtime.tooltip;
  const x = tooltip ? Math.min(chart.getWidth() - 290, Math.max(8, tooltip.x + 14)) : 0;
  const y = tooltip ? Math.min(chart.getHeight() - 210, Math.max(8, tooltip.y + 14)) : 0;
  return {
    id: "parts-hover-tooltip",
    type: "text",
    z: 5000,
    silent: true,
    invisible: !tooltip,
    style: {
      x: x,
      y: y,
      text: tooltip ? tooltip.lines.join("\n") : "",
      fill: "#f2f4f8",
      font: "12px sans-serif",
      lineHeight: 18,
      backgroundColor: "rgba(24,28,35,0.97)",
      borderColor: "#77869a",
      borderWidth: 1,
      borderRadius: 5,
      padding: [9, 11]
    }
  };
}

function showTooltip(event, lines) {
  const position = eventPosition(event);
  runtime.tooltip = { x: position.x, y: position.y, lines: lines };
  chart.setOption({ graphic: [tooltipGraphic()] });
}

function hideTooltip() {
  runtime.tooltip = null;
  chart.setOption({ graphic: [tooltipGraphic()] });
}

function chipTooltip(view, chipData, chip, locationLines) {
  return [view.subdetector + "  " + locationLines[0]]
    .concat(locationLines.slice(1))
    .concat([
      "Module: " + chipData.module,
      "eFuse: " + chipData.efuse,
      "Chip: " + chip,
      "Register: " + cfg.register,
      "Value: " + chipData.value.toFixed(2) + " " + (cfg.unit || ""),
      "Click to open chip details"
    ]);
}

function moduleHover(group, active, normalStroke) {
  const children = group && group.children ? group.children() : [];
  const boundary = children[1];
  if (!boundary) return;
  boundary.attr({
    style: {
      fill: null,
      stroke: active ? "#b9ddff" : normalStroke,
      lineWidth: active ? 2.2 : 1,
      shadowBlur: active ? 10 : 0,
      shadowColor: active ? "rgba(105,185,255,0.55)" : "transparent"
    }
  });
}

function dropdown(id, x, label, options, selected, change) {
  const width = 210;
  const children = [
    text(0, 0, label, 11, "bold"),
    {
      type: "group",
      y: 14,
      cursor: "pointer",
      onclick: function() {
        runtime.open = runtime.open === id ? null : id;
        refresh();
      },
      children: [
        rect(0, 0, width, 32, "#252b36", "#8490a3", 1, 5),
        text(12, 16, optionLabel(options, selected), 12, "normal"),
        text(width - 14, 16, runtime.open === id ? "▲" : "▼", 10, "normal", "center")
      ]
    }
  ];
  if (runtime.open === id) {
    options.forEach(function(option, index) {
      children.push({
        type: "group",
        y: 48 + index * 30,
        cursor: "pointer",
        z: 1000,
        onclick: function() {
          change(option.value);
          savePartsRuntime();
          runtime.open = null;
          refresh();
        },
        children: [
          rect(0, 0, width, 30, option.value === selected ? "#35658d" : "#202630", "#667386", 1, 0),
          text(12, 15, option.label, 12, option.value === selected ? "bold" : "normal")
        ]
      });
    });
  }
  return { type: "group", x: x, y: 18, z: 1000, children: children };
}

function moduleMeta(key) {
  // This represents the module as a whole for the module-level click
  // handler, not any one chip - always force efuse to "All" so opening a
  // module shows every chip's data, same as the shared moduleDetailsUrl()
  // helper in interaction.js already does. Previously this returned
  // chips[first] whenever at least one chip had data, i.e. whichever
  // chip happened to be first in iteration order (normally chip 0) -
  // silently pinning the details dashboard to that one chip's eFuse
  // instead of showing the whole module.
  const chips = valuesByHardware[key] || {};
  const first = Object.keys(chips)[0];
  const module = first !== undefined ? chips[first].module : String(key || "");
  return { module: module, efuse: "All" };
}

function barrelCard(view, width, height) {
  const children = [];
  const layer = cfg.barrelLayout[view.element];
  const ladderPositive = view.part.indexOf("ladder+") === 0;
  const zPositive = view.part.endsWith("z+");
  const ladderCount = layer.half_ladders;
  const moduleCount = zPositive ? layer.z_plus_modules : layer.z_minus_modules;
  const left = 58;
  const top = 58;
  const plotWidth = width - 86;
  const plotHeight = height - 105;
  const moduleWidth = plotWidth / moduleCount;
  const moduleHeight = plotHeight / ladderCount;
  const map = {};
  Object.entries(cfg.barrelGeometry).forEach(function(entry) {
    const key = entry[0];
    const item = entry[1];
    map[[item.layer, item.signed_ladder, item.z_side, item.module_index].join(":")] = key;
  });
  children.push(text(16, 24, "TBPX  Layer " + view.element + "  |  " + optionLabel(partOptionsFor("TBPX"), view.part), 15, "bold"));
  children.push(text(left + plotWidth / 2, height - 20, "Module position along Z", 12, "bold", "center"));
  children.push({ type: "text", rotation: -Math.PI / 2, x: 17, y: top + plotHeight / 2, silent: true, style: { text: "Signed ladder", fill: "#dfe4eb", font: "bold 12px sans-serif", textAlign: "center" } });
  for (let ladderIndex = 0; ladderIndex < ladderCount; ladderIndex++) {
    const signedLadder = ladderPositive ? ladderIndex + 1 : -(ladderIndex + 1);
    const drawRow = ladderPositive ? ladderCount - ladderIndex - 1 : ladderIndex;
    children.push(text(left - 10, top + (drawRow + 0.5) * moduleHeight, String(signedLadder), 10, "normal", "right"));
    for (let moduleIndex = 1; moduleIndex <= moduleCount; moduleIndex++) {
      const drawColumn = zPositive ? moduleIndex - 1 : moduleCount - moduleIndex;
      const x = left + drawColumn * moduleWidth;
      const y = top + drawRow * moduleHeight;
      const key = map[[view.element, signedLadder, zPositive ? "z+" : "z-", moduleIndex].join(":")];
      const chipRows = layer.module_type === "double" ? 1 : 2;
      const chipWidth = moduleWidth / 2;
      const chipHeight = moduleHeight / chipRows;
      const layout = layer.module_type === "double" ? cfg.doubleChipLayout : cfg.quadChipLayout;
      Object.keys(layout).forEach(function(chip) {
        const position = layout[chip];
        const chipData = (valuesByHardware[key] || {})[chip];
        const chipX = x + position[0] * chipWidth;
        const chipY = y + position[1] * chipHeight;
        const baseStroke = chipData ? "#111111" : "rgba(180,180,180,0.25)";
        children.push({
          type: "rect",
          cursor: chipData ? "pointer" : "default",
          shape: { x: chipX, y: chipY, width: chipWidth, height: chipHeight },
          style: {
            fill: colorFor(chipData && chipData.value),
            stroke: baseStroke,
            lineWidth: 1
          },
          onmouseover: function(event) {
            if (!chipData) return;
            this.attr({ style: { fill: colorFor(chipData.value), stroke: "#ffffff", lineWidth: 2.3, shadowBlur: 12, shadowColor: "rgba(120,200,255,0.65)" } });
            showTooltip(event, chipTooltip(view, chipData, chip, [
              "Layer " + view.element,
              "Quadrant: " + optionLabel(partOptionsFor("TBPX"), view.part),
              "Signed ladder: " + signedLadder,
              "Z side: " + (zPositive ? "+Z" : "-Z"),
              "Module: " + moduleIndex
            ]));
          },
          onmouseout: function() {
            if (!chipData) return;
            this.attr({ style: { fill: colorFor(chipData.value), stroke: baseStroke, lineWidth: 1, shadowBlur: 0, shadowColor: "transparent" } });
            hideTooltip();
          },
          onclick: function() { if (chipData) openDetail(chipData, chip, view.id); }
        });
        if (chipData) {
          children.push({
            type: "text",
            silent: true,
            style: {
              x: chipX + chipWidth / 2,
              y: chipY + chipHeight / 2,
              text: chipData.value.toFixed(1),
              fill: "#111111",
              font: "bold " + Math.max(8, Math.min(11, chipHeight * 0.38)) + "px sans-serif",
              textAlign: "center",
              textVerticalAlign: "middle"
            }
          });
        }
      });
      const meta = moduleMeta(key);
      children.push({
        type: "group",
        cursor: meta.module ? "pointer" : "default",
        onmouseover: function(event) {
          if (!meta.module) return;
          moduleHover(this, true, "rgba(190,190,190,0.55)");
          showTooltip(event, [
            "TBPX  Layer " + view.element,
            "Quadrant: " + optionLabel(partOptionsFor("TBPX"), view.part),
            "Signed ladder: " + signedLadder,
            "Z side: " + (zPositive ? "+Z" : "-Z"),
            "Module: " + moduleIndex,
            "Module: " + meta.module,
            "Click to open all module chips"
          ]);
        },
        onmouseout: function() { moduleHover(this, false, "rgba(190,190,190,0.55)"); hideTooltip(); },
        onclick: function() { openDetail(meta, "All", view.id); },
        children: [
          {
            type: "rect",
            shape: { x: x, y: y, width: moduleWidth, height: moduleHeight },
            style: { fill: null, stroke: "rgba(255,255,255,0.001)", lineWidth: 9 }
          },
          {
            type: "rect",
            silent: true,
            shape: { x: x, y: y, width: moduleWidth, height: moduleHeight },
            style: { fill: null, stroke: "rgba(190,190,190,0.55)", lineWidth: 1 }
          }
        ]
      });
    }
  }
  for (let moduleIndex = 1; moduleIndex <= moduleCount; moduleIndex++) {
    const drawColumn = zPositive ? moduleIndex - 1 : moduleCount - moduleIndex;
    children.push(text(left + (drawColumn + 0.5) * moduleWidth, top + plotHeight + 12, String(zPositive ? moduleIndex : -moduleIndex), 10, "normal", "center"));
  }
  return children;
}

function partOptionsFor(subdetector) {
  if (subdetector === "TBPX") return [
    { value: "complete", label: "Complete" },
    { value: "ladder+z+", label: "Ladder (+) Z (+)" }, { value: "ladder+z-", label: "Ladder (+) Z (-)" },
    { value: "ladder-z+", label: "Ladder (-) Z (+)" }, { value: "ladder-z-", label: "Ladder (-) Z (-)" }
  ];
  return [
    { value: "complete", label: "Complete" },
    { value: "left+z", label: "Left (+Z side)" }, { value: "right+z", label: "Right (+Z side)" },
    { value: "left-z", label: "Left (-Z side)" }, { value: "right-z", label: "Right (-Z side)" }
  ];
}

function ringCard(view, width, height) {
  const children = [];
  const layout = view.subdetector === "TFPX" ? cfg.forwardLayout : cfg.endcapLayout;
  const geometry = view.subdetector === "TFPX" ? cfg.forwardGeometry : cfg.endcapGeometry;
  const side = view.part.endsWith("+z") ? "+z" : "-z";
  const half = view.part.indexOf("right") === 0 ? "upper" : "lower";
  const cx = width / 2;
  const cy = height / 2 + 18;
  const maxRadius = Math.min(width * 0.38, height * 0.44);
  const physicalOuter = Math.max.apply(null, Object.values(layout.rings).map(function(ring) { return ring.outer_radius; }));
  const scale = maxRadius / physicalOuter;
  const map = {};
  Object.entries(geometry).forEach(function(entry) {
    const key = entry[0];
    const item = entry[1];
    map[[item.detector_side, item.disk, item.ring, item.half, item.module_index].join(":")] = key;
  });
  children.push(text(16, 24, view.subdetector + "  Disk " + view.element + "  |  " + optionLabel(partOptionsFor(view.subdetector), view.part), 15, "bold"));
  Object.keys(layout.rings).forEach(function(ringKey) {
    const ring = layout.rings[ringKey];
    const count = ring.modules_per_half;
    const surface = DISK_SURFACE_COLORS[ring.disk_surface];
    const halfStart = (half === "upper" ? Math.PI : 0) + DISK_ROTATION;
    children.push({
      type: "sector",
      silent: true,
      shape: {
        cx: cx,
        cy: cy,
        r0: ring.inner_radius * scale,
        r: ring.outer_radius * scale,
        startAngle: halfStart,
        endAngle: halfStart + Math.PI,
        clockwise: true
      },
      style: { fill: surface.fill, stroke: surface.line, lineWidth: 1 }
    });
    for (let moduleIndex = 0; moduleIndex < count; moduleIndex++) {
      const pitch = Math.PI / count;
      const centre = halfStart + (moduleIndex + 0.5) * pitch;
      const moduleWidth = pitch * MODULE_GAP_FACTOR;
      const start = centre - moduleWidth / 2;
      const end = centre + moduleWidth / 2;
      const key = map[[side, view.element, ringKey, half, moduleIndex].join(":")];
      const face = deeFace(view.subdetector, ringKey, moduleIndex);
      const chipRows = ring.module_type === "double" ? 1 : 2;
      const chipLayout = ring.module_type === "double" ? cfg.doubleChipLayout : cfg.quadChipLayout;
      Object.keys(chipLayout).forEach(function(chip) {
        const position = chipLayout[chip];
        const chipStart = start + position[0] * (end - start) / 2;
        const chipEnd = chipStart + (end - start) / 2;
        const radialWidth = (ring.outer_radius - ring.inner_radius) / chipRows;
        const outer = ring.outer_radius - position[1] * radialWidth;
        const inner = outer - radialWidth;
        const chipData = (valuesByHardware[key] || {})[chip];
        const baseStroke = chipData ? "#111111" : "rgba(190,190,190,0.25)";
        children.push({
          type: "sector",
          cursor: chipData ? "pointer" : "default",
          shape: { cx: cx, cy: cy, r0: inner * scale, r: outer * scale, startAngle: chipStart, endAngle: chipEnd, clockwise: true },
          style: {
            fill: (chipData ? colorFor(chipData.value) : deeShade(ring.disk_surface, face)),
            stroke: baseStroke,
            lineWidth: 1
          },
          onmouseover: function(event) {
            if (!chipData) return;
            this.attr({ style: { fill: colorFor(chipData.value), stroke: "#ffffff", lineWidth: 2.3, shadowBlur: 12, shadowColor: "rgba(120,200,255,0.65)" } });
            showTooltip(event, chipTooltip(view, chipData, chip, [
              "Disk " + view.element,
              "Detector side: " + side,
              "Disk half: " + (half === "upper" ? "Right" : "Left"),
              "Ring: " + ringKey,
              "Module: " + moduleIndex,
              "Dee face: " + face,
              "Disk surface: " + (ring.disk_surface === "inner" ? "Inner Disk" : "Outer Disk")
            ]));
          },
          onmouseout: function() {
            if (!chipData) return;
            this.attr({ style: { fill: colorFor(chipData.value), stroke: baseStroke, lineWidth: 1, shadowBlur: 0, shadowColor: "transparent" } });
            hideTooltip();
          },
          onclick: function() { if (chipData) openDetail(chipData, chip, view.id); }
        });
        if (chipData) {
          const labelAngle = (chipStart + chipEnd) / 2;
          const labelRadius = (inner + outer) * scale / 2;
          children.push({
            type: "text",
            silent: true,
            style: {
              x: cx + labelRadius * Math.cos(labelAngle),
              y: cy + labelRadius * Math.sin(labelAngle),
              text: chipData.value.toFixed(1),
              fill: "#111111",
              font: "bold 9px sans-serif",
              textAlign: "center",
              textVerticalAlign: "middle"
            }
          });
        }
      });
      const meta = moduleMeta(key);
      children.push({
        type: "group",
        cursor: meta.module ? "pointer" : "default",
        onmouseover: function(event) {
          if (!meta.module) return;
          moduleHover(this, true, "rgba(205,205,205,0.55)");
          showTooltip(event, [
            view.subdetector + "  Disk " + view.element,
            "Detector side: " + side,
            "Disk half: " + (half === "upper" ? "Right" : "Left"),
            "Ring: " + ringKey,
            "Module: " + moduleIndex,
            "Dee face: " + face,
            "Disk surface: " + (ring.disk_surface === "inner" ? "Inner Disk" : "Outer Disk"),
            "Module: " + meta.module,
            "Click to open all module chips"
          ]);
        },
        onmouseout: function() { moduleHover(this, false, "rgba(205,205,205,0.55)"); hideTooltip(); },
        onclick: function() { openDetail(meta, "All", view.id); },
        children: [
          {
            type: "sector",
            shape: { cx: cx, cy: cy, r0: ring.inner_radius * scale, r: ring.outer_radius * scale, startAngle: start, endAngle: end, clockwise: true },
            style: { fill: null, stroke: "rgba(255,255,255,0.001)", lineWidth: 9 }
          },
          {
            type: "sector",
            silent: true,
            shape: { cx: cx, cy: cy, r0: ring.inner_radius * scale, r: ring.outer_radius * scale, startAngle: start, endAngle: end, clockwise: true },
            style: { fill: null, stroke: "rgba(205,205,205,0.55)", lineWidth: 1 }
          }
        ]
      });
    }
  });
  children.push(text(cx, cy, side, 12, "bold", "center"));
  children.push(text(cx, height - 18, half === "upper" ? "Right half" : "Left half", 12, "bold", "center"));
  children.push(rect(width - 400, height - 31, 13, 10, DISK_SURFACE_COLORS.inner.fill, DISK_SURFACE_COLORS.inner.line, 1, 0));
  children.push(text(width - 381, height - 26, "Inner · light front / dark back", 8, "normal"));
  children.push(rect(width - 205, height - 31, 13, 10, DISK_SURFACE_COLORS.outer.fill, DISK_SURFACE_COLORS.outer.line, 1, 0));
  children.push(text(width - 186, height - 26, "Outer · light front / dark back", 8, "normal"));
  return children;
}

function completeBarrelCard(view, width, height) {
  const children = [];
  const layer = cfg.barrelLayout[view.element];
  const ladderCount = layer.half_ladders;
  const negativeColumns = layer.z_minus_modules;
  const positiveColumns = layer.z_plus_modules;
  const left = 64;
  const top = 56;
  const plotWidth = width - 94;
  const plotHeight = height - 108;
  const moduleWidth = plotWidth / (negativeColumns + positiveColumns + 1);
  const verticalGap = moduleWidth;
  const horizontalGap = Math.max(16, Math.min(32, plotHeight * 0.055));
  const negativeQuadrantWidth = negativeColumns * moduleWidth;
  const positiveQuadrantWidth = positiveColumns * moduleWidth;
  const quadrantHeight = (plotHeight - horizontalGap) / 2;
  const moduleHeight = quadrantHeight / ladderCount;
  const centreX = left + negativeQuadrantWidth + verticalGap / 2;
  const centreY = top + quadrantHeight + horizontalGap / 2;
  const map = {};

  Object.entries(cfg.barrelGeometry).forEach(function(entry) {
    const key = entry[0];
    const item = entry[1];
    map[[item.layer, item.signed_ladder, item.z_side, item.module_index].join(":")] = key;
  });

  const moduleDescription = layer.module_type === "double" ? "Double module 1x2" : "Quad module 2x2";
  children.push(text(16, 24, "Layer " + view.element + "  |  " + moduleDescription + "  |  " + (ladderCount * 2) + " ladders", 15, "bold"));
  children.push(text(left + plotWidth / 2, height - 18, "Module position along z", 12, "bold", "center"));
  children.push({
    type: "text",
    rotation: -Math.PI / 2,
    x: 18,
    y: top + plotHeight / 2,
    silent: true,
    style: { text: "Signed ladder", fill: "#dfe4eb", font: "bold 12px sans-serif", textAlign: "center" }
  });
  children.push({
    type: "line",
    silent: true,
    shape: {
      x1: centreX,
      y1: top,
      x2: centreX,
      y2: top + plotHeight
    },
    style: { stroke: "rgba(220,228,238,0.88)", lineWidth: 1.2 }
  });
  children.push({
    type: "line",
    silent: true,
    shape: {
      x1: left,
      y1: centreY,
      x2: left + plotWidth,
      y2: centreY
    },
    style: { stroke: "rgba(220,228,238,0.88)", lineWidth: 1.2 }
  });
  for (let tick = 0; tick <= ladderCount; tick++) {
    [top + tick * moduleHeight, top + quadrantHeight + horizontalGap + tick * moduleHeight].forEach(function(y) {
      children.push({
        type: "line",
        silent: true,
        shape: { x1: centreX - 4, y1: y, x2: centreX + 4, y2: y },
        style: { stroke: "rgba(220,228,238,0.88)", lineWidth: 1 }
      });
    });
  }
  for (let tick = 0; tick <= negativeColumns; tick++) {
    const x = left + tick * moduleWidth;
    children.push({
      type: "line",
      silent: true,
      shape: { x1: x, y1: centreY - 4, x2: x, y2: centreY + 4 },
      style: { stroke: "rgba(220,228,238,0.88)", lineWidth: 1 }
    });
  }
  for (let tick = 0; tick <= positiveColumns; tick++) {
    const x = left + negativeQuadrantWidth + verticalGap + tick * moduleWidth;
    children.push({
      type: "line",
      silent: true,
      shape: { x1: x, y1: centreY - 4, x2: x, y2: centreY + 4 },
      style: { stroke: "rgba(220,228,238,0.88)", lineWidth: 1 }
    });
  }

  for (let signedLadder = -ladderCount; signedLadder <= ladderCount; signedLadder++) {
    if (signedLadder === 0) continue;
    const drawRow = signedLadder > 0 ? ladderCount - signedLadder : Math.abs(signedLadder) - 1;
    const y = signedLadder > 0
      ? top + drawRow * moduleHeight
      : top + quadrantHeight + horizontalGap + drawRow * moduleHeight;
    children.push(text(left - 10, y + 0.5 * moduleHeight, String(signedLadder), 10, "normal", "right"));

    ["z-", "z+"].forEach(function(zSide) {
      const moduleCount = zSide === "z-" ? negativeColumns : positiveColumns;
      for (let moduleIndex = 1; moduleIndex <= moduleCount; moduleIndex++) {
        const drawColumn = zSide === "z-"
          ? negativeColumns - moduleIndex
          : moduleIndex - 1;
        const x = zSide === "z-"
          ? left + drawColumn * moduleWidth
          : left + negativeQuadrantWidth + verticalGap + drawColumn * moduleWidth;
        const key = map[[view.element, signedLadder, zSide, moduleIndex].join(":")];
        const chipRows = layer.module_type === "double" ? 1 : 2;
        const chipWidth = moduleWidth / 2;
        const chipHeight = moduleHeight / chipRows;
        const layout = layer.module_type === "double" ? cfg.doubleChipLayout : cfg.quadChipLayout;

        Object.keys(layout).forEach(function(chip) {
          const position = layout[chip];
          const chipData = (valuesByHardware[key] || {})[chip];
          const chipX = x + position[0] * chipWidth;
          const chipY = y + position[1] * chipHeight;
          const baseStroke = chipData ? "#111111" : "rgba(180,180,180,0.25)";
          children.push({
            type: "rect",
            cursor: chipData ? "pointer" : "default",
            shape: { x: chipX, y: chipY, width: chipWidth, height: chipHeight },
            style: { fill: colorFor(chipData && chipData.value), stroke: baseStroke, lineWidth: 1 },
            onmouseover: function(event) {
              if (!chipData) return;
              this.attr({ style: { fill: colorFor(chipData.value), stroke: "#ffffff", lineWidth: 2.3, shadowBlur: 12, shadowColor: "rgba(120,200,255,0.65)" } });
              showTooltip(event, chipTooltip(view, chipData, chip, [
                "Layer " + view.element,
                "Signed ladder: " + signedLadder,
                "Z side: " + (zSide === "z+" ? "+Z" : "-Z"),
                "Module: " + moduleIndex
              ]));
            },
            onmouseout: function() {
              if (!chipData) return;
              this.attr({ style: { fill: colorFor(chipData.value), stroke: baseStroke, lineWidth: 1, shadowBlur: 0, shadowColor: "transparent" } });
              hideTooltip();
            },
            onclick: function() { if (chipData) openDetail(chipData, chip, view.id); }
          });
          if (chipData) {
            children.push({
              type: "text",
              silent: true,
              style: {
                x: chipX + chipWidth / 2,
                y: chipY + chipHeight / 2,
                text: chipData.value.toFixed(1),
                fill: "#111111",
                font: "bold " + Math.max(7, Math.min(11, chipHeight * 0.38)) + "px sans-serif",
                textAlign: "center",
                textVerticalAlign: "middle"
              }
            });
          }
        });

        const meta = moduleMeta(key);
        children.push({
          type: "group",
          cursor: meta.module ? "pointer" : "default",
          onmouseover: function(event) {
            if (!meta.module) return;
            moduleHover(this, true, "rgba(190,190,190,0.55)");
            showTooltip(event, [
              "TBPX  Layer " + view.element,
              "Signed ladder: " + signedLadder,
              "Z side: " + (zSide === "z+" ? "+Z" : "-Z"),
              "Module: " + moduleIndex,
              "Module: " + meta.module,
              "Click to open all module chips"
            ]);
          },
          onmouseout: function() { moduleHover(this, false, "rgba(190,190,190,0.55)"); hideTooltip(); },
          onclick: function() { if (meta.module) openDetail(meta, "All", view.id); },
          children: [
            {
              type: "rect",
              shape: { x: x, y: y, width: moduleWidth, height: moduleHeight },
              style: { fill: null, stroke: "rgba(255,255,255,0.001)", lineWidth: 9 }
            },
            {
              type: "rect",
              silent: true,
              shape: { x: x, y: y, width: moduleWidth, height: moduleHeight },
              style: { fill: null, stroke: "rgba(190,190,190,0.55)", lineWidth: 1 }
            }
          ]
        });
      }
    });
  }

  for (let moduleIndex = negativeColumns; moduleIndex >= 1; moduleIndex--) {
    const drawColumn = negativeColumns - moduleIndex;
    children.push(text(left + (drawColumn + 0.5) * moduleWidth, top + plotHeight + 12, String(-moduleIndex), 10, "normal", "center"));
  }
  for (let moduleIndex = 1; moduleIndex <= positiveColumns; moduleIndex++) {
    const drawColumn = moduleIndex - 1;
    children.push(text(left + negativeQuadrantWidth + verticalGap + (drawColumn + 0.5) * moduleWidth, top + plotHeight + 12, String(moduleIndex), 10, "normal", "center"));
  }

  return children;
}

function completeRingCard(view, width, height) {
  const children = [];
  const layout = view.subdetector === "TFPX" ? cfg.forwardLayout : cfg.endcapLayout;
  const geometry = view.subdetector === "TFPX" ? cfg.forwardGeometry : cfg.endcapGeometry;
  const physicalOuter = Math.max.apply(null, Object.values(layout.rings).map(function(ring) { return ring.outer_radius; }));
  const maxRadius = Math.min(width * 0.205, height * 0.39);
  const scale = maxRadius / physicalOuter;
  const cy = height / 2 + 12;
  const centres = { "+z": width * 0.27, "-z": width * 0.73 };
  const map = {};

  Object.entries(geometry).forEach(function(entry) {
    const key = entry[0];
    const item = entry[1];
    map[[item.detector_side, item.disk, item.ring, item.half, item.module_index].join(":")] = key;
  });

  children.push(text(16, 24, view.subdetector + "  Disk " + view.element + "  |  Complete", 15, "bold"));

  ["+z", "-z"].forEach(function(side) {
    const cx = centres[side];
    children.push(text(cx, 48, side === "+z" ? "+Z detector side" : "-Z detector side", 12, "bold", "center"));
    children.push({
      type: "line",
      silent: true,
      shape: { x1: cx, y1: cy - maxRadius - 5, x2: cx, y2: cy + maxRadius + 5 },
      style: { stroke: "rgba(210,220,232,0.7)", lineWidth: 1 }
    });

    Object.keys(layout.rings).forEach(function(ringKey) {
      const ring = layout.rings[ringKey];
      const surface = DISK_SURFACE_COLORS[ring.disk_surface];
      children.push({
        type: "sector",
        silent: true,
        shape: {
          cx: cx,
          cy: cy,
          r0: ring.inner_radius * scale,
          r: ring.outer_radius * scale,
          startAngle: 0,
          endAngle: Math.PI * 2,
          clockwise: true
        },
        style: { fill: surface.fill, stroke: surface.line, lineWidth: 1 }
      });

      ["upper", "lower"].forEach(function(half) {
        const count = ring.modules_per_half;
        const halfStart = (half === "upper" ? Math.PI : 0) + DISK_ROTATION;
        for (let moduleIndex = 0; moduleIndex < count; moduleIndex++) {
          const pitch = Math.PI / count;
          const centre = halfStart + (moduleIndex + 0.5) * pitch;
          const moduleWidth = pitch * MODULE_GAP_FACTOR;
          const start = centre - moduleWidth / 2;
          const end = centre + moduleWidth / 2;
          const key = map[[side, view.element, ringKey, half, moduleIndex].join(":")];
      const face = deeFace(view.subdetector, ringKey, moduleIndex);
          const chipRows = ring.module_type === "double" ? 1 : 2;
          const chipLayout = ring.module_type === "double" ? cfg.doubleChipLayout : cfg.quadChipLayout;

          Object.keys(chipLayout).forEach(function(chip) {
            const position = chipLayout[chip];
            const chipStart = start + position[0] * (end - start) / 2;
            const chipEnd = chipStart + (end - start) / 2;
            const radialWidth = (ring.outer_radius - ring.inner_radius) / chipRows;
            const outer = ring.outer_radius - position[1] * radialWidth;
            const inner = outer - radialWidth;
            const chipData = (valuesByHardware[key] || {})[chip];
            const baseStroke = chipData ? "#111111" : "rgba(190,190,190,0.25)";
            children.push({
              type: "sector",
              cursor: chipData ? "pointer" : "default",
              shape: { cx: cx, cy: cy, r0: inner * scale, r: outer * scale, startAngle: chipStart, endAngle: chipEnd, clockwise: true },
              style: { fill: (chipData ? colorFor(chipData.value) : deeShade(ring.disk_surface, face)), stroke: baseStroke, lineWidth: 1 },
              onmouseover: function(event) {
                if (!chipData) return;
                this.attr({ style: { fill: colorFor(chipData.value), stroke: "#ffffff", lineWidth: 2.3, shadowBlur: 12, shadowColor: "rgba(120,200,255,0.65)" } });
                showTooltip(event, chipTooltip(view, chipData, chip, [
                  "Disk " + view.element,
                  "Detector side: " + side,
                  "Disk half: " + (half === "upper" ? "Right" : "Left"),
                  "Ring: " + ringKey,
                  "Module: " + moduleIndex,
                  "Dee face: " + face,
                  "Disk surface: " + (ring.disk_surface === "inner" ? "Inner Disk" : "Outer Disk")
                ]));
              },
              onmouseout: function() {
                if (!chipData) return;
                this.attr({ style: { fill: colorFor(chipData.value), stroke: baseStroke, lineWidth: 1, shadowBlur: 0, shadowColor: "transparent" } });
                hideTooltip();
              },
              onclick: function() { if (chipData) openDetail(chipData, chip, view.id); }
            });
            if (chipData) {
              const labelAngle = (chipStart + chipEnd) / 2;
              const labelRadius = (inner + outer) * scale / 2;
              children.push({
                type: "text",
                silent: true,
                style: {
                  x: cx + labelRadius * Math.cos(labelAngle),
                  y: cy + labelRadius * Math.sin(labelAngle),
                  text: chipData.value.toFixed(1),
                  fill: "#111111",
                  font: "bold 9px sans-serif",
                  textAlign: "center",
                  textVerticalAlign: "middle"
                }
              });
            }
          });

          const meta = moduleMeta(key);
          children.push({
            type: "group",
            cursor: meta.module ? "pointer" : "default",
            onmouseover: function(event) {
              if (!meta.module) return;
              moduleHover(this, true, "rgba(205,205,205,0.55)");
              showTooltip(event, [
                view.subdetector + "  Disk " + view.element,
                "Detector side: " + side,
                "Disk half: " + (half === "upper" ? "Right" : "Left"),
                "Ring: " + ringKey,
                "Module: " + moduleIndex,
                "Dee face: " + face,
                "Disk surface: " + (ring.disk_surface === "inner" ? "Inner Disk" : "Outer Disk"),
                "Module: " + meta.module,
                "Click to open all module chips"
              ]);
            },
            onmouseout: function() { moduleHover(this, false, "rgba(205,205,205,0.55)"); hideTooltip(); },
            onclick: function() { if (meta.module) openDetail(meta, "All", view.id); },
            children: [
              {
                type: "sector",
                shape: { cx: cx, cy: cy, r0: ring.inner_radius * scale, r: ring.outer_radius * scale, startAngle: start, endAngle: end, clockwise: true },
                style: { fill: null, stroke: "rgba(255,255,255,0.001)", lineWidth: 9 }
              },
              {
                type: "sector",
                silent: true,
                shape: { cx: cx, cy: cy, r0: ring.inner_radius * scale, r: ring.outer_radius * scale, startAngle: start, endAngle: end, clockwise: true },
                style: { fill: null, stroke: "rgba(205,205,205,0.55)", lineWidth: 1 }
              }
            ]
          });
        }
      });
    });

    children.push(text(cx, cy, side, 12, "bold", "center"));
    children.push(text(cx - maxRadius * 0.55, cy + maxRadius + 20, "Left", 10, "bold", "center"));
    children.push(text(cx + maxRadius * 0.55, cy + maxRadius + 20, "Right", 10, "bold", "center"));
  });

  children.push(rect(width - 400, height - 31, 13, 10, DISK_SURFACE_COLORS.inner.fill, DISK_SURFACE_COLORS.inner.line, 1, 0));
  children.push(text(width - 381, height - 26, "Inner · light front / dark back", 8, "normal"));
  children.push(rect(width - 205, height - 31, 13, 10, DISK_SURFACE_COLORS.outer.fill, DISK_SURFACE_COLORS.outer.line, 1, 0));
  children.push(text(width - 186, height - 26, "Outer · light front / dark back", 8, "normal"));
  return children;
}

function viewSize(view) {
  return CARD_SIZES.indexOf(view.size) === -1 ? "medium" : view.size;
}

function resizeView(view, direction) {
  const current = CARD_SIZES.indexOf(viewSize(view));
  const next = Math.max(0, Math.min(CARD_SIZES.length - 1, current + direction));
  view.size = CARD_SIZES[next];
  savePartsRuntime();
  refresh();
}

function viewHeight(view) {
  const baseHeight = view.part === "complete"
    ? 720
    : view.subdetector !== "TBPX" ? 540 : 390;
  const scale = viewSize(view) === "small"
    ? 0.78
    : viewSize(view) === "large" ? 1.25 : 1;
  return Math.round(baseHeight * scale);
}

function card(view, x, y, width, height) {
  let body;
  if (view.part === "complete") {
    body = view.subdetector === "TBPX"
      ? completeBarrelCard(view, width, height)
      : completeRingCard(view, width, height);
  } else {
    body = view.subdetector === "TBPX"
      ? barrelCard(view, width, height)
      : ringCard(view, width, height);
  }
  body.unshift(rect(0, 0, width, height, "#181c23", "#566273", 1, 8));
  const size = viewSize(view);
  const sizeIndex = CARD_SIZES.indexOf(size);
  body.push(text(width - 215, 23, "Size " + size.charAt(0).toUpperCase(), 10, "bold", "right"));
  body.push({
    type: "group",
    x: width - 202,
    y: 10,
    cursor: sizeIndex > 0 ? "pointer" : "default",
    onclick: function() { if (sizeIndex > 0) resizeView(view, -1); },
    children: [
      rect(0, 0, 28, 26, sizeIndex > 0 ? "#26313e" : "#20252c", sizeIndex > 0 ? "#718096" : "#3f4650", 1, 5),
      text(14, 13, "-", 14, "bold", "center")
    ]
  });
  body.push({
    type: "group",
    x: width - 166,
    y: 10,
    cursor: sizeIndex < CARD_SIZES.length - 1 ? "pointer" : "default",
    onclick: function() { if (sizeIndex < CARD_SIZES.length - 1) resizeView(view, 1); },
    children: [
      rect(0, 0, 28, 26, sizeIndex < CARD_SIZES.length - 1 ? "#26313e" : "#20252c", sizeIndex < CARD_SIZES.length - 1 ? "#718096" : "#3f4650", 1, 5),
      text(14, 13, "+", 14, "bold", "center")
    ]
  });
  body.push({
    type: "group",
    x: width - 82,
    y: 10,
    cursor: "pointer",
    onclick: function() {
      runtime.views = runtime.views.filter(function(candidate) { return candidate.id !== view.id; });
      savePartsRuntime();
      refresh();
    },
    children: [rect(0, 0, 68, 26, "#34262a", "#b36b73", 1, 5), text(34, 13, "Delete", 11, "bold", "center")]
  });
  return { type: "group", x: x, y: y, children: body };
}

function buildOption() {
  const width = chart.getWidth();
  const controls = [];
  const subdetectors = [
    { value: "TBPX", label: "TBPX (Barrel)" },
    { value: "TEPX", label: "TEPX (Endcap)" },
    { value: "TFPX", label: "TFPX (Forward)" }
  ];
  controls.push(dropdown("subdetector", 18, "Subdetector", subdetectors, runtime.selection.subdetector, function(value) {
    runtime.selection.subdetector = value;
    runtime.selection.element = "1";
    runtime.selection.part = "complete";
  }));
  controls.push(dropdown("element", 246, runtime.selection.subdetector === "TBPX" ? "Layer" : "Disk", elementOptions(), runtime.selection.element, function(value) {
    runtime.selection.element = value;
  }));
  controls.push(dropdown("part", 474, runtime.selection.subdetector === "TBPX" ? "Quadrant / view" : "Disk part / view", partOptions(), runtime.selection.part, function(value) {
    runtime.selection.part = value;
  }));
  controls.push({
    type: "group", x: 702, y: 32, cursor: "pointer",
    onclick: function() {
      runtime.views.push({ id: runtime.nextId++, subdetector: runtime.selection.subdetector, element: runtime.selection.element, part: runtime.selection.part, size: "medium" });
      savePartsRuntime();
      runtime.open = null;
      refresh();
    },
    children: [rect(0, 0, 100, 32, "#245f46", "#7fc6a4", 1, 5), text(50, 16, "Add panel", 12, "bold", "center")]
  });
  const openOptionCount = runtime.open === "subdetector"
    ? subdetectors.length
    : runtime.open === "element"
      ? elementOptions().length
      : runtime.open === "part" ? partOptions().length : 0;
  const contentTop = runtime.open ? 90 + openOptionCount * 30 : 105;
  if (runtime.views.length === 0) controls.push(text(18, contentTop + 7, "Choose a detector part and select Add panel.", 14, "normal"));
  const gap = 16;
  const availableWidth = width - 36;
  const halfWidth = (availableWidth - gap) / 2;
  const useTwoColumns = width >= 1450;
  let cursorY = contentTop;
  let pendingRow = [];

  function flushRow() {
    if (pendingRow.length === 0) return;
    const rowHeight = Math.max.apply(null, pendingRow.map(function(item) { return item.height; }));
    pendingRow.forEach(function(item, index) {
      controls.push(card(item.view, 18 + index * (halfWidth + gap), cursorY, halfWidth, item.height));
    });
    cursorY += rowHeight + gap;
    pendingRow = [];
  }

  runtime.views.forEach(function(view) {
    const height = viewHeight(view);
    const fullWidth = !useTwoColumns || runtime.views.length === 1 || viewSize(view) === "large";
    if (fullWidth) {
      flushRow();
      controls.push(card(view, 18, cursorY, availableWidth, height));
      cursorY += height + gap;
      return;
    }
    pendingRow.push({ view: view, height: height });
    if (pendingRow.length === 2) flushRow();
  });
  flushRow();
  controls.push(tooltipGraphic());
  return { backgroundColor: "transparent", animationDurationUpdate: 250, animationEasingUpdate: "cubicOut", graphic: controls };
}

return buildOption();
