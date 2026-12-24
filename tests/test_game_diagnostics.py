from collections import namedtuple
import socket
import threading
import unittest
from unittest.mock import Mock
from game_diagnostics import Connection, SocketHistory, connection_rows, monitor, snapshot


Conn = namedtuple('Conn', 'type laddr raddr status')


class GameDiagnosticsTests(unittest.TestCase):
    def test_tcp_ipv4_ipv6_and_udp(self):
        rows = connection_rows([
            Conn(socket.SOCK_STREAM, ('127.0.0.1', 42), ('192.0.2.1', 443), 'SYN_SENT'),
            Conn(socket.SOCK_STREAM, ('::1', 43), ('2001:db8::1', 7777), 'ESTABLISHED'),
            Conn(socket.SOCK_STREAM, ('0.0.0.0', 44), (), 'LISTEN'),
            Conn(socket.SOCK_DGRAM, ('0.0.0.0', 45), ('192.0.2.2', 5000), 'NONE'),
        ])
        self.assertEqual(rows, {
            Connection('TCP', 42, '192.0.2.1:443', 'SYN_SENT'),
            Connection('TCP', 43, '[2001:db8::1]:7777', 'ESTABLISHED'),
            Connection('UDP', 45, 'неизвестен', 'локальный сокет'),
        })

    def test_history_changes_bounded(self):
        history = SocketHistory(maximum=2)
        row = Connection('TCP', 42, '192.0.2.1:443', 'SYN_SENT')
        history.observe({row}, '12:00:00')
        history.observe({row}, '12:00:02')
        self.assertEqual(history.total, 1)
        history.observe(set(), '12:00:04')
        history.observe({row}, '12:00:06')
        self.assertEqual(len(history.events), 2)
        self.assertIn('Скрыто старых событий: 1', history.report())

    def test_reused_pid_denied(self):
        process = Mock()
        process.is_running.return_value = True
        process.create_time.return_value = 22
        with self.assertRaises(RuntimeError):
            snapshot(process, 21)
        process.net_connections.assert_not_called()

    def test_monitor_stops_on_access_error(self):
        process = Mock()
        process.is_running.return_value = True
        process.create_time.return_value = 22
        process.net_connections.side_effect = PermissionError('denied')
        publish = Mock()
        monitor(process, 22, threading.Event(), publish)
        self.assertTrue(publish.call_args.args[1])
        self.assertIn('denied', publish.call_args.args[0])

    def test_monitor_cancellation(self):
        stop = threading.Event()
        stop.set()
        process = Mock()
        publish = Mock()
        monitor(process, 22, stop, publish)
        process.net_connections.assert_not_called()
        self.assertTrue(publish.call_args.args[1])


if __name__ == '__main__':
    unittest.main()
