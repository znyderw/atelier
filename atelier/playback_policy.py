"""Pause only our own renderer while its monitor has a visible application."""
import ctypes
import json
import os
import signal
import subprocess
import threading
import time


def occupied(screen, monitors, clients):
    monitor = next((m for m in monitors if m['name'] == screen), None)
    if monitor is None:
        return True
    workspaces = {monitor.get('activeWorkspace', {}).get('id'),
                  monitor.get('specialWorkspace', {}).get('id')}
    workspaces -= {None, 0}
    return any(c.get('mapped', False) and not c.get('hidden', False)
               and c.get('monitor') == monitor['id']
               and (c.get('pinned', False) or c.get('workspace', {}).get('id') in workspaces)
               for c in clients)


def query(kind):
    result = subprocess.run(['hyprctl', '-j', kind], capture_output=True,
                            text=True, check=True, timeout=2)
    return json.loads(result.stdout)


def stale_renderers(executable, screen, proc='/proc'):
    """PIDs of other processes running `executable` with `--screen-root screen`."""
    name = os.path.basename(executable)
    found = []
    for entry in os.listdir(proc):
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        try:
            with open(os.path.join(proc, entry, 'cmdline'), 'rb') as handle:
                argv = handle.read().decode(errors='replace').split('\0')
        except OSError:
            continue
        if not argv or os.path.basename(argv[0]) != name:
            continue
        if any(a == '--screen-root' and b == screen for a, b in zip(argv, argv[1:])):
            found.append(int(entry))
    return found


def reap_stale(executable, screen, timeout=3):
    """Stop renderers orphaned by a previous bridge on this monitor.

    Callers hold the per-monitor lock, so any match is stale. A stopped orphan
    only acts on SIGTERM after SIGCONT; SIGKILL covers those that still hang.
    """
    pids = stale_renderers(executable, screen)
    for pid in pids:
        for sig in (signal.SIGCONT, signal.SIGTERM):
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                break
    deadline = time.monotonic() + timeout
    while pids and time.monotonic() < deadline:
        pids = [pid for pid in pids if os.path.exists(f'/proc/{pid}')
                and not _zombie(pid)]
        time.sleep(.1)
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _zombie(pid):
    try:
        with open(f'/proc/{pid}/stat') as handle:
            return handle.read().rsplit(') ', 1)[1].startswith('Z')
    except (OSError, IndexError):
        return True


def _die_with_parent():
    # PR_SET_PDEATHSIG: if the bridge dies abruptly (even SIGKILL), the kernel
    # kills the renderer too instead of leaving it orphaned on the GPU.
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl(1, signal.SIGKILL, 0, 0, 0)


def run_renderer(command, screen):
    """Keep the last frame visible; always resume the child before shutdown."""
    reap_stale(command[0], screen)
    stopping = threading.Event()
    previous = {}
    parent = os.getppid()
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        previous[sig] = signal.signal(sig, lambda *_: stopping.set())
    child = None
    paused = False
    try:
        child = subprocess.Popen(command, preexec_fn=_die_with_parent)
        # Allow the renderer to publish its initial frame before suspending it.
        stopping.wait(2)
        while not stopping.is_set() and os.getppid() == parent and child.poll() is None:
            try:
                pause = occupied(screen, query('monitors'), query('clients'))
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
                # IPC failure must not leave a wallpaper indefinitely frozen.
                pause = False
            if pause != paused and child.poll() is None:
                child.send_signal(signal.SIGSTOP if pause else signal.SIGCONT)
                paused = pause
            stopping.wait(2)
        return child.poll() or 0
    finally:
        if child is not None and child.poll() is None:
            child.send_signal(signal.SIGCONT)
            child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
