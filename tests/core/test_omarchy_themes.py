import http.client
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError, Paths
from atelier.omarchy_themes import ThemeListError, folder_name, install_theme, installed, list_themes, parse_page

PAGE = 'https://omarchy.org/themes/'


def card(repo, img, name):
    return (f'<li><a href="{repo}" class="group block"><img src="{img}" alt="x theme screenshot" width="1200" height="675" '
            f'loading="lazy" decoding="async" class="w-full"/><span class="mt-2.5 block font-mono">{name}</span></a></li>')


HTML = '<html><ul>' + ''.join([
    card('https://github.com/pedroresende/omarchy-851-theme', '/assets/themes/851.webp', '851'),
    card('https://github.com/gaius-codius/omarchy-batroun-theme', '/assets/themes/batroun.webp', 'Batroun &amp; Co'),
    card('https://github.com/JJDizz1L/aetheria', '/assets/themes/aetheria.webp', 'Aetheria'),
    card('https://github.com/pedroresende/omarchy-851-theme', '/assets/themes/851.webp', 'Duplicado'),
    card('https://gitlab.com/a/omarchy-foo-theme', '/assets/themes/foo.webp', 'Foo'),
    card('https://github.com/a/omarchy-bar-theme', '/assets/themes/bar.png', 'Bar'),
    card('https://github.com/x/..', '/assets/themes/dots.webp', 'Dots'),
]) + '</ul></html>'


class Response(io.BytesIO):
    def __init__(self, body, url=PAGE): super().__init__(body); self._url = url
    def geturl(self): return self._url
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


class Truncated(Response):
    def read(self, n=-1): raise http.client.IncompleteRead(b'')


class Opener:
    def __init__(self): self.calls = 0; self.fail = False; self.truncate = False; self.body = HTML; self.url = PAGE
    def __call__(self, request, timeout=None):
        self.calls += 1
        if self.truncate: return Truncated(b'')
        if self.fail: raise URLError('boom secret')
        return Response(self.body.encode(), self.url)


class Parse(unittest.TestCase):
    def test_parse_page(self):
        items = parse_page(HTML)
        self.assertEqual([i['id'] for i in items], ['th:851', 'th:batroun', 'th:aetheria'])
        self.assertEqual(items[0]['thumb'], 'https://omarchy.org/assets/themes/851.webp')
        self.assertEqual(items[1]['name'], 'Batroun & Co')
        self.assertEqual(items[1]['repo'], 'https://github.com/gaius-codius/omarchy-batroun-theme')

    def test_parse_page_no_cards_raises(self):
        with self.assertRaises(ThemeListError): parse_page('<html></html>')

    def test_folder_name(self):
        self.assertEqual(folder_name('https://github.com/gaius-codius/omarchy-batroun-theme'), 'batroun')
        self.assertEqual(folder_name('https://github.com/JJDizz1L/aetheria'), 'aetheria')
        self.assertEqual(folder_name('https://github.com/a/omarchy-Foo-Theme.git'), 'foo-theme')
        self.assertIsNone(folder_name('https://github.com/a/-x'))


class Listing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.paths = Paths(home=Path(self.tmp.name) / 'home', stock=Path(self.tmp.name) / 'stock', data=Path(self.tmp.name) / 'data')

    def test_list_themes_cache(self):
        op = Opener()
        first = list_themes(self.paths, opener=op, now=lambda: 1000.0)
        self.assertEqual(len(first), 3); self.assertEqual(op.calls, 1)
        list_themes(self.paths, opener=op, now=lambda: 1000.0 + 86399); self.assertEqual(op.calls, 1)
        list_themes(self.paths, opener=op, now=lambda: 1000.0 + 86401); self.assertEqual(op.calls, 2)
        list_themes(self.paths, refresh=True, opener=op, now=lambda: 1000.0 + 86402); self.assertEqual(op.calls, 3)

    def test_stale_cache_on_failure(self):
        op = Opener(); list_themes(self.paths, opener=op, now=lambda: 0.0)
        op.fail = True
        self.assertEqual(len(list_themes(self.paths, opener=op, now=lambda: 999999.0)), 3)

    def test_truncated_body(self):
        op = Opener(); op.truncate = True
        with self.assertRaises(ThemeListError) as ctx: list_themes(self.paths, opener=op)
        self.assertEqual(str(ctx.exception), 'não foi possível falar com o omarchy.org.')
        op.truncate = False; list_themes(self.paths, opener=op, now=lambda: 0.0); op.truncate = True
        self.assertEqual(len(list_themes(self.paths, opener=op, now=lambda: 999999.0)), 3)

    def test_unparsable_page_with_stale_cache(self):
        op = Opener(); list_themes(self.paths, opener=op, now=lambda: 0.0)
        op.body = '<html></html>'
        self.assertEqual(len(list_themes(self.paths, opener=op, now=lambda: 999999.0)), 3)

    def test_no_cache_failure(self):
        op = Opener(); op.fail = True
        with self.assertRaises(ThemeListError) as ctx: list_themes(self.paths, opener=op)
        self.assertEqual(str(ctx.exception), 'não foi possível falar com o omarchy.org.')
        self.assertNotIn('secret', str(ctx.exception))

    def test_corrupt_cache_and_redirect(self):
        cache = self.paths.home / '.cache/atelier/omarchy-themes.json'
        cache.parent.mkdir(parents=True); cache.write_text('{nope')
        op = Opener(); op.url = 'https://evil.example/themes/'
        with self.assertRaises(ThemeListError): list_themes(self.paths, opener=op)
        op.url = PAGE
        self.assertEqual(len(list_themes(self.paths, opener=op)), 3)
        self.assertEqual(len(json.loads(cache.read_text())['items']), 3)


class Install(unittest.TestCase):
    REPO = 'https://github.com/gaius-codius/omarchy-batroun-theme'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.paths = Paths(home=root / 'home', stock=root / 'stock', data=root / 'data')
        self.calls = []

    def runner(self, colors='background = "#000000"\nforeground = "#ffffff"\naccent = "#ff0000"\n', fail=None):
        def run(argv, timeout=8, env=None):
            self.calls.append((argv, timeout))
            if argv[0] == fail: raise AtelierError('secret detail')
            if argv[0] == 'git':
                Path(argv[-1]).mkdir(parents=True)
                if colors is not None: (Path(argv[-1]) / 'colors.toml').write_text(colors)
        return run

    def leftovers(self):
        return [p.name for p in self.paths.user.iterdir() if p.name.startswith('.atelier-install-')] if self.paths.user.exists() else []

    def test_install_ok(self):
        self.assertEqual(install_theme(self.paths, self.REPO, runner=self.runner()), 'batroun')
        self.assertTrue((self.paths.user / 'batroun/colors.toml').is_file())
        self.assertEqual(self.leftovers(), []); self.assertTrue(installed(self.paths, 'batroun'))
        clone = self.calls[1][0]
        self.assertEqual(clone[:6], ['git', 'clone', '--depth', '1', '--', self.REPO])
        self.assertEqual(self.calls[1][1], 120)
        self.assertTrue(clone[6].startswith(str(self.paths.user / '.atelier-install-')))

    def test_not_a_theme(self):
        for colors in (None, 'background = "#000000"\n', 'background = [', 'background = "red"\nforeground = "#fff"\naccent = "#f00"\n'):
            with self.assertRaises(AtelierError) as ctx: install_theme(self.paths, self.REPO, runner=self.runner(colors=colors))
            self.assertEqual(str(ctx.exception), 'esse repositório não é um tema do omarchy.')
            self.assertEqual(self.leftovers(), []); self.assertFalse((self.paths.user / 'batroun').exists())

    def test_git_failure(self):
        with self.assertRaises(AtelierError) as ctx: install_theme(self.paths, self.REPO, runner=self.runner(fail='git'))
        self.assertEqual(str(ctx.exception), 'não foi possível baixar o tema.'); self.assertEqual(self.leftovers(), [])

    def test_already_installed(self):
        (self.paths.stock / 'batroun').mkdir(parents=True)
        with self.assertRaises(AtelierError) as ctx: install_theme(self.paths, self.REPO, runner=self.runner())
        self.assertEqual(str(ctx.exception), 'esse tema já está instalado.'); self.assertEqual(self.calls, [])

    def test_bad_repo(self):
        for repo in ('https://gitlab.com/a/b', 'https://github.com/x/..', '--upload-pack=x'):
            with self.assertRaises(AtelierError): install_theme(self.paths, repo, runner=self.runner())
        self.assertEqual(self.calls, [])


if __name__ == '__main__': unittest.main()
