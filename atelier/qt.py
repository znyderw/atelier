"""Async Qt bridge. A single worker serializes state changes and desktop requests."""
from concurrent.futures import ThreadPoolExecutor
import json
import traceback
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot
from . import omarchy_themes, workshop
from .core import AtelierError
from .service import Service

class Backend(QObject):
    changed=Signal()
    finished=Signal(object, str)
    message=Signal(str)
    replied=Signal(int, 'QVariant', str)
    _quiet_done=Signal(int, object, str)
    def __init__(self,service=None,images=None):
        super().__init__()
        self.images=images
        self.service=service or Service(); self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='atelier')
        self._busy=False; self._pending=0; self._snapshot={'wallpapers':[],'themes':[],'monitors':[],'monitorIndex':-1,
            'applied':{},'favorites':{},'exceptions':{},'activeTheme':'','globalPolicy':'',
            'palette':{},'original':{},'dirty':False,'diagnostics':'Carregando…','desktopEnabled':self.service.desktop.enabled}
        self.finished.connect(self._finish); self._quiet_done.connect(self._quiet_finish)

    @Property('QVariantMap',notify=changed)
    def snapshot(self): return self._snapshot
    @Property(bool,notify=changed)
    def busy(self): return self._busy

    @Slot(str,str)
    def dispatch(self,action,payload='{}'):
        if self._pending>=16:
            self.message.emit('Aguarde as operações pendentes terminarem.'); return
        self._pending+=1; self._busy=True; self.changed.emit()
        def work():
            try:
                result=self.service.dispatch(action,json.loads(payload)); self.finished.emit(result,'')
            except Exception as exc:
                # Preserve UI state on failure; log only to Atelier's own data directory.
                try:
                    log=self.service.p.data/'atelier.log'; log.parent.mkdir(parents=True,exist_ok=True)
                    with log.open('a') as stream: traceback.print_exc(file=stream)
                except OSError: pass
                self.finished.emit(None,str(exc))
        self.pool.submit(work)

    def _adopt(self,result):
        if self.images:
            for item in result['wallpapers']+result['themes']:
                image=item.get('image','')
                if image.startswith('file:'):
                    try: item['image']=self.images.register(unquote(urlparse(image).path))
                    except OSError: item['image']=''
        self._snapshot=result

    @Slot(str,str,int)
    def quiet(self,action,payload,token):
        def work():
            try: result=self.service.dispatch(action,json.loads(payload)); error=''
            except Exception as exc: result=None; error=str(exc)
            self._quiet_done.emit(token,result,error)
        self.pool.submit(work)

    @Slot(int,object,str)
    def _quiet_finish(self,token,result,error):
        if isinstance(result,dict) and 'wallpapers' in result: self._adopt(result); self.changed.emit()
        self.replied.emit(token,result,error)

    @Slot(object,str)
    def _finish(self,result,error):
        if result is not None: self._adopt(result)
        self._pending-=1; self._busy=self._pending>0; self.changed.emit()
        self.message.emit(error or 'Operação concluída.')

    def close(self): self.pool.shutdown(wait=True,cancel_futures=True)

GENERIC_ERROR='algo deu errado. tente de novo.'

class Explorer(QObject):
    """Workshop search and Omarchy themes for the Explorar page, on its own single-thread queue."""
    workshopResults=Signal(int,list,str,int,str,str)
    themeResults=Signal(int,list,str)
    themeInstalled=Signal(str,str,str)
    def __init__(self,paths):
        super().__init__()
        self.paths=paths; self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='atelier-explorar')

    def _unexpected(self,exc):
        try:
            log=self.paths.data/'atelier.log'; log.parent.mkdir(parents=True,exist_ok=True)
            with log.open('a') as stream: stream.write(f'explorar: {type(exc).__name__}\n')
        except OSError: pass
        return GENERIC_ERROR

    @Slot(int,str,str,str,str)
    @Slot(int,str,str,str,str,bool)
    def searchWorkshop(self,requestId,sort,kind,text,cursor,anime=False):
        def work():
            try:
                key=workshop.load_key(self.paths)
                page=workshop.query(key,sort=sort,kind=kind,text=text,cursor=cursor or '*',anime=bool(anime))
                self.workshopResults.emit(requestId,page['items'],page['cursor'] or '',page['total'],'','')
            except workshop.WorkshopError as exc: self.workshopResults.emit(requestId,[],'',0,exc.code,str(exc))
            except AtelierError as exc: self.workshopResults.emit(requestId,[],'',0,'error',str(exc))
            except Exception as exc: self.workshopResults.emit(requestId,[],'',0,'error',self._unexpected(exc))
        self.pool.submit(work)

    @Slot(int,bool)
    def loadThemes(self,requestId,refresh):
        def work():
            try:
                items=[dict(t,installed=omarchy_themes.installed(self.paths,t['folder']))
                       for t in omarchy_themes.list_themes(self.paths,refresh=refresh)]
                self.themeResults.emit(requestId,items,'')
            except AtelierError as exc: self.themeResults.emit(requestId,[],str(exc))
            except Exception as exc: self.themeResults.emit(requestId,[],self._unexpected(exc))
        self.pool.submit(work)

    @Slot(str)
    def installTheme(self,repo):
        def work():
            try: self.themeInstalled.emit(repo,omarchy_themes.install_theme(self.paths,repo),'')
            except AtelierError as exc: self.themeInstalled.emit(repo,'',str(exc))
            except Exception as exc: self.themeInstalled.emit(repo,'',self._unexpected(exc))
        self.pool.submit(work)

    def close(self): self.pool.shutdown(wait=False,cancel_futures=True)

# The QML images request thumbnails lazily on Qt's image loading thread.
# Sources are registered by the backend, never interpreted as arbitrary paths.
import hashlib
import threading
from urllib.parse import urlparse, unquote
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider
from .thumbnails import ThumbnailCache

class Images(QQuickImageProvider):
    def __init__(self,paths):
        super().__init__(QQuickImageProvider.Image)
        self.registry={}; self.guard=threading.Lock(); self.cache=ThumbnailCache(paths.cache/'thumbnails')
    def register(self,path):
        path=Path(path).resolve(); info=path.stat(); token=hashlib.sha256(f'{path}:{info.st_size}:{info.st_mtime_ns}'.encode()).hexdigest()
        with self.guard: self.registry[token]=path
        return 'image://atelier/'+token
    def requestImage(self,id,size,requestedSize):
        with self.guard: path=self.registry.get(id)
        image=QImage()
        if path is not None:
            try: image=QImage(str(self.cache.get(path)))
            except Exception: pass
        size.setWidth(image.width()); size.setHeight(image.height())
        return image
