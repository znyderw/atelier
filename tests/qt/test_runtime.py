"""Must pass with installed PySide6 before enabling the desktop integration."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
os.environ['QT_QPA_PLATFORMTHEME']=''
os.environ['QT_QUICK_BACKEND']='software'
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
try:
    from PySide6.QtCore import QUrl, QSize, QEventLoop, QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from atelier.qt import Backend, Images, Explorer
    AVAILABLE=True
except ImportError:
    AVAILABLE=False

@unittest.skipUnless(AVAILABLE,'PySide6 unavailable: graphical release gate NOT passed')
class Runtime(unittest.TestCase):
    def test_real_python_qml_bridge_and_thumbnail_provider(self):
        from atelier.core import Paths, Store, Desktop
        from atelier.service import Service
        app=QGuiApplication.instance() or QGuiApplication([])
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temp:
            paths=Paths(home=Path(temp)/'home',stock=Path(temp)/'stock',data=Path(temp)/'data')
            wallpaper=paths.home/'Wallpapers/test.jpg'; wallpaper.parent.mkdir(parents=True)
            import shutil
            shutil.copy2(root/'ui/assets/cosmic.jpg',wallpaper)
            theme=paths.user/'default/colors.toml';theme.parent.mkdir(parents=True)
            theme.write_text('background="#161e2a"\nforeground="#EEEFEE"\naccent="#757c96"\ngreen="#a7c4da"\n')
            desktop=Desktop(paths,Store(paths),runner=lambda argv,**kw:'[]' if argv[0]=='hyprctl' else '{}')
            service=Service(paths,desktop)
            images=Images(paths); backend=Backend(service,images)
            engine=QQmlApplicationEngine()
            engine.addImageProvider('atelier',images)
            engine.rootContext().setContextProperty('atelierLive',True)
            engine.rootContext().setContextProperty('atelierBackend',backend)
            try:
                engine.load(QUrl.fromLocalFile(str(root/'ui/Main.qml')))
                self.assertTrue(engine.rootObjects())
                # Run Qt's event loop while the Python executor works. QTest.qWait
                # in a Python polling loop can starve that worker of the GIL.
                loop=QEventLoop()
                deadline=QTimer(); deadline.setSingleShot(True)
                deadline.timeout.connect(loop.quit)
                backend.finished.connect(loop.quit)
                backend.dispatch('refresh','{}')
                deadline.start(20000)
                loop.exec()
                deadline.stop()
                backend.finished.disconnect(loop.quit)
                self.assertFalse(backend.busy,'O backend não concluiu a inicialização em 20 segundos.')
                self.assertEqual(len(backend.snapshot['wallpapers']),1)
                self.assertFalse(backend.snapshot['desktopEnabled'])
                token=backend.snapshot['wallpapers'][0]['image'].split('/')[-1]
                image=images.requestImage(token,QSize(),QSize(640,360))
                self.assertFalse(image.isNull())
                self.assertLessEqual(image.width(),640)
                self.assertTrue(list((paths.cache/'thumbnails').glob('*.png')))
            finally:
                for window in engine.rootObjects(): window.close()
                backend.close()

    def test_quiet_does_not_toast_or_busy(self):
        from atelier.core import Paths
        from atelier.service import Service
        app=QGuiApplication.instance() or QGuiApplication([])
        with tempfile.TemporaryDirectory() as temp:
            paths=Paths(home=Path(temp)/'home',stock=Path(temp)/'stock',data=Path(temp)/'data'); paths.home.mkdir()
            backend=Backend(Service(paths),Images(paths))
            replies=[]; messages=[]; busy=[]
            loop=QEventLoop()
            backend.message.connect(messages.append)
            backend.changed.connect(lambda: busy.append(backend.busy))
            def got(*args):
                replies.append(args)
                if len(replies)==2: loop.quit()
            backend.replied.connect(got)
            try:
                backend.quiet('rescan','{}',7); backend.quiet('workshopRemovable','{"id":"x"}',8)
                deadline=QTimer(); deadline.setSingleShot(True); deadline.timeout.connect(loop.quit); deadline.start(20000)
                loop.exec(); deadline.stop()
                self.assertEqual(len(replies),2)
                self.assertEqual(replies[0][0],7); self.assertIsInstance(replies[0][1],dict); self.assertEqual(replies[0][2],'')
                self.assertEqual(replies[1][0],8); self.assertIsNone(replies[1][1]); self.assertTrue(replies[1][2])
                self.assertEqual(messages,[]); self.assertFalse(any(busy)); self.assertFalse(backend.busy)
            finally: backend.close()

    def test_replied_reaches_qml_as_js_objects(self):
        from atelier.core import Paths
        from atelier.service import Service
        from PySide6.QtQml import QQmlComponent
        QGuiApplication.instance() or QGuiApplication([])
        with tempfile.TemporaryDirectory() as temp:
            paths=Paths(home=Path(temp)/'home',stock=Path(temp)/'stock',data=Path(temp)/'data'); paths.home.mkdir()
            project=paths.home/'.local/share/Steam/steamapps/workshop/content/431960/123'; project.mkdir(parents=True)
            (project/'preview.jpg').write_bytes(b'preview')
            (project/'project.json').write_text('{"type":"scene","title":"A scene","preview":"preview.jpg"}')
            backend=Backend(Service(paths),Images(paths))
            engine=QQmlApplicationEngine()
            engine.rootContext().setContextProperty('atelierBackend',backend)
            qml=b"""import QtQuick
Item {
    property var seen: ({})
    Connections {
        target: atelierBackend
        function onReplied(token, result, error) {
            var s = seen
            s[token] = { ok: result && result.ok === true, n: result && result.wallpapers ? result.wallpapers.length : -1, id: result && result.wallpapers && result.wallpapers.length ? result.wallpapers[0].id : '' }
            seen = s
        }
    }
}
"""
            comp=QQmlComponent(engine); comp.setData(qml,QUrl('inline.qml'))
            obj=comp.create()
            self.assertIsNotNone(obj,comp.errorString())
            try:
                loop=QEventLoop(); got=[]
                def done(*a):
                    got.append(a)
                    if len(got)==2: loop.quit()
                backend.replied.connect(done)
                backend.quiet('workshopRemovable','{"id":"workshop:123"}',1); backend.quiet('rescan','{}',2)
                deadline=QTimer(); deadline.setSingleShot(True); deadline.timeout.connect(loop.quit); deadline.start(20000)
                loop.exec(); deadline.stop()
                self.assertEqual(len(got),2)
                seen=obj.property('seen').toVariant() if hasattr(obj.property('seen'),'toVariant') else obj.property('seen')
                self.assertTrue(seen['1']['ok']); self.assertEqual(seen['2']['n'],1); self.assertEqual(seen['2']['id'],'workshop:123')
            finally: backend.close()

    def _wait(self,signal,count=1):
        app=QGuiApplication.instance() or QGuiApplication([])
        got=[]; loop=QEventLoop()
        def slot(*args):
            got.append(args)
            if len(got)==count: loop.quit()
        signal.connect(slot)
        return got,loop,slot

    def _run(self,signal,call):
        got,loop,_=self._wait(signal)
        call()
        deadline=QTimer(); deadline.setSingleShot(True); deadline.timeout.connect(loop.quit); deadline.start(20000)
        if not got: loop.exec()
        deadline.stop()
        self.assertEqual(len(got),1)
        return got[0]

    def test_explorer_workshop_signal(self):
        from atelier.core import Paths
        from atelier.workshop import WorkshopError
        QGuiApplication.instance() or QGuiApplication([])
        with tempfile.TemporaryDirectory() as temp:
            paths=Paths(home=Path(temp)/'home',stock=Path(temp)/'stock',data=Path(temp)/'data')
            explorer=Explorer(paths)
            try:
                item={'id':'1','title':'a'}
                with patch('atelier.workshop.load_key',return_value='TESTKEY123'),\
                     patch('atelier.workshop.query',return_value={'items':[item],'cursor':None,'total':7}):
                    r=self._run(explorer.workshopResults,lambda:explorer.searchWorkshop(5,'populares','todos','','*'))
                self.assertEqual(r,(5,[item],'',7,'',''))
                with patch('atelier.workshop.load_key',side_effect=WorkshopError('sem chave da steam.',code='nokey')):
                    r=self._run(explorer.workshopResults,lambda:explorer.searchWorkshop(6,'populares','todos','','*'))
                self.assertEqual((r[0],r[1],r[4]),(6,[],'nokey'))
                with patch('atelier.workshop.load_key',return_value='TESTKEY123'),\
                     patch('atelier.workshop.query',side_effect=RuntimeError('https://x/?key=TESTKEY123')):
                    r=self._run(explorer.workshopResults,lambda:explorer.searchWorkshop(7,'populares','todos','','*'))
                self.assertEqual(r[5],'algo deu errado. tente de novo.'); self.assertEqual(r[4],'error')
                log=(paths.data/'atelier.log').read_text()
                self.assertNotIn('TESTKEY123',log); self.assertIn('RuntimeError',log)
            finally: explorer.close()

    def test_explorer_themes_and_install(self):
        from atelier.core import Paths
        QGuiApplication.instance() or QGuiApplication([])
        with tempfile.TemporaryDirectory() as temp:
            paths=Paths(home=Path(temp)/'home',stock=Path(temp)/'stock',data=Path(temp)/'data')
            explorer=Explorer(paths)
            try:
                themes=[{'id':'a','folder':'batroun','name':'Batroun','repo':'https://github.com/x/omarchy-batroun-theme','thumb':''},
                        {'id':'b','folder':'other','name':'Other','repo':'https://github.com/x/omarchy-other-theme','thumb':''}]
                with patch('atelier.omarchy_themes.list_themes',return_value=themes),\
                     patch('atelier.omarchy_themes.installed',side_effect=lambda p,f:f=='batroun'):
                    r=self._run(explorer.themeResults,lambda:explorer.loadThemes(3,False))
                self.assertEqual(r[0],3); self.assertEqual(r[2],'')
                self.assertEqual([t['installed'] for t in r[1]],[True,False])
                repo=themes[0]['repo']
                with patch('atelier.omarchy_themes.install_theme',return_value='batroun'):
                    r=self._run(explorer.themeInstalled,lambda:explorer.installTheme(repo))
                self.assertEqual(r,(repo,'batroun',''))
            finally: explorer.close()
