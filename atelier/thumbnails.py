"""Persistent, bounded thumbnails. No desktop interaction."""
import hashlib
import os
from pathlib import Path
import subprocess
from .core import AtelierError, atomic_bytes, lock

PNG=b'\x89PNG\r\n\x1a\n'

class ThumbnailCache:
    # run=None resolves subprocess.run at call time (keeps patching subprocess.run working).
    def __init__(self,directory,run=None): self.directory=Path(directory); self._run=run
    def _exec(self,*args,**kw): return (self._run or subprocess.run)(*args,**kw)
    def _vips(self,source,target):
        tmpdir=self.directory/'tmp'; tmp=tmpdir/(target.stem+'.png')
        try:
            tmpdir.mkdir(parents=True,exist_ok=True)
            self._exec(['vipsthumbnail',str(source),'--smartcrop','attention','-s','640x360','-o',str(tmp)],
                capture_output=True,check=True,timeout=15)
            with open(tmp,'rb') as handle:
                if handle.read(8)!=PNG: return False
            os.replace(tmp,target); return True
        except (OSError,subprocess.SubprocessError): return False
        finally: tmp.unlink(missing_ok=True)
    def get(self,source):
        source=Path(source).resolve(); info=source.stat()
        token=hashlib.sha256(f'{source}:{info.st_size}:{info.st_mtime_ns}:640x360-smart-v2'.encode()).hexdigest()
        target=self.directory/(token+'.png')
        if target.is_file(): return target
        with lock(self.directory/(token+'.lock')):
            if target.is_file(): return target
            if not self._vips(source,target):
                try:
                    result=self._exec(['ffmpeg','-v','error','-i',str(source),'-frames:v','1',
                        '-vf','scale=640:360:force_original_aspect_ratio=decrease','-f','image2pipe','-vcodec','png','-'],
                        capture_output=True,check=True,timeout=15)
                except (OSError,subprocess.SubprocessError) as exc: raise AtelierError('Miniatura indisponível: '+str(exc)) from exc
                if not result.stdout.startswith(PNG): raise AtelierError('Miniatura inválida.')
                atomic_bytes(target,result.stdout)
        self.prune()
        return target
    def prune(self,limit=256*1024*1024):
        entries=[]
        for path in self.directory.glob('*.png'):
            try: info=path.stat()
            except FileNotFoundError: continue
            entries.append((info.st_mtime,info.st_size,path))
        entries.sort(key=lambda e:e[0]); size=sum(e[1] for e in entries)
        for _,length,path in entries:
            if size<=limit: break
            size-=length; path.unlink(missing_ok=True)
