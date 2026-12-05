import QtQuick
import QtTest
import "../../packaging/background-plugin/scenes.js" as Scenes
TestCase {
    name: 'SceneSupervisorProtocol'
    function test_want_line() { compare(Scenes.wantLine("DP-1", "/p/1"), '{"cmd":"want","monitor":"DP-1","project":"/p/1"}\n') }
    function test_clear_on_theme_change() { compare(JSON.parse(Scenes.wantLine("DP-1", "")).project, "") }
    function test_control_line() { compare(Scenes.controlLine("suspend"), '{"cmd":"suspend"}\n') }
    function test_parse_state() { var r = Scenes.parseLine('{"monitor":"DP-1","state":"still","still":"/c/1.png"}'); compare(r.kind, "state"); compare(r.still, "/c/1.png") }
    function test_parse_live() { var r = Scenes.parseLine('{"monitor":"DP-1","state":"live"}'); compare(r.kind, "state"); compare(r.state, "live"); compare(r.still, "") }
    function test_parse_error() { var r = Scenes.parseLine('{"error":"x","monitor":"DP-1"}'); compare(r.kind, "error"); compare(r.message, "x"); compare(r.monitor, "DP-1") }
    function test_parse_status() { compare(Scenes.parseLine('{"status":{}}').kind, "status") }
    function test_parse_garbage_ignored() { compare(Scenes.parseLine("{").kind, "ignore"); compare(Scenes.parseLine('{"x":1}').kind, "ignore") }
    function test_still_visible() {
        verify(Scenes.stillVisible("/p/1", undefined)); verify(Scenes.stillVisible("/p/1", {state:"still"}))
        verify(!Scenes.stillVisible("/p/1", {state:"live"})); verify(!Scenes.stillVisible("", {state:"still"})) }
    function test_escape_markup() { compare(Scenes.escapeMarkup("a<b>&c"), "a&lt;b&gt;&amp;c"); compare(Scenes.escapeMarkup("<i>x</i>"), "&lt;i&gt;x&lt;/i&gt;") }
}
