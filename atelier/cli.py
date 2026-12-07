"""atelier-cli: apply / random / current / reindex (used by the carousel selector and keyboard shortcuts)."""
import argparse
import random as random_module
import re
import sys
from .core import AtelierError, Desktop, Library, Paths, Store
from .index import current_ids, write_index

KINDS = {'imagens': 'Estático', 'cenas': 'Cena', 'videos': 'Vídeo'}


class _Parser(argparse.ArgumentParser):
    def error(self, message): raise AtelierError(message)


def _parser():
    p = _Parser(prog='atelier-cli', description='Controle do Atelier pela linha de comando.')
    sub = p.add_subparsers(dest='cmd', required=True, parser_class=_Parser)
    a = sub.add_parser('apply', help='aplica um wallpaper da biblioteca')
    a.add_argument('id'); a.add_argument('--monitor')
    r = sub.add_parser('random', help='aplica um wallpaper aleatório')
    r.add_argument('--kind', choices=[*KINDS, 'favoritos']); r.add_argument('--monitor')
    c = sub.add_parser('current', help='mostra o wallpaper atual do monitor')
    c.add_argument('--monitor')
    sub.add_parser('reindex', help='reconstrói o índice do seletor')
    return p


def _monitor(desktop, name):
    if name is not None:
        if not re.fullmatch(r'[A-Za-z0-9_.:-]+', name): raise AtelierError('Monitor inválido.')
        return name
    for m in desktop.monitors():
        if m.get('focused'): return m['name']
    raise AtelierError('Nenhum monitor focado.')


def main(argv, paths=None, desktop_factory=None, rng=random_module):
    try:
        args = _parser().parse_args(argv)
        paths = paths or Paths()
        store = Store(paths)
        desktop = (desktop_factory or (lambda p, s: Desktop(p, s, enabled=True)))(paths, store)
        if args.cmd == 'reindex': print(write_index(paths)); return 0
        walls = Library(paths, store).wallpapers()
        monitor = _monitor(desktop, args.monitor)
        current = current_ids(paths, walls, desktop.monitors()).get(monitor, '')
        if args.cmd == 'current':
            item = next((w for w in walls if w['id'] == current), None)
            if item: print(f"{item['id']}\t{item['name']}")
            return 0
        if args.cmd == 'apply':
            item = next((w for w in walls if w['id'] == args.id), None)
            if not item: raise AtelierError('Wallpaper não encontrado.')
        else:
            favorites = store.load().get('favorites', {})
            pool = [w for w in walls if (favorites.get(w['id']) if args.kind == 'favoritos'
                                         else not args.kind or w['kind'] == KINDS[args.kind])]
            if not pool: raise AtelierError('Nenhum wallpaper disponível para sortear.')
            item = rng.choice([w for w in pool if w['id'] != current] or pool)
        desktop.apply_wallpaper(item, monitor)
        try: write_index(paths)
        except Exception: print('Aviso: não consegui atualizar o índice do seletor.', file=sys.stderr)
        return 0
    except AtelierError as exc:
        print(str(exc), file=sys.stderr); return 1
    except Exception:
        print('Erro inesperado no atelier-cli.', file=sys.stderr); return 1
