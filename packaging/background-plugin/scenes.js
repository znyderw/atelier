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

// Supervisor respawn: 2 s doubling to 60 s; a run of 30 s or more resets it.
// `notify` is true once, on the third fast exit in a row.
var RESTART_FIRST_MS = 2000
var RESTART_MAX_MS = 60000
var STABLE_RUN_MS = 30000
var FAST_EXITS_NOTIFY = 3

function restartBackoff(previous, uptimeMs) {
  var p = previous || { delay: 0, fastExits: 0, notified: false }
  if (uptimeMs >= STABLE_RUN_MS)
    return { delay: RESTART_FIRST_MS, fastExits: 0, notified: false, notify: false }
  var fastExits = p.fastExits + 1
  var notify = !p.notified && fastExits >= FAST_EXITS_NOTIFY
  return { delay: p.delay ? Math.min(p.delay * 2, RESTART_MAX_MS) : RESTART_FIRST_MS,
           fastExits: fastExits, notified: p.notified || notify, notify: notify }
}
