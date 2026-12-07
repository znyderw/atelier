.pragma library
// Workshop ids waiting on Steam: {<wid>: {kind: 'install'|'remove', since: ms}}.
var WINDOW_MS = 15 * 60 * 1000
var TICK_MS = 10000

function add(pending, wid, kind, now) {
    var next = Object.assign({}, pending)
    next[wid] = { kind: kind, since: now }
    return next
}

function settle(pending, installed, now, windowMs) {
    var next = {}, expired = []
    for (var wid in pending) {
        var p = pending[wid]
        if ((p.kind === 'install') === !!installed[wid]) continue
        if (now - p.since > windowMs) expired.push(wid)
        else next[wid] = p
    }
    return { pending: next, expired: expired }
}
