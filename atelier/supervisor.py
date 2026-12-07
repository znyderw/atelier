"""One process for every monitor: start and stop each scene renderer on events.

It wakes only on stdin, the Hyprland event socket, a renderer exit (pidfd) or
a scheduled deadline. Protocol: JSON lines in (want/suspend/resume/status),
JSON lines out (live/still/error/status), flushed per line.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import time

from atelier.core import AtelierError, Paths, workshop_items
from atelier.hypr_events import connect, split_events
from atelier.playback_policy import occupied, reap_stale
from atelier.renderers import RendererBusy
from atelier.scene_rules import DEBOUNCE_SECONDS, decide
from atelier.stills import still_for
from atelier.weight import (MIN_SAMPLES, SAMPLE_EVERY, SAMPLE_WINDOW, cpu_ticks,
                            process_tree, query_vram)

LIVE_AFTER = 1.0
STOP_GRACE = 0.15
MAX_RESTARTS = 3
RESTART_WINDOW = 60.0
RECONNECT_FIRST = 1.0
RECONNECT_MAX = 30.0
RETRY_FIRST = 0.5          # failed or busy start: re-evaluate after this...
RETRY_MAX = 5.0            # ...doubling up to this
BUSY_REPORT_AFTER = 10.0   # a lock still busy after this is reported once
BUFFER_LIMIT = 64 * 1024
MONITOR = re.compile(r'[A-Za-z0-9_.:-]+')
QUERY_ERRORS = (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError)
SAMPLER_ERRORS = (OSError, ValueError)


class _Stop(Exception):
    """SIGTERM, or stdout closed: the shell is gone."""


def _workshop_projects():
    return {item['project'] for item in workshop_items(Paths())}


class Sampler:
    """Real measurements of one renderer's process tree (VRAM via nvidia-smi, CPU via /proc)."""
    def __init__(self, store, query=query_vram, proc=Path('/proc')):
        self.store, self._query, self._proc = store, query, Path(proc)

    def tree(self, pid):
        return process_tree(pid, self._proc)

    def ticks(self, pids):
        return cpu_ticks(pids, self._proc)

    def vram(self, pids):
        if not pids:
            return None
        table = self._query()
        found = [table[pid] for pid in pids if pid in table]
        return sum(found) if found else None


class Supervisor:
    def __init__(self, pool, query, cache, out, clock=time.monotonic, projects=None,
                 sampler=None):
        self.pool, self.query, self.cache, self.out = pool, query, Path(cache), out
        self.clock = clock
        self.sampler = sampler      # None: no weight measurement
        self.sampling = {}          # monitor -> sampling window of the current renderer
        self._list_projects = projects or _workshop_projects
        self._projects = None
        self.wants = {}             # monitor -> resolved project path
        self.suspended = False
        self.live = frozenset()     # decided live set (scene_rules)
        self.covered_since = {}
        self.eval_at = None         # want/event re-evaluation
        self.wake_at = None         # hold deadline from scene_rules
        self.stop_at = {}           # monitor -> stop deadline after 'still'
        self.live_at = {}           # monitor -> 'live' report deadline
        self.failures = {}          # monitor -> recent failure times
        self.given_up = set()
        self.retry = {}             # monitor -> (since, next delay, reported)
        self._query_backoff = RECONNECT_FIRST
        self.sock = None
        self._sockbuf = b''
        self._env = None
        self._backoff = RECONNECT_FIRST
        self.reconnect_at = None

    # -- output ---------------------------------------------------------
    def _emit(self, value):
        try:
            self.out.write(json.dumps(value, ensure_ascii=False) + '\n')
            self.out.flush()
        except BrokenPipeError:
            self._silence()
            raise _Stop() from None

    def _silence(self):
        # Avoid a second BrokenPipeError when the interpreter flushes at exit.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, self.out.fileno())
            os.close(devnull)
        except (OSError, ValueError, AttributeError):
            pass

    def _error(self, message, monitor=None):
        self._emit({'error': message, 'monitor': monitor} if monitor else {'error': message})

    def _still(self, monitor, project):
        try:
            still = str(still_for(self.cache, project))
        except (AtelierError, OSError):
            still = ''
        self._emit({'monitor': monitor, 'state': 'still', 'still': still})

    # -- input ----------------------------------------------------------
    def _schedule(self, when):
        self.eval_at = when if self.eval_at is None else min(self.eval_at, when)

    def _known(self, project):
        if self._projects is None or project not in self._projects:
            self._projects = set(self._list_projects())
        return project in self._projects

    def handle_line(self, line):
        try:
            command = json.loads(line)
        except ValueError:
            return self._error('Comando JSON inválido.')
        cmd = command.get('cmd') if isinstance(command, dict) else None
        if cmd == 'want':
            monitor, project = command.get('monitor'), command.get('project')
            if not isinstance(monitor, str) or not MONITOR.fullmatch(monitor):
                return self._error('Monitor inválido.')
            if not isinstance(project, str):
                return self._error('Projeto inválido.', monitor)
            resolved = ''
            if project:
                resolved = str(Path(project).resolve()) if os.path.isabs(project) else ''
                if not resolved or not self._known(resolved):
                    return self._error('Projeto fora do Workshop.', monitor)
                if (self.wants.get(monitor) == resolved and monitor not in self.stop_at
                        and monitor not in self.live_at
                        and self.pool.running().get(monitor) == Path(resolved)):
                    self._emit({'monitor': monitor, 'state': 'live'})  # the shell forgot it
                self.wants[monitor] = resolved
            else:
                self.wants.pop(monitor, None)
            self.failures.pop(monitor, None)
            self.retry.pop(monitor, None)
            self.given_up.discard(monitor)
        elif cmd in ('suspend', 'resume'):
            self.suspended = cmd == 'suspend'
        elif cmd == 'status':
            live = sorted(m for m in self.pool.running() if m not in self.stop_at)
            return self._emit({'status': {'suspended': self.suspended,
                                          'wants': dict(self.wants), 'live': live}})
        else:
            return self._error('Comando desconhecido.')
        self._schedule(self.clock())

    def handle_events(self, names):
        if names:
            self._schedule(self.clock() + DEBOUNCE_SECONDS)

    # -- decisions ------------------------------------------------------
    def _evaluate(self, now):
        try:
            monitors, clients = self.query('monitors'), self.query('clients')
            present = {m['name']: occupied(m['name'], monitors, clients) for m in monitors}
        except QUERY_ERRORS:
            if self.suspended:  # suspend needs no snapshot: stop everything
                self.live = frozenset()
                self._apply(frozenset(), set(self.pool.running()), now)
            else:  # keep the current state and try again later
                self._schedule(now + self._query_backoff)
                self._query_backoff = min(self._query_backoff * 2, RECONNECT_MAX)
            return
        self._query_backoff = RECONNECT_FIRST
        wants = {m: p for m, p in self.wants.items() if m not in self.given_up}
        decision = decide(now, wants, present, self.covered_since, self.live, self.suspended)
        self.live, self.covered_since = decision.live, decision.covered_since
        self.wake_at = decision.wake_at
        self._apply(decision.live, present, now)

    def _apply(self, target, present, now):
        for monitor in self.retry.keys() - target:
            del self.retry[monitor]
        for monitor, project in self.pool.running().items():
            want = Path(self.wants[monitor]) if self.wants.get(monitor) else None
            if monitor in target and want == project:
                if self.stop_at.pop(monitor, None) is not None:
                    self.live_at[monitor] = now  # revived during the grace period
                continue
            if monitor not in self.stop_at:
                self._still(monitor, want or project)
            self.live_at.pop(monitor, None)
            if monitor in target or monitor not in present:
                # New project, or the output is gone: nothing to show meanwhile.
                self.stop_at.pop(monitor, None)
                self._finish_sample(monitor)
                self.pool.stop(monitor)
            else:
                self.stop_at.setdefault(monitor, now + STOP_GRACE)
        for monitor in sorted(target - self.pool.running().keys()):
            self._start(monitor, now)

    def _start(self, monitor, now, counted=False):
        """Start a renderer; on failure retry on a backoff, never on a poll.

        A busy lock (an old owner still exiting) is not a failure: it is retried
        quietly and reported once if it is still busy after BUSY_REPORT_AFTER.
        `counted`: the caller already counted this failure (a crash).
        """
        project = Path(self.wants[monitor])
        try:
            self.pool.start(monitor, project)
        except AtelierError as exc:
            since, delay, reported = self.retry.get(monitor, (now, RETRY_FIRST, False))
            if isinstance(exc, RendererBusy):
                again = now - since < BUSY_REPORT_AFTER
                report = not again and not reported
            else:
                report = not reported
                again = counted or not self._failed(monitor, now)
            if report:
                self._error(str(exc), monitor)
            if monitor not in self.retry and not counted:
                self._still(monitor, project)
            self.retry[monitor] = (since, min(delay * 2, RETRY_MAX), reported or report)
            if again:
                self._schedule(now + delay)
            return
        self.retry.pop(monitor, None)
        self.live_at[monitor] = now + LIVE_AFTER
        self._begin_sample(monitor, project, now)

    def _failed(self, monitor, now):
        """Count a failure; True when the monitor exceeded its restarts."""
        recent = [t for t in self.failures.get(monitor, []) if now - t < RESTART_WINDOW]
        recent.append(now)
        self.failures[monitor] = recent
        if len(recent) <= MAX_RESTARTS:
            return False
        self.given_up.add(monitor)
        self.live = self.live - {monitor}
        return True

    def handle_exit(self, monitor):
        if monitor not in self.pool.running():
            return
        project = self.pool.running()[monitor]
        self._finish_sample(monitor)
        self.pool.collect(monitor)
        self.live_at.pop(monitor, None)
        if self.stop_at.pop(monitor, None) is not None or monitor not in self.live:
            return
        if not self.wants.get(monitor) or Path(self.wants[monitor]) != project:
            return
        now = self.clock()
        try:  # the renderer exits when its output is unplugged: not a crash
            present = any(m.get('name') == monitor for m in self.query('monitors'))
        except QUERY_ERRORS + (AttributeError,):
            present = True
        if not present:
            self.live = self.live - {monitor}
            self._still(monitor, project)
            self._schedule(now)
            return
        if self._failed(monitor, now):
            self._error('O renderizador deste monitor parou repetidamente.', monitor)
            self._still(monitor, project)
        else:
            self._still(monitor, project)  # the selector shows the photo meanwhile
            self._start(monitor, now, counted=True)

    # -- weight sampling (only +5..+30 s after each start) ---------------
    def _begin_sample(self, monitor, project, now):
        self._finish_sample(monitor)
        if self.sampler is None:
            return
        pid = self.pool.pid(monitor)
        if pid is None:
            return
        # CPU baseline is the +5 s sample: the first interval is asset load / shader compile.
        self.sampling[monitor] = {'project': Path(project), 'pid': pid,
                                  'next': now + SAMPLE_EVERY, 'end': now + SAMPLE_WINDOW,
                                  'ticks': None, 'at': now, 'vram': 0, 'cpu': 0.0, 'n': 0}

    def _sample(self, monitor, entry, now):
        if self.pool.pid(monitor) != entry['pid']:
            return self._finish_sample(monitor)  # another process: the window is over
        try:
            pids = self.sampler.tree(entry['pid'])
            ticks = self.sampler.ticks(pids)
            vram = self.sampler.vram(pids)
        except SAMPLER_ERRORS:
            vram = None
        else:
            if vram is not None:
                entry['vram'] = max(entry['vram'], vram)
                entry['n'] += 1
                if entry['ticks'] is not None and now > entry['at']:
                    cpu = (ticks - entry['ticks']) / os.sysconf('SC_CLK_TCK') / (now - entry['at']) * 100
                    entry['cpu'] = max(entry['cpu'], cpu)
            entry['ticks'], entry['at'] = ticks, now
        while entry['next'] <= now:
            entry['next'] += SAMPLE_EVERY
        if entry['next'] > entry['end']:
            self._finish_sample(monitor)

    def _finish_sample(self, monitor):
        entry = self.sampling.pop(monitor, None)
        if entry is None or entry['n'] < MIN_SAMPLES:
            return
        try:
            self.sampler.store.record(entry['project'].name, entry['vram'], entry['cpu'], entry['n'])
        except (AtelierError, OSError, ValueError, TypeError):
            pass  # a lost measurement is retried on the next start

    def finish_sampling(self):
        for monitor in list(self.sampling):
            self._finish_sample(monitor)

    # -- Hyprland socket ------------------------------------------------
    def connect_events(self, env):
        self._env = env
        try:
            self.sock = connect(env)
        except (OSError, AtelierError):
            self.sock = None
            self.reconnect_at = self.clock() + self._backoff
            self._backoff = min(self._backoff * 2, RECONNECT_MAX)
            return
        self._sockbuf = b''
        self._backoff = RECONNECT_FIRST
        self.reconnect_at = None
        self._schedule(self.clock())

    def _drop_socket(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None
        self._backoff = RECONNECT_FIRST
        self.reconnect_at = self.clock() + self._backoff

    def _read_socket(self):
        try:
            data = self.sock.recv(65536)
        except BlockingIOError:
            return
        except OSError:
            data = b''
        if not data:
            return self._drop_socket()
        names, rest = split_events(self._sockbuf + data)
        self._sockbuf = rest if len(rest) <= BUFFER_LIMIT else b''
        self.handle_events(names)

    # -- loop -----------------------------------------------------------
    def tick(self):
        now = self.clock()
        for monitor, when in list(self.stop_at.items()):
            if when <= now:
                del self.stop_at[monitor]
                self._finish_sample(monitor)
                self.pool.stop(monitor)
        if self.reconnect_at is not None and self.reconnect_at <= now:
            self.connect_events(self._env)
        if any(t is not None and t <= now for t in (self.eval_at, self.wake_at)):
            self.eval_at = self.wake_at = None
            self._evaluate(now)
        running = self.pool.running()
        for monitor, when in list(self.live_at.items()):
            if when <= now:
                del self.live_at[monitor]
                if monitor in running:
                    self._emit({'monitor': monitor, 'state': 'live'})
        for monitor, entry in list(self.sampling.items()):
            if entry['next'] <= now:
                self._sample(monitor, entry, now)
        pending = [t for t in (self.eval_at, self.wake_at, self.reconnect_at,
                               *self.stop_at.values(), *self.live_at.values(),
                               *(e['next'] for e in self.sampling.values())) if t is not None]
        return max(0.0, min(pending) - self.clock()) if pending else None

    def run(self, stdin_fd, env):
        def stop(*_):
            raise _Stop()
        previous = {sig: signal.signal(sig, stop)
                    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
        try:
            self._reap_orphans()
            self.connect_events(env)
            return self._loop(stdin_fd)
        except _Stop:
            return 0
        finally:
            try:
                self.finish_sampling()
            finally:
                try:
                    self.pool.stop_all()
                finally:
                    if self.sock is not None:
                        self.sock.close()
                    for sig, handler in previous.items():
                        signal.signal(sig, handler)

    def _reap_orphans(self):
        """Stop renderers left by a dead supervisor, on monitors nobody owns."""
        try:
            names = [m['name'] for m in self.query('monitors')]
        except QUERY_ERRORS:
            return
        lockdir = Path(self.pool.lockdir)
        lockdir.mkdir(parents=True, exist_ok=True)
        for name in names:
            if not isinstance(name, str) or not MONITOR.fullmatch(name):
                continue
            with (lockdir / f'{name}.lock').open('a') as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue  # another owner (e.g. the old bridge) holds it
                reap_stale(self.pool.executable, name)

    def _loop(self, stdin_fd):
        pending = b''
        while True:
            timeout = self.tick()
            with selectors.DefaultSelector() as selector:
                selector.register(stdin_fd, selectors.EVENT_READ, 'stdin')
                if self.sock is not None:
                    selector.register(self.sock, selectors.EVENT_READ, 'hypr')
                for fd, monitor in self.pool.fds().items():
                    selector.register(fd, selectors.EVENT_READ, ('exit', monitor))
                ready = [key.data for key, _ in selector.select(timeout)]
            for source in ready:
                if source == 'stdin':
                    data = os.read(stdin_fd, 65536)
                    if not data:
                        return 0
                    *complete, pending = (pending + data).split(b'\n')
                    if len(pending) > BUFFER_LIMIT:
                        pending = b''
                        self._error('Comando grande demais.')
                    for line in complete:
                        if line.strip():
                            self.handle_line(line.decode('utf-8', errors='replace'))
                elif source == 'hypr':
                    if self.sock is not None:
                        self._read_socket()
                else:
                    self.handle_exit(source[1])
