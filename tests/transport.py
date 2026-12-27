"""No sockets. Replay explicit status/header/body triples at the adapter boundary."""
from contextlib import contextmanager
from types import SimpleNamespace
from urllib.parse import urlsplit


def reply(status=200, headers=None, body=b""):
    return status, list((headers or {}).items()), [body]


def transport(handler):
    @contextmanager
    def mock(url, headers, deadline):
        yield handler(SimpleNamespace(url=url, path=urlsplit(url).path, headers=headers, method="GET"))
    return mock
