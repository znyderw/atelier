.pragma library
// Search box of the temas tab: casefolded substring on name and folder.
function filterThemes(items, query) {
    var q = String(query || '').trim().toLowerCase()
    if (!items) return []
    if (!q) return items.slice()
    return items.filter(function(i) {
        return String(i.name || '').toLowerCase().indexOf(q) >= 0 || String(i.folder || '').toLowerCase().indexOf(q) >= 0
    })
}
