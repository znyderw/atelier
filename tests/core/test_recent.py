from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from atelier.core import Paths
from atelier.recent import load_recent, push_recent, recent_path

class Recent(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name); self.p=Paths(root/'home',root/'stock',root/'data')

    def test_push_moves_to_front_and_caps(self):
        for i in ['a','b','a']: push_recent(self.p,i)
        self.assertEqual(load_recent(self.p),['a','b'])
        for n in range(60): push_recent(self.p,f'id{n}')
        got=load_recent(self.p); self.assertEqual(len(got),50); self.assertEqual(got[0],'id59')

    def test_load_tolerates_garbage(self):
        self.assertEqual(load_recent(self.p),[])
        recent_path(self.p).parent.mkdir(parents=True,exist_ok=True)
        recent_path(self.p).write_text('{'); self.assertEqual(load_recent(self.p),[])
        recent_path(self.p).write_text('["a", 3, null]'); self.assertEqual(load_recent(self.p),['a'])
