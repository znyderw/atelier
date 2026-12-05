import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.thumbnails import ThumbnailCache

SIG = b'\x89PNG\r\n\x1a\n'


def tiny_png(w=1, h=1):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\x00' + b'\x00\x00\x00' * w for _ in range(h))
    return SIG + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


class ThumbnailTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.source = self.dir / 'src.png'
        self.source.write_bytes(tiny_png())
        self.cache_dir = self.dir / 'cache'
        self.cache_dir.mkdir()

    def test_uses_vips_smartcrop(self):
        calls = []
        def run(argv, **kw):
            calls.append(argv)
            Path(argv[argv.index('-o') + 1]).write_bytes(tiny_png())
            return subprocess.CompletedProcess(argv, 0, b'', b'')
        path = ThumbnailCache(self.cache_dir, run=run).get(self.source)
        self.assertTrue(path.is_file()); self.assertEqual(path.suffix, '.png')
        self.assertEqual(calls[0][0], 'vipsthumbnail')
        self.assertEqual(calls[0][calls[0].index('--smartcrop') + 1], 'attention')
        self.assertEqual(calls[0][calls[0].index('-s') + 1], '640x360')
        self.assertEqual(len(calls), 1)

    def test_falls_back_to_ffmpeg(self):
        calls = []
        def run(argv, **kw):
            calls.append(argv)
            if argv[0] == 'vipsthumbnail': raise subprocess.CalledProcessError(1, argv)
            return subprocess.CompletedProcess(argv, 0, tiny_png(), b'')
        path = ThumbnailCache(self.cache_dir, run=run).get(self.source)
        self.assertTrue(path.is_file())
        self.assertTrue(calls[1][0].startswith('ffmpeg'))
        self.assertEqual(list(self.cache_dir.glob('*.tmp*')), [])
        self.assertEqual([p.name for p in self.cache_dir.iterdir() if p.suffix == '.png'], [path.name])

    def test_cache_hit_skips_tools(self):
        calls = []
        def run(argv, **kw):
            calls.append(argv)
            Path(argv[argv.index('-o') + 1]).write_bytes(tiny_png())
            return subprocess.CompletedProcess(argv, 0, b'', b'')
        cache = ThumbnailCache(self.cache_dir, run=run)
        first = cache.get(self.source); n = len(calls)
        self.assertEqual(cache.get(self.source), first)
        self.assertEqual(len(calls), n)

    @unittest.skipUnless(shutil.which('vipsthumbnail') and shutil.which('vips'), 'vips ausente')
    def test_real_vips_crops_to_16_9(self):
        src = self.dir / 'black.png'
        subprocess.run(['vips', 'black', str(src), '1000', '1000'], check=True)
        path = ThumbnailCache(self.cache_dir).get(src)
        w, h = struct.unpack('>II', path.read_bytes()[16:24])
        self.assertEqual((w, h), (640, 360))


if __name__ == '__main__':
    unittest.main()
