import os
import selectors
import stat
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError
from atelier.renderers import RendererBusy, RendererPool, renderer_command


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lockdir = self.root / 'locks'
        self.lockdir.mkdir()
        self.logdir = self.root / 'logs'
        self.logdir.mkdir()

    def fake(self, body):
        path = self.root / 'fake-lwe'
        path.write_text(body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return str(path)

    def pool(self, body='#!/bin/sh\nexec sleep 60\n'):
        pool = RendererPool(self.fake(body), self.root / 'assets', self.logdir, self.lockdir)
        self.addCleanup(pool.stop_all)
        return pool

    def test_command_is_exact(self):
        self.assertEqual(renderer_command('/bin/lwe', Path('/a'), 'DP-1', Path('/p/9')),
            ['/bin/lwe', '--silent', '--no-fullscreen-pause', '--fps', '30', '--disable-mouse',
             '--layer', 'background', '--assets-dir', '/a', '--scaling', 'fill',
             '--screen-root', 'DP-1', '--bg', '/p/9'])

    def test_start_stop_releases_lock_and_process(self):
        pool = self.pool()
        pool.start('DP-1', self.root / '9')
        self.assertEqual(pool.running(), {'DP-1': self.root / '9'})
        pid = next(iter(pool._procs.values())).pid
        pool.stop('DP-1')
        self.assertEqual(pool.running(), {})
        self.assertFalse(os.path.exists(f'/proc/{pid}'))
        pool.start('DP-1', self.root / '9')  # lock is free again
        pool.stop('DP-1')

    def test_pid_reports_running_process(self):
        pool = self.pool()
        self.assertIsNone(pool.pid('DP-1'))
        pool.start('DP-1', self.root / '9')
        self.assertEqual(pool.pid('DP-1'), next(iter(pool._procs.values())).pid)
        self.assertIsNone(pool.pid('DP-9'))
        pool.stop('DP-1')
        self.assertIsNone(pool.pid('DP-1'))

    def test_stop_without_renderer_is_noop(self):
        self.pool().stop('DP-9')

    def test_second_start_same_monitor_raises(self):
        pool = self.pool()
        pool.start('DP-1', self.root / '9')
        with self.assertRaisesRegex(AtelierError, 'Já existe um renderizador Atelier neste monitor.'):
            RendererPool(pool.executable, self.root, self.logdir, self.lockdir).start('DP-1', self.root / '9')

    def test_busy_lock_raises_renderer_busy(self):
        pool = self.pool()
        pool.start('DP-1', self.root / '9')
        other = RendererPool(pool.executable, self.root, self.logdir, self.lockdir)
        with self.assertRaises(RendererBusy) as caught:
            other.start('DP-1', self.root / '9')
        self.assertIsInstance(caught.exception, AtelierError)

    def test_pidfd_readable_when_child_exits(self):
        pool = self.pool('#!/bin/sh\nexit 3\n')
        pool.start('DP-1', self.root / '9')
        fds = pool.fds()
        self.assertEqual(list(fds.values()), ['DP-1'])
        with selectors.DefaultSelector() as sel:
            for fd in fds:
                sel.register(fd, selectors.EVENT_READ)
            self.assertTrue(sel.select(timeout=5))
        self.assertEqual(pool.collect('DP-1'), 3)
        self.assertEqual(pool.running(), {})
        self.assertEqual(pool.fds(), {})
        pool.start('DP-1', self.root / '9')  # lock released
        pool.stop('DP-1')


if __name__ == '__main__':
    unittest.main()
