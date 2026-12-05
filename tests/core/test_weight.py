from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from atelier import weight
from atelier.weight import WeightStore, cpu_ticks, level, parse_pids, process_tree, query_vram

SMI='''GPU 00000000:01:00.0
    Processes
        GPU instance ID                   : N/A
        Compute instance ID               : N/A
        Process ID                        : 1001
            Type                          : G
            Name                          : Hyprland
            Used GPU Memory               : 155 MiB
        GPU instance ID                   : N/A
        Compute instance ID               : N/A
        Process ID                        : 9938
            Type                          : C+G
            Name                          : /usr/bin/foo --bar
            Used GPU Memory               : 44 MiB
'''

def put(proc,pid,children=None,stat=None):
    d=Path(proc)/str(pid);(d/'task'/str(pid)).mkdir(parents=True)
    if children is not None:(d/'task'/str(pid)/'children').write_text(children)
    if stat is not None:(d/'stat').write_text(stat)

class Weight(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)

    def test_parse_pids_reads_graphics_processes(self):
        self.assertEqual(parse_pids(SMI),{9938:44,1001:155})

    def test_parse_pids_ignores_garbage(self):
        self.assertEqual(parse_pids(''),{})
        self.assertEqual(parse_pids('nada aqui\nUsed GPU Memory : 5 MiB'),{})
        self.assertEqual(parse_pids('Process ID : 7\n  Used GPU Memory : N/A\n'),{})

    def test_process_tree_follows_children(self):
        put(self.base,10,'11 12');put(self.base,11,'13');put(self.base,12,'');put(self.base,13,'')
        self.assertEqual(process_tree(10,self.base),{10,11,12,13})
        self.assertEqual(process_tree(99,self.base),set())

    def test_cpu_ticks_sums_utime_stime(self):
        put(self.base,10,stat='10 (linux wall) S 1 2 3 4 5 6 7 8 9 9 100 50 0 0 20')
        put(self.base,11,stat='11 (a b) (c)) S 1 2 3 4 5 6 7 8 9 9 7 3 0 0 20')
        self.assertEqual(cpu_ticks({10},self.base),150)
        self.assertEqual(cpu_ticks({10,11},self.base),160)
        self.assertEqual(cpu_ticks({10,404},self.base),150)

    def test_query_vram_handles_failure(self):
        def boom(exc):
            def run(*a,**k):raise exc
            return run
        self.assertEqual(query_vram(boom(FileNotFoundError())),{})
        self.assertEqual(query_vram(boom(subprocess.TimeoutExpired('nvidia-smi',3))),{})
        class Stop(Exception):pass  # like the supervisor's SIGTERM _Stop
        with self.assertRaises(Stop):query_vram(boom(Stop()))
        calls=[]
        class R:stdout=SMI
        def run(*a,**k):calls.append((a,k));return R()
        self.assertEqual(query_vram(run),{9938:44,1001:155})
        self.assertEqual(calls[0][0][0],['nvidia-smi','-q','-d','PIDS'])
        self.assertEqual(calls[0][1]['timeout'],3)

    def test_level_thresholds(self):
        for v,c,r in [(299,4.9,'leve'),(300,1.0,'médio'),(700,1.0,'médio'),(701,1.0,'pesado'),(100,5.0,'médio'),(100,15.1,'pesado')]:
            self.assertEqual(level({'vram_mib':v,'cpu_pct':c}),r,(v,c))
        self.assertIsNone(level(None))

    def test_store_roundtrip_and_corruption(self):
        path=self.base/'sub'/'weights.json';s=WeightStore(path)
        self.assertEqual(s.load(),{})
        s.record('123',812,9.04,6,now=datetime(2026,12,5,12,0,tzinfo=timezone.utc))
        self.assertEqual(s.load()['123'],{'vram_mib':812,'cpu_pct':9.0,'measured':'2026-12-05T12:00:00Z','samples':6})
        s.record('9',1,1.0,3);self.assertEqual(set(s.load()),{'123','9'})
        path.write_text('{');self.assertEqual(s.load(),{})
        s.record('5',10,2.0,4);self.assertEqual(set(s.load()),{'5'})
        path.write_text('{"a":{"vram_mib":"x"},"b":{"vram_mib":1,"cpu_pct":2}}')
        self.assertEqual(set(s.load()),{'b'})

if __name__=='__main__':unittest.main()
