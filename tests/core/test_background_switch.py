import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT))
import background_switch as bs
from activate import activate
from atelier.core import Paths, AtelierError, atomic_json

OLD,NEW=bs.OLD_ID,bs.NEW_ID
LAYOUT={'left':['a'],'center':['b'],'right':['c']}

class Switch(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name);self.p=Paths(base/'home',base/'stock',base/'data')
        self.p.old_plugin_dir.mkdir(parents=True);(self.p.old_plugin_dir/'Background.qml').write_text('old')
        atomic_json(self.p.shell_json,{'bar':{'layout':LAYOUT},'plugins':[{'id':OLD}]})
        self.calls=[];self.engine=None;self.responds=True;self.scramble=False;self.validate_fails=False
    def runner(self,args,**kw):
        self.calls.append(args)
        if args[:3]==['omarchy','plugin','enable']: self.engine='supervisor' if args[3]==NEW else None
        if args[:3]==['omarchy','plugin','disable'] and self.scramble:
            d=json.loads(self.p.shell_json.read_text());d['bar']['layout']={'left':['z']};atomic_json(self.p.shell_json,d)
        if args[:3]==['omarchy','plugin','validate'] and self.validate_fails: raise AtelierError('invalid')
        if args[-1]=='atelierCapabilities':
            c={'version':1,'apply':True}
            if self.engine and self.responds: c['engine']=self.engine
            return json.dumps(c)
        return ''
    def plugin_calls(self): return [c for c in self.calls if c[:2]==['omarchy','plugin'] and c[2] in('enable','disable')]
    def install(self): return bs.install(self.p,ROOT,self.runner)

    def test_enable_order_and_backup(self):
        self.install();self.calls.clear()
        bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[['omarchy','plugin','disable',OLD],['omarchy','plugin','enable',NEW]])
        self.assertEqual(len(list(self.p.shell_json.parent.glob('shell.json.bak-atelier-bg-*'))),1)
    def test_enable_rolls_back_on_timeout(self):
        self.install();self.calls.clear();self.responds=False
        with self.assertRaisesRegex(AtelierError,'o plugin anterior foi restaurado'):
            bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[['omarchy','plugin','disable',OLD],['omarchy','plugin','enable',NEW],['omarchy','plugin','disable',NEW],['omarchy','plugin','enable',OLD]])
    def test_enable_restores_bar_layout(self):
        self.install();self.scramble=True
        bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(json.loads(self.p.shell_json.read_text())['bar']['layout'],LAYOUT)
    def test_install_never_touches_old_plugin(self):
        self.install()
        self.assertEqual((self.p.old_plugin_dir/'Background.qml').read_text(),'old')
        self.assertTrue((self.p.atelier_plugin_dir/'manifest.json').is_file())
        self.assertIn(['omarchy','plugin','validate',str(self.p.atelier_plugin_dir)],self.calls)
        self.install()  # replaces previous copy
    def test_install_fails_when_validation_fails(self):
        self.validate_fails=True
        with self.assertRaises(AtelierError): self.install()
    def test_plugin_path_follows_enabled_plugin(self):
        self.assertEqual(self.p.plugin,self.p.old_plugin_dir/'Background.qml')
        self.install();self.assertEqual(self.p.plugin,self.p.old_plugin_dir/'Background.qml')
        atomic_json(self.p.shell_json,{'plugins':[{'id':NEW}]})
        self.assertEqual(self.p.plugin,self.p.atelier_plugin_dir/'Background.qml')
    def test_activate_recovers_active_plugin(self):
        self.install();atomic_json(self.p.shell_json,{'plugins':[{'id':NEW}]})
        (self.p.atelier_plugin_dir/'Background.qml').write_text('    function atelierCapabilities(): string {\n    function atelierApply(screenName: string, payload: string): string {\n')
        self.calls.clear();active=[False]
        def runner(args,**kw):
            if args[0]=='hyprctl': return '[{"name":"DP-1"}]'
            if args[-1]=='atelierCapabilities': return '{"version":1,"apply":true}' if active[0] else '{}'
            self.calls.append(args)
            if args[:3]==['omarchy','plugin','enable']: active[0]=True
            return ''
        activate(ROOT,self.p,runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[['omarchy','plugin','enable',NEW]])

if __name__=='__main__': unittest.main()
