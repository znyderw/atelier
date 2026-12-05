import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from atelier.cli import main
from atelier.core import Paths, Store, Library, atomic_json
from atelier.index import index_path

MONS = [{'name': 'DP-1', 'focused': True}, {'name': 'HDMI-A-1', 'focused': False}]

class FakeDesktop:
    def __init__(self, mons=MONS): self.applied = []; self.mons = mons
    def monitors(self): return self.mons
    def apply_wallpaper(self, item, monitor): self.applied.append((item['id'], monitor))

class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.p = Paths(root/'home', root/'stock', root/'data')
        self.desk = FakeDesktop()
        patch = mock.patch('atelier.index.Desktop', lambda *a, **k: self.desk); patch.start(); self.addCleanup(patch.stop)
        self.n = 0

    def local(self, name):
        self.n += 1
        d = self.p.home/'Wallpapers'; d.mkdir(parents=True, exist_ok=True)
        (d/(name+'.png')).write_bytes(b'img%d' % self.n)

    def scene(self, id):
        proj = self.p.home/'.local/share/Steam/steamapps/workshop/content/431960'/id; proj.mkdir(parents=True)
        (proj/'preview.jpg').write_bytes(b'x')
        (proj/'project.json').write_text(json.dumps({'type': 'scene', 'title': 'Cena '+id, 'preview': 'preview.jpg'}))

    def ids(self): return {w['name']: w['id'] for w in Library(self.p, Store(self.p)).wallpapers()}

    def run_cli(self, *argv, rng=None):
        out, err = io.StringIO(), io.StringIO()
        kw = {'rng': rng} if rng else {}
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv), paths=self.p, desktop_factory=lambda p, s: self.desk, **kw)
        return code, out.getvalue(), err.getvalue()

    def set_current(self, wid, monitor='DP-1'):
        path = next(w['path'] for w in Library(self.p, Store(self.p)).wallpapers() if w['id'] == wid)
        base = str((self.p.current/'background').resolve())
        atomic_json(self.p.monitors, {'base': base, 'monitors': {monitor: path}})

    def test_apply_uses_focused_monitor_and_reindexes(self):
        self.local('a'); wid = self.ids()['a']
        code, _, err = self.run_cli('apply', wid)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.desk.applied, [(wid, 'DP-1')])
        self.assertTrue(index_path(self.p).exists())

    def test_apply_survives_index_failure(self):
        self.local('a'); wid = self.ids()['a']
        with mock.patch('atelier.cli.write_index', side_effect=OSError('disco cheio')):
            code, _, err = self.run_cli('apply', wid)
        self.assertEqual(code, 0); self.assertEqual(self.desk.applied, [(wid, 'DP-1')])
        self.assertIn('Aviso', err); self.assertNotIn('Traceback', err); self.assertEqual(len(err.strip().splitlines()), 1)

    def test_unexpected_error_is_one_line(self):
        with mock.patch('atelier.cli.Library', side_effect=RuntimeError('boom')):
            code, _, err = self.run_cli('random')
        self.assertEqual(code, 1); self.assertNotIn('Traceback', err); self.assertEqual(len(err.strip().splitlines()), 1)

    def test_apply_unknown_id_fails_cleanly(self):
        code, _, err = self.run_cli('apply', 'nope')
        self.assertEqual(code, 1); self.assertIn('Wallpaper não encontrado', err); self.assertNotIn('Traceback', err)

    def test_random_kind_and_avoids_current(self):
        self.scene('1'); self.scene('2'); self.local('img')
        ids = self.ids(); cenas = [ids['Cena 1'], ids['Cena 2']]
        self.set_current(cenas[0])
        class Rng:
            def choice(self, seq): self.seq = list(seq); return seq[0]
        rng = Rng()
        code, _, err = self.run_cli('random', '--kind', 'cenas', rng=rng)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.desk.applied, [(cenas[1], 'DP-1')])
        self.assertEqual(len(rng.seq), 1)

    def test_random_single_candidate_applies_itself(self):
        self.scene('1'); wid = self.ids()['Cena 1']; self.set_current(wid)
        code, _, err = self.run_cli('random', '--kind', 'cenas')
        self.assertEqual(code, 0, err); self.assertEqual(self.desk.applied, [(wid, 'DP-1')])

    def test_random_favorites(self):
        self.local('a'); wid = self.ids()['a']
        code, _, err = self.run_cli('random', '--kind', 'favoritos')
        self.assertEqual(code, 1); self.assertIn('Nenhum wallpaper', err)
        Store(self.p).favorite(wid)
        code, _, err = self.run_cli('random', '--kind', 'favoritos')
        self.assertEqual(code, 0, err); self.assertEqual(self.desk.applied, [(wid, 'DP-1')])

    def test_current_prints_id_and_name(self):
        self.local('a'); wid = self.ids()['a']; self.set_current(wid)
        code, out, _ = self.run_cli('current')
        self.assertEqual((code, out), (0, f'{wid}\ta\n'))
        code, out, _ = self.run_cli('current', '--monitor', 'HDMI-A-1')
        self.assertEqual((code, out), (0, ''))

    def test_reindex_prints_path(self):
        code, out, _ = self.run_cli('reindex')
        self.assertEqual(code, 0); self.assertEqual(out.strip(), str(index_path(self.p)))

    def test_invalid_monitor_rejected(self):
        self.local('a')
        code, _, err = self.run_cli('apply', self.ids()['a'], '--monitor', 'a;b')
        self.assertEqual(code, 1); self.assertIn('Monitor inválido', err); self.assertEqual(self.desk.applied, [])

    def test_no_focused_monitor_fails(self):
        self.desk.mons = [{'name': 'DP-1', 'focused': False}]
        self.local('a')
        code, _, err = self.run_cli('apply', self.ids()['a'])
        self.assertEqual(code, 1); self.assertIn('monitor', err.lower())

    def test_bad_arguments_exit_1(self):
        code, _, err = self.run_cli('bogus')
        self.assertEqual(code, 1); self.assertNotIn('Traceback', err)

    def test_executable_runs(self):
        r = subprocess.run([str(ROOT/'atelier-cli'), '--help'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

if __name__ == '__main__': unittest.main()
