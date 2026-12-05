"""One linux-wallpaperengine process per monitor, supervised by a single owner."""
import fcntl
import os
import re
import signal
import subprocess
import time
from pathlib import Path

from atelier.core import AtelierError
from atelier.playback_policy import _die_with_parent, reap_stale


def renderer_command(renderer, assets, screen, project):
    # --silent: no wallpaper plays audio (D-004). --no-fullscreen-pause: the
    # native pause is global and froze the other monitor; the per-monitor
    # policy in playback_policy decides instead (D-003).
    return [str(renderer), '--silent', '--no-fullscreen-pause', '--fps', '30', '--disable-mouse',
            '--layer', 'background', '--assets-dir', str(assets), '--scaling', 'fill',
            '--screen-root', screen, '--bg', str(project)]


class RendererBusy(AtelierError):
    """Another owner holds the monitor's lock (e.g. a renderer still exiting)."""


class RendererPool:
    def __init__(self, executable, assets, logdir, lockdir):
        self.executable = str(executable)
        self.assets = Path(assets)
        self.logdir = Path(logdir)
        self.lockdir = Path(lockdir)
        self._procs = {}      # monitor -> Popen
        self._pidfds = {}     # monitor -> pidfd
        self._locks = {}      # monitor -> open lock file
        self._projects = {}   # monitor -> project Path

    def start(self, monitor, project):
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+', monitor):
            raise AtelierError('Monitor inválido.')
        if monitor in self._procs:
            raise AtelierError('Já existe um renderizador Atelier neste monitor.')
        self.lockdir.mkdir(parents=True, exist_ok=True)
        self.logdir.mkdir(parents=True, exist_ok=True)
        lock = (self.lockdir / f'{monitor}.lock').open('a')
        try:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RendererBusy('Já existe um renderizador Atelier neste monitor.') from None
            reap_stale(self.executable, monitor)
            command = renderer_command(self.executable, self.assets, monitor, project)
            with (self.logdir / f'{monitor}.log').open('ab', buffering=0) as log:
                proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=log, preexec_fn=_die_with_parent)
            try:
                pidfd = os.pidfd_open(proc.pid)
            except OSError:
                proc.kill()
                proc.wait()
                raise
        except BaseException:
            lock.close()
            raise
        self._procs[monitor] = proc
        self._pidfds[monitor] = pidfd
        self._locks[monitor] = lock
        self._projects[monitor] = Path(project)

    def _release(self, monitor):
        self._procs.pop(monitor, None)
        self._projects.pop(monitor, None)
        for table in (self._pidfds, self._locks):
            handle = table.pop(monitor, None)
            if handle is None:
                continue
            if isinstance(handle, int):
                os.close(handle)
            else:
                handle.close()  # closing also drops the flock

    def stop(self, monitor, timeout=3.0):
        proc = self._procs.get(monitor)
        if proc is None:
            return
        try:
            if proc.poll() is None:
                # A stopped (SIGSTOP) process only acts on SIGTERM after SIGCONT.
                for sig in (signal.SIGCONT, signal.SIGTERM):
                    proc.send_signal(sig)
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        finally:
            self._release(monitor)

    def stop_all(self, timeout=3.0):
        for monitor in list(self._procs):
            self.stop(monitor, timeout)

    def fds(self):
        return {fd: monitor for monitor, fd in self._pidfds.items()}

    def collect(self, monitor):
        proc = self._procs.get(monitor)
        if proc is None:
            return 0
        try:
            return proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            return proc.wait()
        finally:
            self._release(monitor)

    def running(self):
        return dict(self._projects)

    def pid(self, monitor):
        proc = self._procs.get(monitor)
        return proc.pid if proc is not None else None
