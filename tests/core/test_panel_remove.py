import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT))
import panel_remove as pr
from atelier.core import Paths, AtelierError, atomic_json

ID=pr.PANEL_ID
def layout(): return {'left':[{'id':'a','settings':{'x':1}},{'id':ID,'settings':{}}],'center':['b',{'id':'c'}],'right':[{'id':'d'},{'id':ID}]}
CLEAN={'left':[{'id':'a','settings':{'x':1}}],'center':['b',{'id':'c'}],'right':[{'id':'d'}]}

class Remove(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name);self.p=Paths(base/'home',base/'stock',base/'data')
        self.plugin=self.p.plugins/ID;self.plugin.mkdir(parents=True);(self.plugin/'Panel.qml').write_text('x')
        self.p.cache.mkdir(parents=True);(self.p.cache/'panel-index.json').write_text('[]')
        self.original={'bar':{'layout':layout()},'plugins':[{'id':ID}],'version':1}
        atomic_json(self.p.shell_json,self.original)
        self.calls=[];self.scramble=False
    def runner(self,args,**kw):
        self.calls.append(args)
        if args[:3]==['omarchy','plugin','disable'] and self.scramble:
            d=json.loads(self.p.shell_json.read_text());d['bar']['layout']={'left':['z']};atomic_json(self.p.shell_json,d)
        return ''
    def layout(self): return json.loads(self.p.shell_json.read_text())['bar']['layout']

    def test_removes_only_panel_and_backs_up(self):
        r=pr.remove(self.p,self.runner)
        self.assertEqual(self.calls,[['omarchy','plugin','disable',ID]])
        self.assertEqual(self.layout(),CLEAN)
        b=Path(r['backup']);self.assertTrue(b.name.startswith('panel-remove-'));self.assertEqual(b.parent,self.p.data/'backups')
        self.assertEqual(json.loads((b/'shell.json').read_text()),self.original)
        self.assertFalse((self.p.cache/'panel-index.json').exists())
    def test_scrambled_layout_is_restored_without_panel(self):
        self.scramble=True;pr.remove(self.p,self.runner)
        self.assertEqual(self.layout(),CLEAN)
    def test_plugin_folder_moves_into_backup(self):
        r=pr.remove(self.p,self.runner)
        self.assertFalse(self.plugin.exists())
        self.assertEqual((Path(r['backup'])/ID/'Panel.qml').read_text(),'x')
    def test_symlink_refused_and_nothing_changes(self):
        import shutil;shutil.rmtree(self.plugin);self.plugin.symlink_to(self.p.data)
        with self.assertRaises(AtelierError): pr.remove(self.p,self.runner)
        self.assertEqual(self.calls,[]);self.assertEqual(json.loads(self.p.shell_json.read_text()),self.original)
        self.assertTrue(self.plugin.is_symlink());self.assertFalse((self.p.data/'backups').exists())
    def test_second_call_is_noop(self):
        pr.remove(self.p,self.runner);self.calls.clear()
        self.assertEqual(pr.remove(self.p,self.runner),{'backup':None,'already':True})
        self.assertEqual(self.calls,[])
    def test_restore_returns_everything(self):
        r=pr.remove(self.p,self.runner);self.calls.clear()
        pr.restore(self.p,r['backup'],self.runner)
        self.assertEqual(self.calls,[['omarchy','plugin','enable',ID]])
        self.assertEqual((self.plugin/'Panel.qml').read_text(),'x')
        self.assertEqual(json.loads(self.p.shell_json.read_text()),self.original)

    def test_restore_keeps_later_shell_changes(self):
        r=pr.remove(self.p,self.runner)
        data=json.loads(self.p.shell_json.read_text());data['plugins']=[{'id':'later.plugin'}];atomic_json(self.p.shell_json,data)
        pr.restore(self.p,r['backup'],self.runner)
        after=json.loads(self.p.shell_json.read_text())
        self.assertEqual(after['plugins'],[{'id':'later.plugin'}])
        self.assertEqual(after['bar']['layout'],self.original['bar']['layout'])
        self.assertTrue((Path(r['backup'])/'shell.json.before-restore').is_file())

if __name__=='__main__': unittest.main()
