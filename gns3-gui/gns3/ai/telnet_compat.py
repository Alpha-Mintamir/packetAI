#!/usr/bin/env python
#
# Minimal Telnet client compatibility for Python 3.13+ (telnetlib was removed).
# Implements only the API used by console_manager: open, read_very_eager, write, close.
#

import socket


class Telnet:
    """Minimal telnet client using raw socket (replacement for stdlib telnetlib on 3.13+)."""

    def __init__(self, host=None, port=0):
        self._sock = None
        if host is not None and port:
            self.open(host, port)

    def open(self, host, port=0, timeout=None):
        self._sock = socket.create_connection((host, port), timeout=timeout or 10.0)

    def read_very_eager(self):
        """Read all data currently available (non-blocking)."""
        if not self._sock:
            return b""
        self._sock.setblocking(False)
        try:
            chunks = []
            while True:
                try:
                    data = self._sock.recv(4096)
                    if not data:
                        break
                    chunks.append(data)
                except BlockingIOError:
                    break
            return b"".join(chunks)
        finally:
            self._sock.setblocking(True)

    def write(self, data):
        if self._sock:
            self._sock.sendall(data)

    def close(self):
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
