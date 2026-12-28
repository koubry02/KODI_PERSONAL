# -*- coding: utf-8 -*-
# KODI_PERSONAL build: a small WebSocket client (RFC 6455, text only) for the
# line to the phones. Always outwards from the TV: nothing at home is opened.
import base64
import hashlib
import os
import select
import socket
import ssl
import struct
import threading
from urllib.parse import urlsplit

BIGGEST = 256 * 1024


class Closed(Exception):
    def __init__(self, code=1006, why=''):
        super(Closed, self).__init__('{} {}'.format(code, why))
        self.code = code


class Line(object):
    def __init__(self, url, protocols, timeout=10):
        parts = urlsplit(url)
        secure = parts.scheme in ('https', 'wss')
        host, port = parts.hostname, parts.port or (443 if secure else 80)
        self.lock, self.buffer = threading.Lock(), b''
        self.sock = socket.create_connection((host, port), timeout)
        try:
            if secure:
                self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=host)
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            key = base64.b64encode(os.urandom(16)).decode('ascii')
            self.sock.sendall('\r\n'.join((
                'GET {} HTTP/1.1'.format(parts.path or '/'), 'Host: ' + parts.netloc, 'Upgrade: websocket',
                'Connection: Upgrade', 'Sec-WebSocket-Version: 13', 'Sec-WebSocket-Key: ' + key,
                'Sec-WebSocket-Protocol: ' + ', '.join(protocols), 'User-Agent: Kodi', '', '')).encode('ascii'))
            while b'\r\n\r\n' not in self.buffer:
                self._more()
                if len(self.buffer) > 32768:
                    raise Closed(1002, 'long answer')
            head, _, self.buffer = self.buffer.partition(b'\r\n\r\n')
            lines = head.decode('latin-1').split('\r\n')
            if ' 101' not in lines[0]:
                raise Closed(1002, lines[0][:60])
            wanted = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
            if wanted.decode() not in [x.partition(':')[2].strip() for x in lines
                                       if x.lower().startswith('sec-websocket-accept:')]:
                raise Closed(1002, 'not a line')
        except BaseException:
            self.sock.close()
            raise

    def _more(self):
        data = self.sock.recv(65536)
        if not data:
            raise Closed()
        self.buffer += data

    def _take(self, count):
        while len(self.buffer) < count:
            self._more()
        out, self.buffer = self.buffer[:count], self.buffer[count:]
        return out

    def _frame(self, kind, data):
        size = len(data)
        head = struct.pack('>BB', 0x80 | kind, 0x80 | size) if size < 126 else \
            struct.pack('>BBH', 0x80 | kind, 0xFE, size) if size < 65536 else \
            struct.pack('>BBQ', 0x80 | kind, 0xFF, size)
        mask = os.urandom(4)
        if data:
            pad = (mask * (size // 4 + 1))[:size]
            data = (int.from_bytes(data, 'big') ^ int.from_bytes(pad, 'big')).to_bytes(size, 'big')
        with self.lock:
            self.sock.sendall(head + mask + data)

    def send(self, text):
        self._frame(1, text.encode('utf-8'))

    def ready(self, seconds):
        """Something to read within SECONDS."""
        if self.buffer or (hasattr(self.sock, 'pending') and self.sock.pending()):
            return True
        return bool(select.select([self.sock], [], [], seconds)[0])

    def read(self):
        """The next text, or None for something that was not text. Raises Closed."""
        parts, started = [], False
        while True:
            first, second = self._take(2)
            kind, size = first & 15, second & 127
            if size == 126:
                size = struct.unpack('>H', self._take(2))[0]
            elif size == 127:
                size = struct.unpack('>Q', self._take(8))[0]
            if size > BIGGEST or second & 128:
                raise Closed(1009, 'too big')
            data = self._take(size)
            if kind == 8:
                code = struct.unpack('>H', data[:2])[0] if len(data) >= 2 else 1005
                raise Closed(code)
            if kind == 9:
                self._frame(10, data)
            elif kind in (0, 1):
                parts.append(data)
                started = True
                if sum(map(len, parts)) > BIGGEST:
                    raise Closed(1009, 'too big')
                if first & 128:
                    return b''.join(parts).decode('utf-8', 'replace')
                continue
            if not started:
                return None

    def close(self):
        try:
            self._frame(8, struct.pack('>H', 1000))
        except Exception:
            pass
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        self.sock.close()
