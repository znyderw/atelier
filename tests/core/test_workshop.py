import http.client
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError, Paths
from atelier.workshop import WorkshopError, load_key, query

URL = 'https://api.steampowered.com/IPublishedFileService/QueryFiles/v1/'
THUMB = 'https://images.steamusercontent.com/ugc/1/2/'


class Response(io.BytesIO):
    def __init__(self, body, url=URL):
        super().__init__(body); self._url = url
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


def body(items=(), **extra):
    return json.dumps({'response': {'total': 7, 'next_cursor': 'abc', 'publishedfiledetails': list(items), **extra}}).encode()


def item(**kw):
    base = {'result': 1, 'publishedfileid': '3852216821', 'file_size': '23839505', 'preview_url': THUMB,
            'title': 'Witcher IV Forest', 'subscriptions': 25,
            'tags': [{'tag': t} for t in ('Scene', 'Game', 'Wallpaper', '3840 x 2160', 'Everyone')]}
    base.update(kw); return base


class Truncated(Response):
    def read(self, n=-1): raise http.client.IncompleteRead(b'')


class Recorder:
    def __init__(self, payload=None): self.requests = []; self.payload = payload if payload is not None else body()
    def __call__(self, request, timeout=None):
        self.requests.append((request, timeout)); return Response(self.payload)
    def params(self):
        return parse_qs(urlparse(self.requests[-1][0].full_url).query)


class Query(unittest.TestCase):
    def run_query(self, **kw):
        rec = Recorder(); query('TESTKEY123', opener=rec, **kw); return rec

    def test_params_by_sort(self):
        p = self.run_query(sort='populares').params()
        self.assertEqual((p['query_type'], p['days']), (['3'], ['30']))
        self.assertEqual(self.run_query(sort='recentes').params()['query_type'], ['1'])
        self.assertEqual(self.run_query(sort='votados').params()['query_type'], ['0'])
        p = self.run_query(text='forest').params()
        self.assertEqual((p['query_type'], p['search_text']), (['12'], ['forest']))
        self.assertEqual(self.run_query(text='x' * 150).params()['search_text'], ['x' * 100])
        p = self.run_query().params()
        for k, v in (('appid', '431960'), ('numperpage', '24'), ('return_tags', 'true'), ('cursor', '*'),
                     ('match_all_tags', 'true'), ('requiredtags[0]', 'Everyone'), ('key', 'TESTKEY123')):
            self.assertEqual(p[k], [v])
        request, timeout = self.run_query().requests[0]
        self.assertEqual(timeout, 10)
        self.assertEqual(request.get_header('User-agent'), 'Atelier')
        self.assertTrue(request.full_url.startswith(URL + '?'))

    def test_params_by_kind(self):
        self.assertEqual(self.run_query(kind='cenas').params()['requiredtags[1]'], ['Scene'])
        self.assertEqual(self.run_query(kind='videos').params()['requiredtags[1]'], ['Video'])
        p = self.run_query(kind='todos').params()
        self.assertEqual((p['excludedtags[0]'], p['excludedtags[1]']), (['Web'], ['Application']))
        self.assertNotIn('requiredtags[1]', p)

    def test_hides_anime_unless_asked(self):
        def excluded(p): return [v[0] for k, v in p.items() if k.startswith('excludedtags[')]
        self.assertEqual(excluded(self.run_query(kind='todos').params()), ['Web', 'Application', 'Anime', 'Girls'])
        self.assertEqual(excluded(self.run_query(kind='cenas').params()), ['Anime', 'Girls'])
        self.assertEqual(excluded(self.run_query(kind='videos', anime=True).params()), [])
        self.assertEqual(excluded(self.run_query(kind='todos', anime=True).params()), ['Web', 'Application'])

    def test_cleans_items(self):
        def tags(*t): return [{'tag': x} for x in t]
        items = [item(),
                 item(result=2), item(banned=True), item(publishedfileid='12a'),
                 item(preview_url='http://images.steamusercontent.com/ugc/1/'),
                 item(preview_url='https://evil.example/ugc/1/'),
                 item(preview_url='https://cdn.steamusercontent.com/ugc/1/'),
                 item(preview_url='https://steamusercontent.com/ugc/1/'),
                 item(publishedfileid='12\u00b2'),
                 item(tags=tags('Scene', 'Game')),
                 item(tags=tags('Everyone', 'Game'))]
        out = query('TESTKEY123', opener=Recorder(body(items)))
        self.assertEqual(len(out['items']), 1)
        self.assertEqual(out['items'][0], {'id': 'ws:3852216821', 'wid': '3852216821', 'name': 'Witcher IV Forest',
                                           'kind': 'cena', 'thumb': THUMB, 'res': '3840x2160', 'size': 23839505,
                                           'subs': 25, 'tags': ['game']})
        many = item(title='n' * 200, tags=tags('Video', 'Everyone', *['T%d' % i for i in range(12)], 'L' * 60))
        got = query('TESTKEY123', opener=Recorder(body([many])))['items'][0]
        self.assertEqual((got['kind'], len(got['name']), got['res']), ('vídeo', 160, ''))
        self.assertEqual(got['tags'], ['t%d' % i for i in range(8)])
        long = item(tags=tags('Scene', 'Everyone', 'L' * 60))
        self.assertEqual(query('TESTKEY123', opener=Recorder(body([long])))['items'][0]['tags'], ['l' * 40])

    def test_cursor_and_total(self):
        out = query('TESTKEY123', opener=Recorder(body()))
        self.assertEqual((out['cursor'], out['total']), ('abc', 7))
        self.assertIsNone(query('TESTKEY123', cursor='abc', opener=Recorder(body()))['cursor'])
        raw = json.dumps({'response': {'total': '5', 'publishedfiledetails': []}}).encode()
        out = query('TESTKEY123', opener=Recorder(raw))
        self.assertEqual((out['cursor'], out['total']), (None, 5))

    def test_errors_are_fixed_and_keyless(self):
        full = URL + '?key=TESTKEY123&appid=431960'
        def raiser(exc):
            def opener(*a, **k): raise exc
            return opener
        cases = [
            (raiser(HTTPError(full, 403, 'x', {}, None)), 'a steam recusou a chave.'),
            (raiser(HTTPError(full, 429, 'x', {}, None)), 'muitas buscas seguidas. espere alguns segundos.'),
            (raiser(socket.timeout('timed out')), 'a steam não respondeu a tempo.'),
            (raiser(TimeoutError(full)), 'a steam não respondeu a tempo.'),
            (raiser(URLError(full)), 'não foi possível falar com a steam.'),
            (raiser(HTTPError(full, 500, 'x', {}, None)), 'não foi possível falar com a steam.'),
            (lambda *a, **k: Response(b'x' * (2 * 1024 * 1024 + 1)), 'resposta grande demais.'),
            (lambda *a, **k: Response(b'not json ' + full.encode()), 'resposta inválida da steam.'),
            (lambda *a, **k: Truncated(b''), 'não foi possível falar com a steam.'),
            (lambda *a, **k: Response(b'[1]'), 'resposta inválida da steam.'),
            (lambda *a, **k: Response(body(), url='https://evil.example/x'), 'não foi possível falar com a steam.'),
        ]
        for opener, message in cases:
            with self.assertRaises(WorkshopError) as ctx: query('TESTKEY123', opener=opener)
            exc = ctx.exception
            self.assertEqual(str(exc), message); self.assertEqual(exc.code, 'error')
            self.assertIsInstance(exc, AtelierError)
            self.assertNotIn('TESTKEY123', str(exc)); self.assertNotIn('key=', str(exc))
            self.assertIsNone(exc.__cause__); self.assertTrue(exc.__context__ is None or exc.__suppress_context__)


class LoadKey(unittest.TestCase):
    def test_load_key(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = Paths(home=temp, stock=temp, data=temp)
            with self.assertRaises(WorkshopError) as ctx: load_key(paths)
            self.assertEqual((ctx.exception.code, str(ctx.exception)), ('nokey', 'sem chave da steam.'))
            file = Path(temp) / '.config/atelier/steam-api-key'; file.parent.mkdir(parents=True)
            file.write_text('  \n')
            with self.assertRaises(WorkshopError) as ctx: load_key(paths)
            self.assertEqual(ctx.exception.code, 'nokey')
            file.write_text('abc\n'); self.assertEqual(load_key(paths), 'abc')


if __name__ == '__main__': unittest.main()
