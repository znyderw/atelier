import importlib.util
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('engine_bridge', ROOT / 'packaging/engine_bridge.py')
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


class RendererCommand(unittest.TestCase):
    def command(self):
        return bridge.renderer_command('/usr/bin/linux-wallpaperengine', Path('/a/assets'),
                                       'HDMI-A-1', Path('/w/123'))

    def test_never_plays_audio(self):
        self.assertIn('--silent', self.command())

    def test_native_fullscreen_pause_is_disabled(self):
        # The native pause is global: fullscreen on one monitor froze the other.
        self.assertIn('--no-fullscreen-pause', self.command())

    def test_targets_only_its_monitor_and_project(self):
        cmd = self.command()
        self.assertEqual(cmd[0], '/usr/bin/linux-wallpaperengine')
        self.assertEqual(cmd[cmd.index('--screen-root') + 1], 'HDMI-A-1')
        self.assertEqual(cmd[cmd.index('--bg') + 1], '/w/123')
        self.assertEqual(cmd[cmd.index('--assets-dir') + 1], '/a/assets')
        self.assertEqual(cmd.count('--screen-root'), 1)

    def test_renderer_accepts_every_flag(self):
        exe = __import__('shutil').which('linux-wallpaperengine')
        if not exe: self.skipTest('linux-wallpaperengine not installed')
        help_text = subprocess.run([exe, '--help'], capture_output=True, text=True, timeout=10)
        text = help_text.stdout + help_text.stderr
        for flag in (a for a in self.command()[1:] if a.startswith('--')):
            self.assertIn(flag, text)


class BridgeEntry(unittest.TestCase):
    def run_bridge(self, *args, home=None):
        env = dict(os.environ, HOME=home) if home else None
        return subprocess.run([sys.executable, str(ROOT / 'packaging/engine_bridge.py'), *args],
                              capture_output=True, text=True, timeout=20, env=env)

    def test_pick_is_no_longer_an_action(self):
        result = self.run_bridge('pick')
        self.assertEqual(result.returncode, 1)
        self.assertIn('Operação de integração inválida.', result.stderr)

    def test_does_not_depend_on_legacy_picker_module(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertFalse((Path(home) / '.local/share/omarchy-wallpaper-engine/picker.py').exists())
            result = self.run_bridge('render', '/etc', 'DP-1', home=home)
        self.assertEqual(result.returncode, 1)
        self.assertIn('Projeto fora das bibliotecas Steam reconhecidas.', result.stderr)

    def test_rejects_unknown_action(self):
        result = self.run_bridge('format-disk')
        self.assertEqual(result.returncode, 1)
        self.assertIn('inválida', result.stderr)

    def test_rejects_unsafe_monitor_name(self):
        result = self.run_bridge('render', '/tmp', 'DP-1; rm -rf ~')
        self.assertEqual(result.returncode, 1)
        self.assertIn('Monitor inválido', result.stderr)

    def test_rejects_project_outside_steam(self):
        result = self.run_bridge('render', '/etc', 'DP-1')
        self.assertEqual(result.returncode, 1)
        self.assertIn('fora das bibliotecas', result.stderr)


if __name__ == '__main__':
    unittest.main()
