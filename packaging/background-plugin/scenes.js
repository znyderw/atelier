.pragma library
// Line protocol spoken with packaging/scene_supervisor.py (JSON lines).

function wantLine(monitor, project) {
  return JSON.stringify({ cmd: "want", monitor: String(monitor), project: String(project || "") }) + "\n"
}

function controlLine(cmd) {
  return JSON.stringify({ cmd: String(cmd) }) + "\n"
}

function parseLine(text) {
  var ignore = { kind: "ignore", monitor: "", state: "", still: "", message: "" }
  var o
  try { o = JSON.parse(String(text)) } catch (e) { return ignore }
  if (!o || typeof o !== "object") return ignore
  var monitor = typeof o.monitor === "string" ? o.monitor : ""
  if (typeof o.error === "string")
    return { kind: "error", monitor: monitor, state: "", still: "", message: o.error }
  if (typeof o.state === "string" && monitor)
    return { kind: "state", monitor: monitor, state: o.state, still: typeof o.still === "string" ? o.still : "", message: "" }
  if (o.status !== undefined)
    return { kind: "status", monitor: "", state: "", still: "", message: "" }
  return ignore
}

// The photo covers the panel while a project is wanted and its renderer is not live.
function stillVisible(desiredProject, entry) {
  return !!desiredProject && !(entry && entry.state === "live")
}

// Notification bodies are rendered as Pango markup by the daemon.
function escapeMarkup(text) {
  return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
}
