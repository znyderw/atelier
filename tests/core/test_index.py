import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from atelier.core import Paths, Store, Library, atomic_json
from atelier.index import anim_for, build_index, write_index, index_path, order, search_text, weight_for, TAG_NAMES
from atelier.recent import push_recent
from atelier.weight import WeightStore, weights_path

class FakeThumbs:
    def get(self, path): return path

class Index(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name); self.root=root
        self.p=Paths(root/'home',root/'stock',root/'data')
        self.mons=[{'name':'DP-1'}]
        self.n=0

    def local(self,name):
        self.n+=1
        d=self.p.home/'Wallpapers'; d.mkdir(parents=True,exist_ok=True)
        (d/(name+'.png')).write_bytes(b'img%d'%self.n)

    def workshop(self,id,title,kind='scene',tags=None):
        proj=self.p.home/'.local/share/Steam/steamapps/workshop/content/431960'/id; proj.mkdir(parents=True)
        (proj/'preview.jpg').write_bytes(b'x')
        d={'type':kind,'title':title,'preview':'preview.jpg'}
        if tags is not None: d['tags']=tags
        (proj/'project.json').write_text(json.dumps(d)); return proj

    def build(self): return build_index(self.p,monitors=self.mons,thumbs=FakeThumbs())

    def ids(self):
        return {w['name']:w['id'] for w in Library(self.p,Store(self.p)).wallpapers()}

    def test_order_favorites_recent_alpha(self):
        for n in ['Zeta','alfa','Beta','Éden']: self.local(n)
        ids=self.ids()
        Store(self.p).favorite(ids['Zeta'])
        push_recent(self.p,ids['Zeta']); push_recent(self.p,ids['Beta'])
        names=[i['name'] for i in self.build()['items']]
        self.assertEqual(names,['Zeta','Beta','alfa','Éden'])

    def test_recent_rank_and_missing_ids(self):
        for n in ['Zeta','Beta']: self.local(n)
        ids=self.ids()
        push_recent(self.p,ids['Zeta']); push_recent(self.p,ids['Beta']); push_recent(self.p,'image:gone')
        # recent order: gone, Beta, Zeta
        items={i['name']:i for i in self.build()['items']}
        self.assertEqual(items['Beta']['recent'],0); self.assertEqual(items['Zeta']['recent'],1)

    def test_recent_null_when_never_applied(self):
        self.local('Solo')
        self.assertIsNone(self.build()['items'][0]['recent'])

    def test_search_includes_tags_and_translation(self):
        self.workshop('1','Castelo',tags=['Medieval']); self.workshop('2','Carro',tags=['Vehicle']); self.local('Praia')
        items={i['name']:i for i in self.build()['items']}
        self.assertIn('medieval',items['Castelo']['search'])
        self.assertIn('vehicle',items['Carro']['search']); self.assertIn('veículos',items['Carro']['search'])
        self.assertEqual(items['Praia']['search'],'praia')

    def test_weight_only_for_measured_scenes_and_videos(self):
        a=self.workshop('10','Medida'); self.workshop('11','Sem medida'); self.local('Img')
        WeightStore(weights_path(self.p)).record('10',812,9.0,5)
        items={i['name']:i for i in self.build()['items']}
        w=items['Medida']['weight']
        self.assertEqual(w['level'],'pesado'); self.assertEqual(w['vram_mib'],812)
        self.assertEqual(set(w),{'level','vram_mib','cpu_pct','measured'})
        self.assertIsNone(items['Sem medida']['weight']); self.assertIsNone(items['Img']['weight'])

    def test_document_shape_version_2(self):
        self.local('Img')
        doc=self.build()
        self.assertEqual(doc['version'],2); self.assertIsInstance(doc['generated'],int)
        self.assertEqual(set(doc['items'][0]),{'id','name','origin','kind','thumb','favorite','recent','search','weight','anim'})
        self.assertEqual(list(doc['current']),['DP-1'])
        self.assertEqual(doc['current']['DP-1'],'')

    def test_current_maps_monitor_to_id(self):
        self.local('Img'); wid=self.ids()['Img']
        path=next(w['path'] for w in Library(self.p,Store(self.p)).wallpapers())
        base=str((self.p.current/'background').resolve())
        atomic_json(self.p.monitors,{'base':base,'monitors':{'DP-1':path}})
        self.assertEqual(self.build()['current']['DP-1'],wid)

    def test_thumb_failure_falls_back_to_original(self):
        self.local('Img')
        class Bad:
            def get(self,p): raise OSError('x')
        doc=build_index(self.p,monitors=self.mons,thumbs=Bad())
        self.assertTrue(doc['items'][0]['thumb'].endswith('Img.png'))

    def test_write_index_atomic(self):
        self.local('Img')
        import atelier.index as ix
        from unittest import mock
        with mock.patch.object(ix,'Desktop',lambda *a,**k: type('D',(),{'monitors':lambda s:[]})()), \
             mock.patch.object(ix,'ThumbnailCache',lambda d: FakeThumbs()):
            target=write_index(self.p)
        self.assertEqual(target,self.p.cache/'index.json')
        self.assertEqual(json.loads(target.read_text())['version'],2)

    def test_markup_kept_literal(self):
        self.workshop('5','<b>X</b> & Y')
        self.assertEqual(self.build()['items'][0]['name'],'<b>X</b> & Y')

    def test_helpers(self):
        self.assertEqual(index_path(self.p),self.p.cache/'index.json')
        self.assertIsNone(weight_for({'kind':'Estático','project':''},{}))
        self.assertIn('Medieval',TAG_NAMES)
        self.assertEqual([i['id'] for i in order([{'id':'b','name':'b'},{'id':'a','name':'Á'}],{},[])],['a','b'])

class Anim(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.proj=self.root/'proj'; self.proj.mkdir()

    def item(self,kind,data=None,raw=None):
        if raw is not None: (self.proj/'project.json').write_text(raw)
        elif data is not None: (self.proj/'project.json').write_text(json.dumps(data))
        return {'kind':kind,'project':str(self.proj)}

    def test_video_uses_project_file(self):
        (self.proj/'v.mp4').write_bytes(b'v')
        self.assertEqual(anim_for(self.item('Vídeo',{'file':'v.mp4'})),str(self.proj/'v.mp4'))

    def test_video_without_file(self):
        self.assertEqual(anim_for(self.item('Vídeo',{})),'')
        self.assertEqual(anim_for(self.item('Vídeo',{'file':'v.mp4'})),'')

    def test_video_file_outside_project(self):
        out=self.root/'fora.mp4'; out.write_bytes(b'v')
        self.assertEqual(anim_for(self.item('Vídeo',{'file':'../fora.mp4'})),'')
        self.assertEqual(anim_for(self.item('Vídeo',{'file':str(out)})),'')
        (self.proj/'link.mp4').symlink_to(out)
        self.assertEqual(anim_for(self.item('Vídeo',{'file':'link.mp4'})),'')

    def test_scene_with_gif(self):
        it=self.item('Cena',{})
        self.assertEqual(anim_for(it),'')
        (self.proj/'preview.gif').mkdir()
        self.assertEqual(anim_for(it),'')
        (self.proj/'preview.gif').rmdir(); (self.proj/'preview.gif').write_bytes(b'g')
        self.assertEqual(anim_for(it),str(self.proj/'preview.gif'))

    def test_image_and_bad_json(self):
        self.assertEqual(anim_for({'kind':'Estático','project':''}),'')
        self.assertEqual(anim_for(self.item('Vídeo',raw='{bad')),'')

    def test_index_items_have_anim(self):
        t=Index('test_document_shape_version_2'); t.setUp(); self.addCleanup(t.tmp.cleanup)
        t.local('Img'); t.workshop('1','Cena'); 
        for it in t.build()['items']: self.assertIn('anim',it); self.assertIsInstance(it['anim'],str)

if __name__=='__main__': unittest.main()
