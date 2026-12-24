"""Opt-in, read-only socket table snapshots for one explicitly selected process."""
from collections import deque
from dataclasses import dataclass
import socket
import time


@dataclass(frozen=True, order=True)
class Connection:
    protocol: str
    local_port: int
    remote: str
    state: str

    def describe(self):
        return f'{self.protocol}  локальный порт {self.local_port}  →  {self.remote}  {self.state}'


def connection_rows(connections):
    rows = set()
    for conn in connections:
        if not conn.laddr:
            continue
        if conn.type == socket.SOCK_STREAM:
            if not conn.raddr:  # Listening sockets are not remote connections.
                continue
            host, port = conn.raddr
            remote = f'[{host}]:{port}' if ':' in host else f'{host}:{port}'
            rows.add(Connection('TCP', conn.laddr[1], remote, conn.status))
        elif conn.type == socket.SOCK_DGRAM:
            # Windows IP Helper UDP tables do not expose the remote endpoint.
            rows.add(Connection('UDP', conn.laddr[1], 'неизвестен', 'локальный сокет'))
    return rows


class SocketHistory:
    def __init__(self, maximum=400):
        self.previous = set()
        self.events = deque(maxlen=maximum)
        self.total = 0

    def observe(self, rows, stamp):
        for prefix, changes in (('+', rows - self.previous), ('−', self.previous - rows)):
            for row in sorted(changes):
                self.events.append(f'{stamp}  {prefix}  {row.describe()}')
                self.total += 1
        self.previous = set(rows)

    def report(self):
        tcp = sum(row.protocol == 'TCP' for row in self.previous)
        udp = sum(row.protocol == 'UDP' for row in self.previous)
        header = f'Последний снимок: TCP {tcp} · UDP {udp}\n'
        if self.total > len(self.events):
            header += f'Скрыто старых событий: {self.total - len(self.events)}\n'
        return header + '\n'.join(self.events)


def snapshot(process, expected_created):
    """Check identity on every read so a reused PID does not select another app."""
    if not process.is_running() or process.create_time() != expected_created:
        raise RuntimeError('Выбранный процесс завершён.')
    rows = connection_rows(process.net_connections(kind='inet'))
    if not process.is_running():
        raise RuntimeError('Выбранный процесс завершён.')
    return rows


def monitor(process, expected_created, stop, publish, interval=2, duration=1800):
    """Background worker. No network requests, packet capture, or file writes."""
    history = SocketHistory()
    deadline = time.monotonic() + duration
    while not stop.is_set() and time.monotonic() < deadline:
        try:
            rows = snapshot(process, expected_created)
            history.observe(rows, time.strftime('%H:%M:%S'))
        except Exception as error:
            publish(history.report() + '\nНаблюдение остановлено: ' + str(error)[:200], True)
            return
        publish(history.report(), False)
        stop.wait(interval)
    publish(history.report() + '\nНаблюдение завершено.', True)
