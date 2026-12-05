from pathlib import Path
import select
import socket
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from atelier.core import AtelierError
from atelier.hypr_events import RELEVANT, connect, socket_path, split_events


class SplitEvents(unittest.TestCase):
    def test_split_keeps_partial_tail(self):
        names, rest = split_events(b'openwindow>>a,1,kitty,t\nactivewindow>>kitty,t\nclosewin')
        self.assertEqual(names, ['openwindow'])
        self.assertEqual(rest, b'closewin')

    def test_irrelevant_and_malformed_lines_are_ignored(self):
        names, rest = split_events(b'activewindow>>x\nsemversion\nfullscreen>>1\n')
        self.assertEqual(names, ['fullscreen'])
        self.assertEqual(rest, b'')

    def test_relevant_set_contains_expected_events(self):
        self.assertIn('monitorremovedv2', RELEVANT)
        self.assertNotIn('activewindow', RELEVANT)

    def test_invalid_utf8_is_decoded_with_replacement(self):
        names, rest = split_events(b'minimized>>\xff\n')
        self.assertEqual(names, ['minimized'])
        self.assertEqual(rest, b'')


class SocketPath(unittest.TestCase):
    def test_socket_path(self):
        env = {'XDG_RUNTIME_DIR': '/run/user/1000', 'HYPRLAND_INSTANCE_SIGNATURE': 'abc'}
        self.assertEqual(socket_path(env), Path('/run/user/1000/hypr/abc/.socket2.sock'))

    def test_socket_path_requires_env(self):
        with self.assertRaises(AtelierError) as ctx:
            socket_path({})
        self.assertEqual(str(ctx.exception), 'Hyprland não encontrado.')

    def test_socket_path_requires_signature(self):
        with self.assertRaises(AtelierError):
            socket_path({'XDG_RUNTIME_DIR': '/run/user/1000'})


class Connect(unittest.TestCase):
    def test_connect_reads_from_fake_server(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sig = 'abc'
            sock_dir = base / 'hypr' / sig
            sock_dir.mkdir(parents=True)
            env = {'XDG_RUNTIME_DIR': str(base), 'HYPRLAND_INSTANCE_SIGNATURE': sig}
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.addCleanup(server.close)
            server.bind(str(socket_path(env)))
            server.listen(1)
            client = connect(env)
            self.addCleanup(client.close)
            self.assertFalse(client.getblocking())
            conn, _ = server.accept()
            self.addCleanup(conn.close)
            conn.sendall(b'fullscreen>>1\n')
            ready, _, _ = select.select([client], [], [], 2)
            self.assertTrue(ready, 'cliente não recebeu dados do servidor')
            data = client.recv(4096)
            names, rest = split_events(data)
            self.assertEqual(names, ['fullscreen'])
            self.assertEqual(rest, b'')


if __name__ == '__main__':
    unittest.main()
