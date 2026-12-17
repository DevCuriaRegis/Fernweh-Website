# SPDX-License-Identifier: MPL-2.0
"""Read-only WSGI application and loopback preview runner."""
import argparse
from collections import OrderedDict
from http import HTTPStatus
import ipaddress
import mimetypes
from pathlib import Path
import re
import sys
import threading
import time
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]
from publication import ORIGIN, render
from branding import Brand
from snapshot import Cache, secret
from ui import frame, profile, search
from directory_policy import Directory
from directory_ui import directory as listing, NOTICE


class Limit:
    def __init__(self, capacity=30):
        self.capacity = capacity
        self.buckets = OrderedDict()
        self.lock = threading.Lock()

    def allow(self, peer, now):
        with self.lock:
            tokens, last = self.buckets.pop(peer, (self.capacity, now))
            tokens = min(self.capacity, tokens + max(0, now-last) * self.capacity/60)
            self.buckets[peer] = (max(0, tokens-1) if tokens >= 1 else tokens, now)
            if len(self.buckets) > 4096:
                self.buckets.popitem(last=False)
            return tokens >= 1


def parameters(raw):
    if len(raw) > 128:
        raise ValueError
    args = parse_qs(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=2, errors="strict")
    if any(k not in ("q", "page") or len(v)!=1 for k,v in args.items()):
        raise ValueError
    q = args.get("q", [""])[0].strip()
    page = args.get("page", ["1"])[0]
    if ("q" in args and (not 2 <= len(q) <= 12 or not q.isalpha())) or not re.fullmatch("[1-9]|1[0-9]|20",page):
        raise ValueError
    return q, int(page)


class Application:
    def __init__(self, cache=None, icons=None, proxy=False, origin=ORIGIN, brand=None):
        self.cache, self.proxy = cache, proxy
        self.demo = cache is None
        self.directory = isinstance(cache, Directory)
        if self.demo:
            from demo import sample
            self.fixture = sample()
        self.rate, self.total = Limit(), Limit(600)
        self.icon_rate = Limit(360)
        self.brand = brand
        self.files = {"/"+k: v for k,v in render(origin,brand).items() if not k.startswith("armory/")}
        if brand:
            self.files.update({"/media/crest.webp":brand.logo, "/media/medal.webp":brand.icon})
        self.files["/armory.css"] = (HERE/"armory.css").read_bytes()
        self.media = {}
        if icons:
            for p in icons.glob("*.webp"):
                if re.fullmatch("[a-z0-9_-]{1,96}",p.stem) and not p.is_symlink() and p.is_file():
                    self.media[p.stem] = p
        # The preview serves a copy of the static portal with current Armory links.
        for path, value in list(self.files.items()):
            if path == "/sitemap.xml":
                self.files[path] = re.sub(rb'<url><loc>[^<]+/armory/(Vaelor|Aveline)/</loc></url>', b'', value)
            if path.endswith(".html"):
                value = re.sub(rb'/armory/(Vaelor|Aveline)/', b'/armory/', value)
                if not self.demo:
                    if self.directory and path in ("/privacy/index.html","/support/index.html","/start/index.html"):
                        value = value.replace(b"</main>", NOTICE.encode()+b"</main>")
                        value = value.replace(b"The Armory shows fictional characters.",b"The Armory lists eligible saved characters automatically.")
                    value = value.replace(b"The Armory shows fictional characters.", b"The Armory shows approved saved profiles.")
                    value = value.replace(b"Explore fictional character sheets", b"Explore saved character sheets")
                    value = value.replace(b"sample Armory", b"Armory")
                    if path == "/news/portal/index.html":
                        value = value.replace(b"<main id=\"main\" tabindex=\"-1\">",
                                              b'<main id="main" tabindex="-1"><div class="record">'
                                              b'Opening edition archive &middot; these sample profiles are retired.</div>')
                    value = value.replace(b"Visit <a href=\"/armory/\">Vaelor</a> in the Armory. Select a slot to inspect his gear.",
                                          b'Search the <a href="/armory/">Armory</a> for a saved character.')
                self.files[path] = value

    def route(self, path, raw, peer):
        html = "text/html; charset=utf-8"
        if path != "/armory" and not path.startswith("/armory/"):
            if path.endswith("/"):
                path += "index.html"
            if path == "/news" and raw == "category=Maintenance":
                path = "/news/topics/maintenance/index.html"
            if path not in self.files and path+"/index.html" in self.files:
                path += "/index.html"
            if path not in self.files:
                return 404, self.files["/404.html"], html
            mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
            return 200, self.files[path], mime
        def fail(code, message):
            return code, frame("Character Armory", f'<p class="hint">{message}</p><a href="/armory/">Search again</a>',
                               self.demo), html
        now = time.monotonic()
        is_media = path.startswith("/armory/icons/")
        limit = self.icon_rate if is_media else self.rate
        if not limit.allow(peer, now) or (not is_media and not self.total.allow("all",now)):
            return fail(429, "Please wait a minute before trying again.")
        data, stale = (self.fixture, False) if self.demo else self.cache.get(time.time())
        if not data:
            return fail(503, "Saved profiles are temporarily unavailable.")
        icon = re.fullmatch(r"/armory/icons/([a-z0-9_-]+)\.webp",path)
        if icon and not icon[1].startswith("portrait-") and icon[1] in self.media:
            return 200, self.media[icon[1]].read_bytes(), "image/webp"
        if path in ("/armory", "/armory/"):
            try:
                if self.directory or self.demo:
                    return 200, listing(data, raw, self.demo, stale), html
                query, page = parameters(raw)
                return 200, search(data, query, page, self.demo, stale), html
            except ValueError:
                return fail(400, "Check the filters and page. Use 2 to 12 letters for a name and levels 1 to 70.")
        portrait = re.fullmatch(r"/armory/icons/portrait-([a-f0-9]{32})\.webp",path)
        if portrait and portrait[1] in data["profiles"] and "portrait-"+portrait[1] in self.media:
            return 200, self.media["portrait-"+portrait[1]].read_bytes(), "image/webp"
        match = re.fullmatch(r"/armory/([A-Za-z0-9]{1,32})/?",path)
        if not match or raw or match[1].lower() not in data["profiles"]:
            return fail(404, "This profile is unavailable.")
        return 200, profile(data, match[1].lower(), self.media, self.demo, stale), html

    def __call__(self, env, start_response):
        headers = [("Cache-Control","no-store"),("X-Robots-Tag","noindex, nofollow"),
                   ("X-Content-Type-Options","nosniff"),("Referrer-Policy","no-referrer"),
                   ("Content-Security-Policy","default-src 'none'; style-src 'self'; font-src 'self'; "
                    "img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")]
        method = env["REQUEST_METHOD"]
        try:
            peer = ipaddress.ip_address(env["REMOTE_ADDR"])
            if self.proxy:
                if not peer.is_loopback:
                    raise ValueError
                peer = ipaddress.ip_address(env["HTTP_X_ARMORY_PEER"])
            if peer.version == 6:
                peer = ipaddress.ip_network((peer,64), strict=False)
            if method not in ("GET","HEAD"):
                status, payload, mime = 405, b"Method not allowed", "text/plain"
                headers.append(("Allow","GET, HEAD"))
            else:
                status, payload, mime = self.route(env["PATH_INFO"], env.get("QUERY_STRING",""), str(peer))
                if self.brand and env["PATH_INFO"].startswith("/armory") and mime.startswith("text/html"):
                    payload = self.brand.apply(payload.decode("utf-8"), "/armory").encode("utf-8")
        except Exception:
            status, payload, mime = 503, b"Armory unavailable", "text/plain"
        headers.extend([("Content-Type",mime),("Content-Length",str(len(payload)))])
        if status in (429,503):
            headers.append(("Retry-After","60"))
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [] if method=="HEAD" else [payload]


def connected(directory, proxy=False, origin=ORIGIN, brand=None):
    return Application(Cache(directory/"armory.snapshot",secret(directory/"signing.hex")),
                       directory/"icons", proxy, origin, brand)


def public_site(folder, proxy=False, origin=ORIGIN, brand=None):
    return Application(Directory(folder),folder/"icons",proxy,origin,brand)


if __name__ == "__main__":
    from wsgiref.simple_server import make_server, WSGIRequestHandler

    class Quiet(WSGIRequestHandler):
        def log_message(self, *args):
            pass

    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--connected", type=Path)
    mode.add_argument("--public-directory", type=Path)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--origin", default=ORIGIN)
    parser.add_argument("--brand", type=Path)
    args = parser.parse_args()
    options = dict(origin=args.origin, brand=Brand.load(args.brand) if args.brand else None)
    app = (Application(**options) if args.demo else public_site(args.public_directory,**options)
           if args.public_directory else connected(args.connected, **options))
    with make_server("127.0.0.1", args.port, app, handler_class=Quiet) as http:
        print(f"Staging at http://127.0.0.1:{http.server_port}/armory/",flush=True)
        http.serve_forever()
