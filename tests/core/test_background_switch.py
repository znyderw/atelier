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
        self.calls=[];self.engine=None;self.responds=True;self.scramble=False;self.validate_fails=False;self.fail_on=[];self.list_calls=0;self.missing_polls=0;self.never_known=False
    def runner(self,args,**kw):
        self.calls.append(args)
        if args[:3]==['omarchy','plugin','enable']: self.engine='supervisor' if args[3]==NEW else None
        if args[:3]==['omarchy','plugin','disable'] and self.scramble:
            d=json.loads(self.p.shell_json.read_text());d['bar']['layout']={'left':['z']};atomic_json(self.p.shell_json,d)
        if args in self.fail_on: raise AtelierError('boom')
        if args[:3]==['omarchy','plugin','validate'] and self.validate_fails: raise AtelierError('invalid')
        if args[:4]==['omarchy','plugin','list','--json']:
            self.list_calls+=1
            known=not self.never_known and self.list_calls>self.missing_polls
            return json.dumps([{'id':OLD}]+([{'id':NEW}] if known else []))
        if args[-1]=='atelierCapabilities':
            c={'version':1,'apply':True}
            if self.engine and self.responds: c['engine']=self.engine
            return json.dumps(c)
        return ''
    def plugin_calls(self): return [c for c in self.calls if c[:2]==['omarchy','plugin'] and c[2] in('enable','disable')]
    def install(self): return bs.install(self.p,ROOT,self.runner)

    def test_enable_waits_for_registry_to_list_new_plugin(self):
        self.install();self.calls.clear();self.list_calls=0;self.missing_polls=1;sleeps=[]
        bs.enable(self.p,self.runner,sleeps.append)
        self.assertIn(['omarchy','plugin','enable',NEW],self.calls)
        self.assertEqual(sleeps[0],.25)
        self.assertNotIn(['omarchy-shell','shell','rescanPlugins'],self.calls)
    def test_enable_rescans_then_aborts_without_disabling_old(self):
        self.install();self.calls.clear();self.never_known=True
        with self.assertRaisesRegex(AtelierError,'ainda não reconhece'):
            bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.calls.count(['omarchy-shell','shell','rescanPlugins']),1)
        self.assertEqual(self.plugin_calls(),[])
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
        self.assertTrue(any(c[:3]==['omarchy','plugin','validate'] and Path(c[3]).name==NEW for c in self.calls))
        self.install()  # replaces previous copy
    def test_install_fails_when_validation_fails(self):
        self.validate_fails=True
        with self.assertRaises(AtelierError): self.install()
    def test_plugin_path_follows_enabled_plugin(self):
        self.assertEqual(self.p.plugin,self.p.old_plugin_dir/'Background.qml')
        self.install();self.assertEqual(self.p.plugin,self.p.old_plugin_dir/'Background.qml')
        atomic_json(self.p.shell_json,{'plugins':[{'id':NEW}]})
        self.assertEqual(self.p.plugin,self.p.atelier_plugin_dir/'Background.qml')
    def test_activate_keeps_chosen_plugin_when_registry_drifts(self):
        # Login autostart must not fall back to the old plugin when shell.json lost the new one.
        self.install();bs.remember(self.p,NEW);atomic_json(self.p.shell_json,{'plugins':[{'id':OLD}]})
        self.assertEqual(self.p.active_plugin_id,NEW)
        bs.remember(self.p,OLD);self.assertEqual(self.p.active_plugin_id,OLD)
    def test_rollback_without_old_plugin_is_clear_error(self):
        self.install();bs.enable(self.p,self.runner,lambda _:None);self.calls.clear()
        import shutil;shutil.rmtree(self.p.old_plugin_dir)
        with self.assertRaises(AtelierError) as ctx: bs.rollback(self.p,self.runner,lambda _:None)
        self.assertIn('não está instalado',str(ctx.exception))
        self.assertEqual(self.plugin_calls(),[])
    def test_switch_records_choice(self):
        self.install();bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.p.background_choice.read_text().strip(),NEW)
        bs.rollback(self.p,self.runner,lambda _:None)
        self.assertEqual(self.p.background_choice.read_text().strip(),OLD)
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

    def test_enable_rolls_back_when_enable_new_raises(self):
        self.install();self.calls.clear();self.fail_on=[['omarchy','plugin','enable',NEW]];self.scramble=True
        with self.assertRaisesRegex(AtelierError,'o plugin anterior foi restaurado'):
            bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls()[-2:],[['omarchy','plugin','disable',NEW],['omarchy','plugin','enable',OLD]])
        self.assertEqual(json.loads(self.p.shell_json.read_text())['bar']['layout'],LAYOUT)
    def test_rollback_still_enables_old_when_disable_new_raises(self):
        self.install();self.calls.clear();self.responds=False;self.fail_on=[['omarchy','plugin','disable',NEW]]
        with self.assertRaises(AtelierError): bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls()[-1],['omarchy','plugin','enable',OLD])
    def test_layout_restored_after_timeout_rollback(self):
        self.install();self.responds=False;self.scramble=True
        with self.assertRaises(AtelierError): bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(json.loads(self.p.shell_json.read_text())['bar']['layout'],LAYOUT)
    def test_install_keeps_old_copy_when_validation_fails(self):
        self.install();(self.p.atelier_plugin_dir/'marker').write_text('x')
        self.validate_fails=True
        with self.assertRaises(AtelierError): self.install()
        self.assertTrue((self.p.atelier_plugin_dir/'marker').is_file())
        self.assertFalse(any(x.name.startswith('.') for x in self.p.plugins.iterdir()))
    def test_install_symlinked_dest_is_atelier_error(self):
        target=Path(self.temp.name)/'elsewhere';target.mkdir();self.p.atelier_plugin_dir.symlink_to(target)
        with self.assertRaises(AtelierError): self.install()
    def test_enable_idempotent(self):
        self.install();atomic_json(self.p.shell_json,{'plugins':[{'id':NEW}]});self.engine='supervisor';self.calls.clear()
        bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[])
    def test_enable_skips_disable_old_when_not_enabled(self):
        self.install();atomic_json(self.p.shell_json,{'plugins':[]});self.calls.clear()
        bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[['omarchy','plugin','enable',NEW]])
    def test_rollback_idempotent_and_skips_disable_new(self):
        self.install();self.calls.clear()
        bs.rollback(self.p,self.runner,lambda _:None)  # OLD enabled, no engine
        self.assertEqual(self.plugin_calls(),[])
        atomic_json(self.p.shell_json,{'plugins':[]})
        bs.rollback(self.p,self.runner,lambda _:None)
        self.assertEqual(self.plugin_calls(),[['omarchy','plugin','enable',OLD]])
    def test_backup_name_collision_gets_suffix(self):
        from unittest.mock import patch
        self.install()
        with patch.object(bs,'datetime') as dt:
            dt.now.return_value.strftime.return_value='20260101-000000'
            bs.enable(self.p,self.runner,lambda _:None)
            atomic_json(self.p.shell_json,{'plugins':[{'id':OLD}]})
            bs.enable(self.p,self.runner,lambda _:None)
        self.assertEqual(len(list(self.p.shell_json.parent.glob('shell.json.bak-atelier-bg-*'))),2)

if __name__=='__main__': unittest.main()
