import fcntl
import io
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from atelier.core import AtelierError
from atelier.renderers import RendererBusy
from atelier.supervisor import LIVE_AFTER, STOP_GRACE, Supervisor


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Query:
    def __init__(self):
        self.calls = []
        self.monitors = [{'id': 0, 'name': 'DP-1', 'activeWorkspace': {'id': 1}}]
        self.clients = []
        self.fail = False

    def __call__(self, kind):
        self.calls.append(kind)
        if self.fail:
            raise subprocess.CalledProcessError(1, 'hyprctl')
        return self.monitors if kind == 'monitors' else self.clients


class Pool:
    def __init__(self):
        self.started, self.stopped, self.procs, self.pids = [], [], {}, {}
        self.fail = None
        self.busy = False

    def start(self, monitor, project):
        if self.busy:
            raise RendererBusy('Já existe um renderizador Atelier neste monitor.')
        if self.fail:
            raise AtelierError(self.fail)
        self.started.append((monitor, project))
        self.procs[monitor] = project
        self.pids[monitor] = 1000 + len(self.started)

    def pid(self, monitor):
        return self.pids.get(monitor) if monitor in self.procs else None

    def stop(self, monitor, timeout=3.0):
        self.pids.pop(monitor, None)
        if self.procs.pop(monitor, None) is not None:
            self.stopped.append(monitor)

    def stop_all(self):
        for monitor in list(self.procs):
            self.stop(monitor)

    def running(self):
        return dict(self.procs)

    def fds(self):
        return {}

    def collect(self, monitor):
        self.pids.pop(monitor, None)
        self.procs.pop(monitor, None)
        return 1


class Store:
    def __init__(self):
        self.records = []

    def record(self, project_id, vram_mib, cpu_pct, samples, now=None):
        self.records.append((project_id, vram_mib, cpu_pct, samples))


class FakeSampler:
    """VRAM per pid (`vram_by_pid`, default `vram_mib`); ticks grow `step` per call."""
    def __init__(self, vram_mib=400, step=50):
        self.vram_mib, self.step, self.store = vram_mib, step, Store()
        self.vram_by_pid = {}
        self.error = None
        self.measured = []      # (pids) of every vram call
        self.count = 0

    def tree(self, pid):
        return {pid, pid + 1}

    def vram(self, pids):
        self.measured.append(frozenset(pids))
        if self.error:
            raise self.error
        root = min(pids)
        return self.vram_by_pid.get(root, self.vram_mib)

    def ticks(self, pids):
        self.count += 1
        return self.count * self.step


def lines(out):
    return [json.loads(line) for line in out.getvalue().splitlines()]


WINDOW = {'mapped': True, 'hidden': False, 'monitor': 0, 'workspace': {'id': 1}}


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.query, self.pool, self.out = Clock(), Query(), Pool(), io.StringIO()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s = Supervisor(self.pool, self.query, Path(self.tmp.name), self.out,
                            clock=self.clock, projects=lambda: {'/p/1', '/p/2'})

    def want(self, project='/p/1', monitor='DP-1'):
        self.s.handle_line(json.dumps({'cmd': 'want', 'monitor': monitor, 'project': project}))
        self.s.tick()

    def test_want_on_free_monitor_starts_and_reports_live(self):
        self.want()
        self.assertEqual(self.pool.started, [('DP-1', Path('/p/1'))])
        self.assertNotIn({'monitor': 'DP-1', 'state': 'live'}, lines(self.out))
        self.assertAlmostEqual(self.s.tick(), LIVE_AFTER)
        self.clock.t = 1.0
        self.s.tick()
        self.assertIn({'monitor': 'DP-1', 'state': 'live'}, lines(self.out))

    def test_covered_for_hold_reports_still_then_stops(self):
        self.want()
        self.clock.t = 2.0
        self.query.clients = [WINDOW]
        self.s.handle_events(['openwindow'])
        self.clock.t = 2.3
        self.s.tick()
        self.assertEqual(self.pool.stopped, [])
        self.clock.t = 7.29
        self.s.tick()
        self.assertEqual(self.pool.stopped, [])
        self.clock.t = 7.3
        self.s.tick()
        self.assertEqual(lines(self.out)[-1], {'monitor': 'DP-1', 'state': 'still', 'still': ''})
        self.assertEqual(self.pool.stopped, [])
        self.assertAlmostEqual(self.s.tick(), STOP_GRACE)
        self.clock.t = 7.3 + STOP_GRACE
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1'])
        self.assertIsNone(self.s.tick())

    def test_still_uses_cached_capture(self):
        capture = Path(self.tmp.name) / 'scene-stills' / '1.png'
        capture.parent.mkdir()
        capture.write_bytes(b'png')
        self.want()
        self.s.handle_line('{"cmd":"suspend"}')
        self.s.tick()
        self.assertIn({'monitor': 'DP-1', 'state': 'still', 'still': str(capture)}, lines(self.out))

    def test_burst_of_events_queries_once(self):
        self.s.handle_events(['openwindow'] * 20)
        self.clock.t += .3
        self.s.tick()
        self.assertEqual(self.query.calls, ['monitors', 'clients'])

    def test_events_are_debounced(self):
        self.s.handle_events(['openwindow'])
        self.assertAlmostEqual(self.s.tick(), .3)
        self.assertEqual(self.query.calls, [])

    def test_idle_has_no_deadline(self):
        self.assertIsNone(self.s.tick())
        self.want()
        self.clock.t = 1.0
        self.s.tick()
        self.assertIsNone(self.s.tick())

    def test_query_failure_keeps_state(self):
        self.want()
        self.query.fail = True
        self.s.handle_events(['monitorremoved'])
        self.clock.t = 1.0
        self.s.tick()
        self.assertEqual(self.pool.running(), {'DP-1': Path('/p/1')})
        self.assertAlmostEqual(self.s.tick(), 1.0)

    def test_suspend_stops_everything_resume_restarts(self):
        self.query.monitors.append({'id': 1, 'name': 'HDMI-A-1', 'activeWorkspace': {'id': 6}})
        self.want('/p/1', 'DP-1')
        self.want('/p/2', 'HDMI-A-1')
        self.s.handle_line('{"cmd":"suspend"}')
        self.s.tick()
        states = [l for l in lines(self.out) if l.get('state') == 'still']
        self.assertEqual({l['monitor'] for l in states}, {'DP-1', 'HDMI-A-1'})
        self.clock.t = STOP_GRACE
        self.s.tick()
        self.assertEqual(sorted(self.pool.stopped), ['DP-1', 'HDMI-A-1'])
        self.s.handle_line('{"cmd":"status"}')
        self.assertTrue(lines(self.out)[-1]['status']['suspended'])
        self.s.handle_line('{"cmd":"resume"}')
        self.s.tick()
        self.assertEqual(len(self.pool.started), 4)
        self.s.handle_line('{"cmd":"status"}')
        self.assertEqual(lines(self.out)[-1], {'status': {
            'suspended': False, 'wants': {'DP-1': '/p/1', 'HDMI-A-1': '/p/2'},
            'live': ['DP-1', 'HDMI-A-1']}})

    def test_monitor_removed_stops_without_waiting(self):
        self.want()
        self.query.monitors = []
        self.s.handle_events(['monitorremoved'])
        self.clock.t = .3
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1'])
        self.query.monitors = [{'id': 0, 'name': 'DP-1', 'activeWorkspace': {'id': 1}}]
        self.s.handle_events(['monitoradded'])
        self.clock.t = .6
        self.s.tick()
        self.assertEqual(len(self.pool.started), 2)

    def test_clearing_want_stops_and_new_project_switches(self):
        self.want('/p/1')
        self.want('/p/2')
        self.assertEqual(self.pool.started, [('DP-1', Path('/p/1')), ('DP-1', Path('/p/2'))])
        self.assertEqual(self.pool.stopped, ['DP-1'])
        self.want('')
        self.clock.t = STOP_GRACE
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1', 'DP-1'])
        self.assertEqual(self.pool.running(), {})

    def test_rejects_bad_input_and_keeps_running(self):
        for bad in ['{', '{"cmd":"want","monitor":"DP 1","project":"/p/1"}',
                    '{"cmd":"want","monitor":"DP-1","project":"/etc"}', '{"cmd":"rm"}']:
            self.s.handle_line(bad)
        self.s.tick()
        self.assertEqual(len([l for l in lines(self.out) if 'error' in l]), 4)
        self.assertEqual(self.pool.started, [])
        self.want()
        self.assertEqual(self.pool.started, [('DP-1', Path('/p/1'))])

    def test_unknown_project_refreshes_once(self):
        known = [{'/p/1'}, {'/p/1', '/p/new'}]
        calls = []

        def projects():
            calls.append(1)
            return known[min(len(calls), 2) - 1]

        s = Supervisor(self.pool, self.query, Path(self.tmp.name), self.out,
                       clock=self.clock, projects=projects)
        s.handle_line('{"cmd":"want","monitor":"DP-1","project":"/p/1"}')
        s.handle_line('{"cmd":"want","monitor":"DP-1","project":"/p/new"}')
        self.assertEqual(len(calls), 2)
        s.handle_line('{"cmd":"want","monitor":"DP-1","project":"/p/x"}')
        self.assertEqual(len(calls), 3)
        self.assertEqual(len([l for l in lines(self.out) if 'error' in l]), 1)

    def test_crash_loop_gives_up_after_three(self):
        self.want()
        for i in range(4):
            self.clock.t = 1.0 + i
            self.s.handle_exit('DP-1')
        self.assertEqual(len(self.pool.started), 4)
        errors = [l for l in lines(self.out) if 'error' in l]
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]['monitor'], 'DP-1')
        self.assertEqual(lines(self.out)[-1]['state'], 'still')
        self.s.handle_events(['openwindow'])
        self.clock.t = 10
        self.s.tick()
        self.assertEqual(len(self.pool.started), 4)
        self.want()
        self.assertEqual(len(self.pool.started), 5)

    def test_exit_on_unplug_is_not_a_failure(self):
        self.want()
        self.query.monitors = []
        for i in range(5):
            self.clock.t = .1 + i * .01
            self.s.handle_exit('DP-1')
        self.assertEqual(len(self.pool.started), 1)
        self.assertFalse([l for l in lines(self.out) if 'error' in l])
        self.s.handle_events(['monitorremoved'])
        self.clock.t = 1
        self.s.tick()
        self.query.monitors = [{'id': 0, 'name': 'DP-1', 'activeWorkspace': {'id': 1}}]
        self.s.handle_events(['monitoradded'])
        self.clock.t = 2
        self.s.tick()
        self.assertEqual(len(self.pool.started), 2)
        self.assertNotIn('DP-1', self.s.given_up)

    def test_crashes_spread_over_time_keep_restarting(self):
        self.want()
        for i in range(6):
            self.clock.t = 1.0 + 25 * i
            self.s.handle_exit('DP-1')
        self.assertEqual(len(self.pool.started), 7)
        self.assertFalse([l for l in lines(self.out) if 'error' in l])

    def test_start_failure_reports_error_and_still(self):
        self.pool.fail = 'Renderizador quebrado.'
        self.want()
        out = lines(self.out)
        self.assertEqual(out[0], {'error': self.pool.fail, 'monitor': 'DP-1'})
        self.assertEqual(out[1], {'monitor': 'DP-1', 'state': 'still', 'still': ''})

    def test_start_failure_retries_with_backoff_then_gives_up(self):
        self.pool.fail = 'Renderizador quebrado.'
        self.want()
        delays = []
        while (delay := self.s.tick()) is not None:
            delays.append(round(delay, 3))
            self.clock.t += delay
        self.assertEqual(delays, [.5, 1.0, 2.0])
        self.assertIn('DP-1', self.s.given_up)
        self.assertEqual(len([l for l in lines(self.out) if 'error' in l]), 1)
        self.pool.fail = None
        self.want()
        self.assertEqual(len(self.pool.started), 1)

    def test_busy_lock_retries_until_free_without_events(self):
        self.pool.busy = True
        self.want()
        self.assertEqual(self.pool.started, [])
        self.assertAlmostEqual(self.s.tick(), .5)
        self.clock.t = .5
        self.s.tick()
        self.assertAlmostEqual(self.s.tick(), 1.0)
        self.pool.busy = False
        self.clock.t = 1.5
        self.s.tick()
        self.assertEqual(self.pool.started, [('DP-1', Path('/p/1'))])
        self.clock.t = 2.5
        self.s.tick()
        self.assertEqual(lines(self.out)[-1], {'monitor': 'DP-1', 'state': 'live'})
        self.assertFalse([l for l in lines(self.out) if 'error' in l])
        self.assertEqual(self.s.failures.get('DP-1', []), [])
        self.assertIsNone(self.s.tick())

    def test_busy_lock_reports_once_after_ten_seconds(self):
        self.pool.busy = True
        self.want()
        errors_at = []
        while (delay := self.s.tick()) is not None:
            self.assertLessEqual(delay, 5.0)
            self.clock.t += delay
            before = len([l for l in lines(self.out) if 'error' in l])
            self.s.tick()
            if len([l for l in lines(self.out) if 'error' in l]) > before:
                errors_at.append(self.clock.t)
        self.assertEqual(len(errors_at), 1)
        self.assertGreaterEqual(errors_at[0], 10.0)
        self.assertNotIn('DP-1', self.s.given_up)
        self.pool.busy = False
        self.s.handle_events(['openwindow'])
        self.clock.t += .3
        self.s.tick()
        self.assertEqual(len(self.pool.started), 1)

    def test_crash_then_failed_restart_counts_once(self):
        self.want()
        self.pool.fail = 'Renderizador quebrado.'
        self.clock.t = 1.0
        self.s.handle_exit('DP-1')
        self.assertEqual(self.s.failures['DP-1'], [1.0])

    def test_crash_reports_still_before_restart(self):
        self.want()
        self.clock.t = 1.0
        self.s.tick()
        self.s.handle_exit('DP-1')
        self.assertEqual(lines(self.out)[-1], {'monitor': 'DP-1', 'state': 'still', 'still': ''})
        self.assertEqual(len(self.pool.started), 2)

    def test_query_failure_while_suspended_stops_everything(self):
        self.want()
        self.query.fail = True
        self.s.handle_line('{"cmd":"suspend"}')
        self.s.tick()
        self.assertEqual(lines(self.out)[-1], {'monitor': 'DP-1', 'state': 'still', 'still': ''})
        self.clock.t = STOP_GRACE
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1'])

    def test_query_failure_at_hold_deadline_retries(self):
        self.want()
        self.clock.t = 2.0
        self.query.clients = [WINDOW]
        self.s.handle_events(['openwindow'])
        self.clock.t = 2.3
        self.s.tick()
        self.query.fail = True
        self.clock.t = 7.3
        self.assertAlmostEqual(self.s.tick(), 1.0)
        self.assertEqual(self.pool.stopped, [])
        self.query.fail = False
        self.clock.t = 8.3
        self.s.tick()
        self.assertEqual(lines(self.out)[-1], {'monitor': 'DP-1', 'state': 'still', 'still': ''})

    def test_unchanged_want_resends_live(self):
        self.want()
        self.clock.t = 1.0
        self.s.tick()
        count = len(lines(self.out))
        self.want()
        self.assertEqual(lines(self.out)[count:], [{'monitor': 'DP-1', 'state': 'live'}])
        self.assertEqual(len(self.pool.started), 1)

    def test_no_sampler_no_sampling(self):
        self.assertIsNone(self.s.tick())
        self.want()
        self.clock.t = 1.0
        self.s.tick()
        self.assertEqual(self.s.sampling, {})
        self.assertIsNone(self.s.tick())

    def test_hyprland_reconnect_backs_off(self):
        runtime = Path(self.tmp.name) / 'run'
        sock_dir = runtime / 'hypr' / 'sig'
        sock_dir.mkdir(parents=True)
        env = {'XDG_RUNTIME_DIR': str(runtime), 'HYPRLAND_INSTANCE_SIGNATURE': 'sig'}
        self.s.connect_events(env)
        self.assertIsNone(self.s.sock)
        self.assertAlmostEqual(self.s.tick(), 1.0)
        self.clock.t = 1.0
        self.assertAlmostEqual(self.s.tick(), 2.0)
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(server.close)
        server.bind(str(sock_dir / '.socket2.sock'))
        server.listen(1)
        self.clock.t = 3.0
        self.s.tick()
        self.assertIsNotNone(self.s.sock)
        self.addCleanup(self.s.sock.close)
        self.assertEqual(self.query.calls, ['monitors', 'clients'])
        self.assertIsNone(self.s.tick())


CPU = 50 / os.sysconf('SC_CLK_TCK') / 5.0 * 100


class SamplingTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.query, self.pool, self.out = Clock(), Query(), Pool(), io.StringIO()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sampler = FakeSampler()
        self.s = Supervisor(self.pool, self.query, Path(self.tmp.name), self.out,
                            clock=self.clock, projects=lambda: {'/p/1', '/p/2'},
                            sampler=self.sampler)

    def want(self, project='/p/1', monitor='DP-1'):
        self.s.handle_line(json.dumps({'cmd': 'want', 'monitor': monitor, 'project': project}))
        return self.s.tick()

    def run_to(self, end, step=5.0):
        while self.clock.t + step <= end:
            self.clock.t += step
            self.s.tick()

    def test_samples_every_five_seconds_for_thirty(self):
        self.want()
        self.run_to(35)
        self.assertEqual(len(self.sampler.measured), 6)
        self.assertEqual(self.sampler.store.records, [('1', 400, CPU, 6)])
        self.assertEqual(self.s.sampling, {})
        self.run_to(60)
        self.assertEqual(len(self.sampler.measured), 6)
        self.assertIsNone(self.s.tick())

    def test_first_interval_cpu_ignored(self):
        # ticks: +5 s is the baseline; the startup interval (huge) must not count
        self.sampler.ticks=lambda pids:{5:10_000,10:10_050}.get(int(self.clock.t),10_050+int(self.clock.t))
        self.want()
        self.run_to(35)
        rec=self.sampler.store.records
        self.assertEqual(len(rec),1); self.assertEqual(rec[0][3],6)
        self.assertLess(rec[0][2],200)  # not the 10_000-tick startup spike

    def test_baseline_failure_at_first_sample_retaken_next(self):
        calls=[]
        orig=self.sampler.ticks
        def ticks(pids):
            calls.append(self.clock.t)
            if self.clock.t==5: raise OSError('stat')
            return orig(pids)
        self.sampler.ticks=ticks
        self.want(); self.run_to(35)
        self.assertEqual(self.sampler.store.records,[('1',400,CPU,5)])

    def test_stop_propagates_from_sampler(self):
        from atelier.supervisor import _Stop
        self.sampler.error=_Stop()
        self.want()
        self.clock.t=5
        with self.assertRaises(_Stop): self.s.tick()

    def test_empty_tree_skips_nvidia_smi(self):
        from atelier.supervisor import Sampler
        def query(): raise AssertionError('nvidia-smi')
        self.assertIsNone(Sampler(self.sampler.store,query=query).vram(set()))

    def test_samples_whole_process_tree(self):
        self.want()
        self.run_to(5)
        self.assertEqual(self.sampler.measured, [frozenset({1001, 1002})])

    def test_tick_deadline_includes_next_sample(self):
        self.want()
        self.clock.t = 1.0
        self.s.tick()
        self.assertLessEqual(self.s.tick(), 4.0)
        self.assertGreater(self.s.tick(), 0.0)

    def test_stop_before_min_samples_records_nothing(self):
        self.want()
        self.run_to(10)
        self.clock.t = 12
        self.want('')
        self.clock.t = 12 + STOP_GRACE
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1'])
        self.run_to(40)
        self.assertEqual(len(self.sampler.measured), 2)
        self.assertEqual(self.sampler.store.records, [])
        self.assertEqual(self.s.sampling, {})

    def test_stop_after_three_samples_records_partial(self):
        self.want()
        self.run_to(15)
        self.clock.t = 16
        self.want('/p/2')  # switching project stops at once
        self.assertEqual(self.sampler.store.records, [('1', 400, CPU, 3)])
        self.assertEqual(self.s.sampling['DP-1']['project'], Path('/p/2'))

    def test_monitor_removed_finalizes_before_stop(self):
        self.want()
        self.run_to(15)
        self.query.monitors = []
        self.s.handle_events(['monitorremoved'])
        self.clock.t = 15.3
        self.s.tick()
        self.assertEqual(self.pool.stopped, ['DP-1'])
        self.assertEqual(self.sampler.store.records, [('1', 400, CPU, 3)])
        self.assertEqual(self.s.sampling, {})

    def test_invalid_vram_not_counted(self):
        self.sampler.vram_mib = None
        self.want()
        self.run_to(35)
        self.assertEqual(self.sampler.store.records, [])
        self.assertEqual(self.s.sampling, {})

    def test_sampler_errors_do_not_escape(self):
        self.sampler.error = OSError('nvidia-smi')
        self.want()
        self.run_to(35)
        self.assertEqual(len(self.sampler.measured), 6)
        self.assertEqual(self.sampler.store.records, [])
        self.sampler.error = ValueError('lixo')
        self.want('/p/2')
        self.run_to(70)
        self.assertEqual(self.sampler.store.records, [])

    def test_store_error_does_not_escape(self):
        def broken(*args, **kwargs):
            raise OSError('disco cheio')
        self.sampler.store.record = broken
        self.want()
        self.run_to(35)
        self.assertEqual(self.s.sampling, {})

    def test_restart_resets_window(self):
        self.sampler.vram_by_pid = {1001: 900, 1002: 300}
        self.want()
        self.run_to(10)
        self.s.handle_exit('DP-1')  # crash at t=10, restarted at once
        self.assertEqual(len(self.pool.started), 2)
        self.assertEqual(self.sampler.store.records, [])
        self.run_to(45)
        self.assertEqual(self.sampler.store.records, [('1', 300, CPU, 6)])

    def test_pid_change_discards_sample(self):
        self.want()
        self.run_to(10)
        self.pool.pids['DP-1'] = 4242  # same monitor, other process
        self.run_to(15)
        self.assertEqual(len(self.sampler.measured), 2)
        self.assertEqual(self.s.sampling, {})
        self.assertEqual(self.sampler.store.records, [])

    def test_shutdown_finalizes(self):
        self.want()
        self.run_to(20)
        self.s.finish_sampling()
        self.assertEqual(self.sampler.store.records, [('1', 400, CPU, 4)])
        self.assertEqual(self.s.sampling, {})


def write_exec(path, body):
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class SupervisorProcessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        home, bin_dir, runtime = root / 'home', root / 'bin', root / 'run'
        steam = home / '.local/share/Steam/steamapps'
        self.project = steam / 'workshop/content/431960/123'
        self.project.mkdir(parents=True)
        (self.project / 'project.json').write_text('{"type":"scene","preview":"preview.jpg"}')
        (self.project / 'preview.jpg').write_bytes(b'jpg')
        (steam / 'common/wallpaper_engine/assets').mkdir(parents=True)
        bin_dir.mkdir()
        write_exec(bin_dir / 'hyprctl', '#!/bin/sh\nif [ "$2" = monitors ]; then\n'
                   'echo \'[{"id":0,"name":"DP-1","activeWorkspace":{"id":1}},'
                   '{"id":1,"name":"HDMI-A-1","activeWorkspace":{"id":6}}]\'\n'
                   'else echo "[]"; fi\n')
        self.lockdir = home / '.local/state/atelier/renderers'
        self.renderer = None
        self.orphans = []
        self.pidfile = root / 'renderer.pid'
        write_exec(bin_dir / 'fake-wpe', f'#!{sys.executable}\nimport os, time\n'
                   f'open({str(self.pidfile)!r}, "w").write(str(os.getpid()))\ntime.sleep(60)\n')
        (runtime / 'hypr/sig').mkdir(parents=True)
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(self.server.close)
        self.server.bind(str(runtime / 'hypr/sig/.socket2.sock'))
        self.server.listen(4)
        self.env = dict(os.environ, HOME=str(home), PATH=f'{bin_dir}:{os.environ["PATH"]}',
                        XDG_RUNTIME_DIR=str(runtime), HYPRLAND_INSTANCE_SIGNATURE='sig',
                        ATELIER_RENDERER=str(bin_dir / 'fake-wpe'))
        self.addCleanup(self.cleanup)

    def launch(self):
        self.proc = subprocess.Popen([sys.executable, str(ROOT / 'packaging/scene_supervisor.py')],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     env=self.env, text=True)

    def launch_with_want(self):
        self.launch()
        self.proc.stdin.write(json.dumps({'cmd': 'want', 'monitor': 'DP-1',
                                          'project': str(self.project)}) + '\n')
        self.proc.stdin.flush()
        self.renderer = self.wait_renderer()

    def cleanup(self):
        proc = getattr(self, 'proc', None)
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            for stream in (proc.stdin, proc.stdout):
                try:
                    stream.close()
                except OSError:
                    pass
        if self.renderer and self.alive(self.renderer):
            os.kill(self.renderer, 9)
        for orphan in self.orphans:
            if orphan.poll() is None:
                orphan.kill()
                orphan.wait()

    def orphan(self, screen):
        # argv[0] has the renderer's basename, as a renderer left by a dead supervisor.
        proc = subprocess.Popen(['bash', '-c', 'exec -a fake-wpe "$0" -c "$1" --screen-root "$2"',
                                 sys.executable, 'import time; time.sleep(60)', screen])
        self.orphans.append(proc)
        return proc

    def wait_renderer(self):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if self.pidfile.exists() and self.pidfile.read_text():
                return int(self.pidfile.read_text())
            if self.proc.poll() is not None:
                break
            time.sleep(.05)
        self.fail('renderer falso não iniciou')

    @staticmethod
    def alive(pid):
        try:
            with open(f'/proc/{pid}/stat') as handle:
                return not handle.read().rsplit(') ', 1)[1].startswith('Z')
        except (OSError, IndexError):
            return False

    def wait_gone(self, pid, timeout=3):
        deadline = time.monotonic() + timeout
        while self.alive(pid) and time.monotonic() < deadline:
            time.sleep(.05)
        return not self.alive(pid)

    def test_configuration_error_is_a_json_line(self):
        assets = self.project.parents[3] / 'common/wallpaper_engine/assets'
        assets.rmdir()
        self.proc = subprocess.Popen([sys.executable, str(ROOT / 'packaging/scene_supervisor.py')],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, env=self.env, text=True)
        out, err = self.proc.communicate(timeout=8)
        self.assertEqual(self.proc.returncode, 1)
        self.assertEqual([json.loads(l) for l in out.splitlines()],
                         [{'error': 'Assets do Wallpaper Engine não encontrados.'}])
        self.assertIn('Assets do Wallpaper Engine não encontrados.', err)

    def test_renderer_dies_when_supervisor_is_killed(self):
        self.launch_with_want()
        self.proc.kill()
        self.proc.wait()
        self.assertTrue(self.wait_gone(self.renderer))

    def test_closing_stdin_exits_cleanly(self):
        self.launch_with_want()
        self.assertEqual(json.loads(self.proc.stdout.readline()), {'monitor': 'DP-1', 'state': 'live'})
        self.proc.stdin.close()
        self.assertEqual(self.proc.wait(timeout=8), 0)
        self.assertTrue(self.wait_gone(self.renderer, timeout=1))

    def test_sigterm_exits_cleanly(self):
        self.launch_with_want()
        self.proc.terminate()
        self.assertEqual(self.proc.wait(timeout=8), 0)
        self.assertTrue(self.wait_gone(self.renderer, timeout=1))

    def test_startup_reaps_orphans_on_free_monitors_only(self):
        free, owned = self.orphan('DP-1'), self.orphan('HDMI-A-1')
        self.lockdir.mkdir(parents=True)
        with (self.lockdir / 'HDMI-A-1.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # another owner (old bridge)
            deadline = time.monotonic() + 5
            while not all(Path(f'/proc/{p.pid}/cmdline').read_bytes().startswith(b'fake-wpe')
                          for p in (free, owned)):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.05)
            self.launch()
            self.proc.stdin.write('{"cmd":"status"}\n')
            self.proc.stdin.flush()
            self.assertIn('status', json.loads(self.proc.stdout.readline()))  # reaping is done
            self.assertEqual(free.wait(timeout=3), -15)
            self.assertIsNone(owned.poll())


if __name__ == '__main__':
    unittest.main()
