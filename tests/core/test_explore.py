import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError, Paths, Store, Desktop
from atelier.explore import download_wallhaven
from atelier.service import Service

GOOD = 'https://w.wallhaven.cc/full/ab/wallhaven-ab12cd.png'


def png_bytes():
    return subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=red:s=32x18',
                           '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-'],
                          capture_output=True, check=True, timeout=15).stdout


class Response(io.BytesIO):
    def __init__(self, body, url=GOOD, kind='image/png'):
        super().__init__(body); self._url = url; self.headers = {'Content-Type': kind}
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


class Download(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.dest = Path(self.temp.name)
    def tearDown(self): self.temp.cleanup()

    def test_rejects_urls_outside_wallhaven_full(self):
        for url in ('http://w.wallhaven.cc/full/ab/wallhaven-ab12cd.png',
                    'https://w.wallhaven.cc.evil.com/full/ab/wallhaven-ab12cd.png',
                    'https://w.wallhaven.cc/full/ab/../../etc/passwd',
                    'https://w.wallhaven.cc/full/ab/wallhaven-ab12cd.exe',
                    'file:///etc/passwd'):
            opener = lambda *a, **k: self.fail('não deveria baixar ' + url)
            with self.assertRaises(AtelierError): download_wallhaven(url, self.dest, opener)

    def test_rejects_redirect_to_other_host(self):
        opener = lambda *a, **k: Response(png_bytes(), url='https://evil.example/x.png')
        with self.assertRaises(AtelierError): download_wallhaven(GOOD, self.dest, opener)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_rejects_non_image_and_oversize(self):
        with self.assertRaises(AtelierError):
            download_wallhaven(GOOD, self.dest, lambda *a, **k: Response(b'<html>', kind='text/html'))
        with self.assertRaises(AtelierError):
            download_wallhaven(GOOD, self.dest, lambda *a, **k: Response(b'x' * 50, kind='image/png'), limit=10)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_saves_with_wallhaven_name(self):
        path = download_wallhaven(GOOD, self.dest, lambda *a, **k: Response(png_bytes()))
        self.assertEqual(path.name, 'wallhaven-ab12cd.png')
        self.assertTrue(path.read_bytes().startswith(b'\x89PNG'))


class ServiceAction(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); root = Path(self.temp.name)
        self.p = Paths(root / 'home', root / 'stock', root / 'data'); self.p.home.mkdir()
        self.service = Service(self.p, Desktop(self.p, Store(self.p), enabled=False))
    def tearDown(self): self.temp.cleanup()

    def test_imports_into_library_named_by_id(self):
        with patch('atelier.explore.urlopen', lambda *a, **k: Response(png_bytes())):
            state = self.service.dispatch('wallhaven', {'url': GOOD})
        names = [w['name'] for w in state['wallpapers']]
        self.assertIn('wallhaven-ab12cd', names)

    def test_apply_requires_desktop(self):
        with patch('atelier.explore.urlopen', lambda *a, **k: Response(png_bytes())):
            with self.assertRaises(AtelierError):
                self.service.dispatch('wallhaven', {'url': GOOD, 'monitor': 'DP-1'})


if __name__ == '__main__':
    unittest.main()
