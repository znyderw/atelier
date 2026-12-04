import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from atelier.playback_policy import occupied, reap_stale, stale_renderers

FAKE = 'atelier-fake-renderer'


def fake_renderer(screen):
    """A sleeping process whose argv looks like a renderer for `screen`."""
    code = 'import time; time.sleep(60)'
    return subprocess.Popen(['bash', '-c', f'exec -a {FAKE} "$0" -c "$1" --screen-root "$2"',
                             sys.executable, code, screen])


def gone(proc, timeout=6):
    try:
        proc.wait(timeout=timeout)
        return True
    except subprocess.TimeoutExpired:
        return False


class PlaybackPolicy(unittest.TestCase):
    def test_reaps_only_stale_renderers_on_same_monitor(self):
        same, other = fake_renderer('DP-1'), fake_renderer('HDMI-A-1')
        try:
            deadline = time.monotonic() + 5
            while same.pid not in stale_renderers(FAKE, 'DP-1') and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertEqual(stale_renderers(FAKE, 'DP-1'), [same.pid])
            os.kill(same.pid, 19)  # SIGSTOP: a paused orphan defers SIGTERM
            reap_stale(FAKE, 'DP-1', timeout=2)
            self.assertTrue(gone(same))
            self.assertIsNone(other.poll())
        finally:
            for proc in (same, other):
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()

    def test_renderer_dies_when_bridge_is_killed(self):
        with tempfile.TemporaryDirectory() as temp:
            pidfile = Path(temp) / 'pid'
            worker = '''
import sys
from atelier import playback_policy as p
p.query = lambda kind: [{'id':0,'name':'DP-1'}] if kind == 'monitors' else []
code = 'import os,time; from pathlib import Path; Path('+repr(sys.argv[1])+').write_text(str(os.getpid())); time.sleep(60)'
p.run_renderer([sys.executable, '-c', code], 'DP-1')
'''
            proc = subprocess.Popen([sys.executable, '-c', worker, str(pidfile)], cwd=ROOT)
            try:
                deadline = time.monotonic() + 8
                while not pidfile.exists() and time.monotonic() < deadline:
                    time.sleep(.1)
                pid = int(pidfile.read_text())
                proc.kill()
                proc.wait()
                deadline = time.monotonic() + 5
                while Path(f'/proc/{pid}').exists() and time.monotonic() < deadline:
                    time.sleep(.1)
                self.assertFalse(Path(f'/proc/{pid}').exists())
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()

    def test_visible_windows_and_workspaces(self):
        monitors = [{'id': 0, 'name': 'DP-1', 'activeWorkspace': {'id': 1},
                     'specialWorkspace': {'id': 0}}]
        client = {'mapped': True, 'hidden': False, 'monitor': 0, 'workspace': {'id': 1}}
        self.assertTrue(occupied('DP-1', monitors, [client]))
        self.assertFalse(occupied('DP-1', monitors, []))
        for change in ({'hidden': True}, {'mapped': False}, {'monitor': 1},
                       {'workspace': {'id': 2}}, {'workspace': {'id': -99}}):
            self.assertFalse(occupied('DP-1', monitors, [dict(client, **change)]))
        self.assertTrue(occupied('DP-1', monitors, [dict(client, pinned=True, workspace={'id': 2})]))
        monitors[0]['specialWorkspace']['id'] = -99
        self.assertTrue(occupied('DP-1', monitors, [dict(client, workspace={'id': -99})]))

    def test_fullscreen_on_one_monitor_leaves_the_other_free(self):
        # The reported bug: a fullscreen game on DP-1 must not pause HDMI-A-1.
        monitors = [{'id': 0, 'name': 'DP-1', 'activeWorkspace': {'id': 1}},
                    {'id': 1, 'name': 'HDMI-A-1', 'activeWorkspace': {'id': 6}}]
        game = {'mapped': True, 'hidden': False, 'monitor': 0, 'workspace': {'id': 1},
                'fullscreen': 2}
        self.assertTrue(occupied('DP-1', monitors, [game]))
        self.assertFalse(occupied('HDMI-A-1', monitors, [game]))
        hidden_ws = {'mapped': True, 'monitor': 1, 'workspace': {'id': 7}}
        self.assertFalse(occupied('HDMI-A-1', monitors, [game, hidden_ws]))

    def test_unknown_monitor_counts_as_occupied(self):
        self.assertTrue(occupied('DP-9', [{'id': 0, 'name': 'DP-1'}], []))

    def test_missing_fields_do_not_crash(self):
        monitors = [{'id': 0, 'name': 'DP-1'}]
        self.assertFalse(occupied('DP-1', monitors, [{}, {'monitor': 0}]))

    def run_worker(self, query_code, child_code, timeout=12):
        worker = f'''
import sys
from atelier import playback_policy as p
{query_code}
sys.exit(p.run_renderer([sys.executable, '-c', {child_code!r}], 'DP-1'))
'''
        return subprocess.run([sys.executable, '-c', worker], cwd=ROOT, timeout=timeout)

    def test_child_exit_code_is_returned(self):
        result = self.run_worker("p.query = lambda kind: []", 'import sys; sys.exit(3)')
        self.assertEqual(result.returncode, 3)

    def test_hyprland_failure_never_leaves_wallpaper_frozen(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'state'
            # The child reports its own scheduler state after the policy ran twice.
            child = ('import time,os; time.sleep(5); '
                     f'open({str(out)!r},"w").write(open("/proc/self/stat").read().rsplit(") ",1)[1][0])')
            query = ("import subprocess\n"
                     "def q(kind): raise subprocess.CalledProcessError(1, 'hyprctl')\n"
                     "p.query = q")
            result = self.run_worker(query, child)
            self.assertEqual(result.returncode, 0)
            self.assertNotEqual(out.read_text(), 'T')

    def test_paused_child_resumes_and_is_reaped_on_shutdown(self):
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / 'occupied'
            marker.touch()
            pidfile = Path(temp) / 'pid'
            worker = '''
import sys
from pathlib import Path
from atelier import playback_policy as p
marker, pidfile = map(Path, sys.argv[1:])
p.query = lambda kind: ([{'id':0,'name':'DP-1','activeWorkspace':{'id':1}}] if kind == 'monitors' else
    ([{'mapped':True,'monitor':0,'workspace':{'id':1}}] if marker.exists() else []))
code = 'import os,time; from pathlib import Path; Path('+repr(str(pidfile))+').write_text(str(os.getpid())); time.sleep(60)'
p.run_renderer([sys.executable, '-c', code], 'DP-1')
'''
            proc = subprocess.Popen([sys.executable, '-c', worker, str(marker), str(pidfile)], cwd=ROOT)
            try:
                def wait_for(predicate):
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        if predicate(): return
                        time.sleep(.1)
                    self.fail('Timed out waiting for renderer state')
                wait_for(pidfile.exists)
                pid = int(pidfile.read_text())
                def stopped():
                    return Path(f'/proc/{pid}/stat').read_text().split(') ')[1].startswith('T')
                wait_for(stopped)
                marker.unlink()
                wait_for(lambda: not stopped())
                marker.touch()
                wait_for(stopped)
                proc.terminate()
                self.assertEqual(proc.wait(timeout=6), 0)
                self.assertFalse(Path(f'/proc/{pid}').exists())
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=6)
