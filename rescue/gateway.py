"""GET-only transport. No proxy, cookie jar, automatic redirect or content decoder."""
import http.client
import re
import time
from contextlib import contextmanager
from urllib.parse import urlsplit

LIMIT = 2 * 1024 * 1024


def budget(deadline):
    left = deadline - time.monotonic()
    if left <= 0:
        raise TimeoutError
    return left


@contextmanager
def request(url, headers, deadline):
    parts = urlsplit(url)
    cls = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = cls(parts.hostname, port=parts.port, timeout=min(4, budget(deadline)))
    try:
        conn.connect()
        sock = conn.sock
        sock.settimeout(min(10, budget(deadline)))
        target = parts.path + ("?" + parts.query if parts.query else "")
        conn.request("GET", target, headers=headers)
        with conn.getresponse() as response:
            def chunks():
                while True:
                    if not response.isclosed():
                        sock.settimeout(min(10, budget(deadline)))
                    chunk = response.read1(65536)
                    if not chunk:
                        break
                    yield chunk

            yield response.status, response.getheaders(), chunks()
    finally:
        conn.close()


def download_url(value):
    # Box's documented signed delivery host, never an arbitrary *.boxcloud.com URL.
    if (len(value) > 8192 or not value.isascii()
            or not re.fullmatch(r"https://dl\.boxcloud\.com/[^\s\\#\x00-\x1f\x7f]+", value)):
        raise ValueError("unsafe redirect")
    return value


def fetch(url, name, deadline, transport=None, listing=False):
    remaining, redirected = 2, False
    limit = 131072 if listing else LIMIT
    mime = "application/pdf" if name.endswith(".pdf") else "text/plain"
    allowed = {"application/json"} if listing else {mime, "application/octet-stream"}
    while True:
        status = None
        reason = "protocol"
        try:
            budget(deadline)
            # A fresh connection for every hop. Never forward response or gateway headers.
            with (transport or request)(url, {"Accept-Encoding": "identity"}, deadline) as reply:
                status, pairs, chunks = reply
                h = {}
                for key, value in pairs:
                    key = key.lower()
                    if key in h and key in {"location", "content-type", "content-length",
                                            "transfer-encoding", "content-encoding", "retry-after"}:
                        raise ValueError
                    h[key] = value.strip()
                if h.get("content-encoding", "identity").lower() != "identity":
                    reason = "encoding"
                    raise ValueError
                length = h.get("content-length")
                if length is not None and (not re.fullmatch("[0-9]{1,10}", length)
                                           or int(length) > limit or "transfer-encoding" in h):
                    reason = "size"
                    raise ValueError
                if h.get("transfer-encoding", "chunked").lower() != "chunked":
                    raise ValueError
                if status == 302:
                    reason = "redirect"
                    if listing or redirected:
                        raise ValueError
                    url = download_url(h.get("location", ""))
                    redirected = True
                    continue
                if status == 202:
                    reason = "not ready"
                    delay = h.get("retry-after", "1")
                    if not remaining or not re.fullmatch("[0-5]", delay):
                        raise ValueError
                    remaining -= 1
                    if int(delay) >= budget(deadline):
                        raise TimeoutError
                elif status != 200:
                    reason = "status"
                    raise ValueError
                else:
                    if h.get("content-type", "").split(";")[0].strip().lower() not in allowed:
                        reason = "mime"
                        raise ValueError
                    raw = bytearray()
                    for chunk in chunks:
                        budget(deadline)
                        if len(chunk) + len(raw) > limit:
                            reason = "size"
                            raise ValueError
                        raw.extend(chunk)
                    budget(deadline)
                    if not raw or (length is not None and len(raw) != int(length)):
                        reason = "incomplete"
                        raise ValueError
                    return bytes(raw)
            time.sleep(int(delay))
            continue
        except TimeoutError:
            reason = "timeout"
        except (OSError, ValueError, http.client.HTTPException):
            pass
        raise ValueError(f"Box download rejected for {name} · HTTP {status or 'unavailable'} · {reason}")
