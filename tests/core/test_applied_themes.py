import os, tempfile, unittest
from pathlib import Path
from shutil import copytree
from unittest.mock import patch
from types import SimpleNamespace
from atelier.core import gallery_link, prune_applied, Paths, Desktop, Store
from tests.core import test_services


class AppliedThemes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.paths=SimpleNamespace(user=root/'user',current=root/'current',data=root/'data')
        for d in (self.paths.user,self.paths.current,self.paths.data): d.mkdir()

    def make(self,name,mtime,owned=True):
        d=self.paths.user/name; d.mkdir(); (d/'bg.jpg').write_bytes(b'x'+name.encode())
        if owned: (d/'.atelier-owned.json').write_text('{}')
        os.utime(d,(mtime,mtime)); return d

    def scenario(self):
        names=[f'atelier-applied-{i:02d}' for i in range(8)]
        for i,n in enumerate(names): self.make(n,1000+i)
        self.make('atelier-applied-nova',500); self.make('atelier-applied-zzz',100,owned=False); self.make('batroun',100,owned=False)
        (self.paths.current/'theme.name').write_text(names[0]+'\n')
        store=self.paths.data/'gallery'; store.mkdir(); (store/'orphan.jpg').write_bytes(b'o')
        return names

    def test_gallery_shares_inodes(self):
        src=self.paths.data/'src'; src.mkdir(); (src/'x.jpg').write_bytes(b'img')
        store=self.paths.data/'gallery'
        for n in 'ab': copytree(src,self.paths.data/n,copy_function=lambda s,d:gallery_link(Path(s),Path(d),store))
        a,b=self.paths.data/'a/x.jpg',self.paths.data/'b/x.jpg'
        self.assertEqual(os.stat(a).st_ino,os.stat(b).st_ino); self.assertEqual(a.read_bytes(),b'img')

    def test_prune_keeps_active_recent_and_foreign(self):
        names=self.scenario()
        removed=prune_applied(self.paths,{'atelier-applied-nova'})
        left={p.name for p in self.paths.user.iterdir()}
        self.assertEqual(left,{names[0],'atelier-applied-nova',*names[-3:],'atelier-applied-zzz','batroun'})
        self.assertEqual(set(removed),set(names[1:5]))
        self.assertEqual(list((self.paths.data/'gallery').iterdir()),[])

    def test_prune_dry_run_deletes_nothing(self):
        names=self.scenario(); before={p.name for p in self.paths.user.iterdir()}
        self.assertEqual(set(prune_applied(self.paths,{'atelier-applied-nova'},dry_run=True)),set(names[1:5]))
        self.assertEqual({p.name for p in self.paths.user.iterdir()},before)
        self.assertTrue((self.paths.data/'gallery/orphan.jpg').exists())

    def test_prune_never_follows_symlinks(self):
        outside=Path(self.tmp.name)/'outside'; outside.mkdir(); (outside/'.atelier-owned.json').write_text('{}')
        (self.paths.user/'atelier-applied-link').symlink_to(outside)
        prune_applied(self.paths,set(),keep_recent=0)
        self.assertTrue((outside/'.atelier-owned.json').exists()); self.assertTrue((self.paths.user/'atelier-applied-link').is_symlink())


class ApplyPrune(unittest.TestCase):
    setUp=test_services.Services.setUp
    fake_run=test_services.Services.fake_run
    def test_apply_theme_survives_prune_failure(self):
        slug=self.lib.save_theme('Draft',self.lib.theme_palette('default'))
        script=self.p.home/'script'; script.write_text('OMARCHY_THEME_SKIP_BACKGROUND')
        with patch('atelier.core.shutil.which',return_value=str(script)),patch('atelier.core.prune_applied',side_effect=OSError('boom')):
            Desktop(self.p,self.store,lambda argv,**kw:'',True).apply_theme(slug,self.lib)
        self.assertIn('prune_applied',(self.p.data/'atelier.log').read_text())


if __name__=='__main__': unittest.main()
