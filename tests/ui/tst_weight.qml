import QtQuick
import QtTest
import "../../ui/front" as Front

TestCase {
    name: 'WeightLabels'

    function test_weight_badge() {
        compare(Front.Style.weightBadge({ weight: { level: 'pesado' } }), 'pesado')
        compare(Front.Style.weightBadge({}), '')
    }

    function test_weight_line() {
        let scene = { kind: 'Cena', weight: { level: 'pesado', vram_mib: 812, cpu_pct: 9.0, measured: '2026-12-05T12:00:00Z' } }
        compare(Front.Style.weightLine(scene), 'peso: pesado · 812 MiB de vídeo · 9% de CPU · medido em 05/12')
        compare(Front.Style.weightLine({ kind: 'Cena' }), 'peso: ainda não medido — aplique para medir')
        compare(Front.Style.weightLine({ kind: 'Estático' }), '')
    }
}
