.pragma library
// Pure logic for the carousel selector (no QML or I/O).

// Index JSON -> {items, current}; null when invalid or without items.
function parseIndex(text) {
  var o
  try { o = JSON.parse(String(text)) } catch (e) { return null }
  if (!o || typeof o !== "object" || !Array.isArray(o.items) || o.items.length === 0) return null
  return { items: o.items, current: (o.current && typeof o.current === "object") ? o.current : {} }
}

// Position of the item currently applied on the monitor; 0 when not found.
function startIndex(items, current, monitor) {
  var id = (current || {})[monitor]
  for (var i = 0; i < items.length; i++)
    if (items[i].id === id) return i
  return 0
}

function badge(kind) {
  if (kind === "Cena") return "CENA"
  if (kind === "Vídeo") return "VID"
  return "IMG"
}

// Wheel deltas accumulate; every 120 units is one step (down/negative = right).
function wheel(acc, delta) {
  var total = acc + delta
  return { steps: -Math.trunc(total / 120) || 0, acc: (total % 120) || 0 }
}

function applyCommand(cli, id, monitor) {
  return [cli, "apply", id, "--monitor", monitor]
}

function shouldApply(item, current, monitor) {
  return item.id !== (current || {})[monitor]
}

function isVideo(path) {
  var p = String(path || "")
  return p.length > 0 && !/\.gif$/i.test(p)
}

// Absolute path -> file:// URL, percent-encoding each segment ('#', '?', '%', spaces...).
function fileUrl(path) {
  var p = String(path || "")
  if (p === "") return ""
  return "file://" + p.split("/").map(encodeURIComponent).join("/")
}
