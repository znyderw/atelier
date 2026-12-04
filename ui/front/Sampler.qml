import QtQuick

// Five representative colours of an image, dark to light, for the "cores" row.
// Draws a tiny copy of the thumbnail and averages luminance quantiles.
Canvas {
    id: sampler
    property string source: ''
    property var colors: []
    width: 32; height: 18
    opacity: 0
    renderStrategy: Canvas.Immediate
    onSourceChanged: {
        colors = []
        if (!source) return
        if (isImageLoaded(source)) requestPaint(); else loadImage(source)
    }
    onImageLoaded: requestPaint()
    function hex(v) { var s = Math.round(v).toString(16); return s.length < 2 ? '0' + s : s }
    onPaint: {
        if (!source || !isImageLoaded(source)) return
        var ctx = getContext('2d')
        ctx.clearRect(0, 0, width, height)
        ctx.drawImage(source, 0, 0, width, height)
        var data = ctx.getImageData(0, 0, width, height).data, px = []
        for (var i = 0; i + 3 < data.length; i += 4)
            px.push([data[i], data[i + 1], data[i + 2], 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]])
        if (!px.length) return
        px.sort(function(a, b) { return a[3] - b[3] })
        var out = [], n = 5
        for (var k = 0; k < n; ++k) {
            var from = Math.floor(k * px.length / n), to = Math.max(from + 1, Math.floor((k + 1) * px.length / n))
            var r = 0, g = 0, b = 0
            for (var j = from; j < to; ++j) { r += px[j][0]; g += px[j][1]; b += px[j][2] }
            var c = to - from
            out.push('#' + hex(r / c) + hex(g / c) + hex(b / c))
        }
        colors = out
    }
}
