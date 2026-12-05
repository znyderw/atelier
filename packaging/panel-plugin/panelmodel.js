.pragma library
// Pure logic of the bar panel (tabs, filter, weight text, index check); no Quickshell imports.

var TABS = ['todos', 'imagens', 'cenas', 'vídeos', '★']
var KIND_OF_TAB = { 'imagens': 'Estático', 'cenas': 'Cena', 'vídeos': 'Vídeo' }

function filterItems(items, tab, query) {
  var q = String(query || '').trim().toLowerCase()
  return (items || []).filter(function (i) {
    if (tab === '★') { if (!i.favorite) return false }
    else if (KIND_OF_TAB[tab] && i.kind !== KIND_OF_TAB[tab]) return false
    return q === '' || String(i.search || '').indexOf(q) >= 0
  })
}

function nextTab(tab, step) {
  var n = TABS.length
  var at = TABS.indexOf(tab)
  if (at < 0) at = 0
  return TABS[((at + step) % n + n) % n]
}

function weightText(item) {
  var w = item && item.weight
  return w ? w.level + ' · ' + w.vram_mib + ' MiB' : ''
}

function validIndex(doc) {
  return !!doc && typeof doc === 'object' && doc.version === 2 && Array.isArray(doc.items)
    && !!doc.current && typeof doc.current === 'object'
}

// Transient status messages that a later valid index must clear.
function isTransientStatus(s) { return /atualizando…$/.test(String(s || '')) }
