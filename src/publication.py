"""Build only reviewed reader-facing pages. No lab, database or request context."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import quote

from content import ART, CATEGORIES, EXTENSIONS, GUIDE, STORIES
from realm import PUBLIC
from views import PAGES, catalogue, chronicle, home, layout, link, listing, paper, profile

ORIGIN = "https://fernweh.curiaregis.dev"
ROOT = Path(__file__).resolve().parents[1]
PUBLIC_PAGES = {
    "/start": ("Getting Started",
        '<p class="lead">Welcome to Fernweh. Follow the Chronicle, plan a character or explore the '
        'world through our artists’ eyes.</p><ol>'
        '<li>Meet the <a href="/guide/races">races</a> and choose a <a href="/guide/classes">class</a>.</li>'
        '<li>Visit <a href="/armory/Vaelor">Vaelor</a> in the sample Armory. Select a slot to inspect his gear.</li>'
        '<li>Read about <a href="/extensions">seven gameplay experiments</a> and the '
        '<a href="/ascension">Ascension</a> graphics project.</li></ol>'
        '<h2>Realm access</h2><p>The development realm is closed. Registration and game connections '
        'are unavailable. No account is needed to read this site.</p>'),
    "/support": ("Help & Support",
        '<h2>Can I join the realm?</h2><p>The realm is still in development. You can explore the '
        '<a href="/guide">guide</a> and <a href="/armory">sample Armory</a> without signing in.</p>'
        '<h2>Where can I find updates?</h2><p>Read the <a href="/news">Chronicle</a> for development '
        'notes and <a href="/patches">patch announcements</a>. There are no game downloads here.</p>'
        '<h2>Staying safe</h2><p>Fernweh will never ask for credentials or payment on this site. '
        'Keep your personal information private. If a message makes you uncomfortable, leave the '
        'conversation and tell someone you trust.</p>'),
    "/engineering": ("Engineering",
        '<p>Fernweh is an independent Curia Regis study of classic game systems. We publish our '
        'design notes alongside the <a href="/guide">field guide</a> so readers can follow the '
        'decisions behind the work.</p><h2>What is working?</h2><p>Explore fictional character '
        'sheets and compare proposed extensions. Live standings and realm populations are unavailable.</p>'
        '<h2>What comes next?</h2><p>We plan to check each extension in play and compare the results '
        'with the original experience. Follow the <a href="/news">Chronicle</a> for findings.</p>'),
    "/privacy": ("Privacy",
        '<p>This is a read-only publication. It sets no cookies and has no account forms, analytics, '
        'advertising or third-party embeds. Images and fonts are served from this site.</p>'
        '<p>The web server receives ordinary network and browser information to deliver pages. '
        'This publication keeps no visitor database or site access log. Host-level security and '
        'error records may still be created for operations.</p>'
        '<p>The Armory shows fictional characters. No player accounts, private messages or live '
        'activity appear here. External links open sites with their own privacy practices.</p>'),
    "/armory": ("Armory",
        '<p>Choose a fictional adventurer and select an equipment slot to inspect an item. '
        'All names, ratings and progression here are examples.</p>' +
        listing([("/armory/"+c.name, f"{c.name} · {c.level} {c.role} · " +
                  ("PlayerBot" if c.bot else "Human-controlled")) for c in PUBLIC])),
    **{key: PAGES[key] for key in ("/ascension", "/client", "/legal")},
}

def documents():
    stories = STORIES
    yield "/", "Realm News", home(stories)
    for path, (title, body) in PUBLIC_PAGES.items():
        yield path, title, paper(title, body)
    for c in PUBLIC:
        title, body = profile(c)
        yield "/armory/"+c.name, title, paper(title, body)
    for base, records in (("/guide", GUIDE), ("/extensions", EXTENSIONS), ("/media", ART),
                          ("/achievements", {})):
        for path in [base] + [base+"/"+k for k in records]:
            title, body = catalogue(path)
            yield path, title, paper(title, body)
    for topic in CATEGORIES:
        title, body = chronicle("/news", {"category": topic}, stories)
        yield "/news?category="+quote(topic), title, paper(title, body)
    for path in ("/news", "/patches"):
        title, body = chronicle(path, {}, stories)
        yield path, title, paper(title, body)
    for story in stories:
        path = "/news/" + story.slug
        title, body = chronicle(path, {}, stories)
        yield path, title, paper(title, body)


def address(path):
    if path.startswith("/news?category="):
        path = "/news/topics/" + path.split("=")[1].lower().replace("%20", "-")
    if not re.fullmatch(r"/(?:[a-zA-Z0-9-]+(?:/[a-zA-Z0-9-]+)*)?", path):
        raise ValueError("Malformed route")
    return path.rstrip("/") + "/"


class Audit(HTMLParser):
    def __init__(self, paths, origin=ORIGIN):
        self.origin = origin
        super().__init__()
        self.paths = paths

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "form", "input", "textarea", "iframe", "embed", "object", "base"}:
            raise ValueError(f"Interactive or embedded content: {tag}")
        for key, value in attrs:
            if key.startswith("on") or key in ("style", "srcset", "action", "formaction"):
                raise ValueError("Unexpected attribute")
            if key not in ("href", "src"):
                continue
            if value.startswith("#"):
                continue
            if key == "href" and tag == "a" and value in ("https://curiaregis.dev",
                                                          "https://github.com/Kelsidavis/WoWee"):
                continue
            if tag == "link" and dict(attrs).get("rel") == "canonical":
                value = value.removeprefix(self.origin)
            if value.split("#")[0] not in self.paths:
                raise ValueError(f"Unpublished reference: {value}")


def render(origin=ORIGIN, brand=None):
    if not re.fullmatch(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*", origin):
        raise ValueError("Expected an HTTPS origin with a lowercase hostname and no trailing slash")
    rows = list(documents())
    routes = {path: address(path) for path, _, _ in rows}
    if len(set(routes.values())) != len(rows):
        raise ValueError("Duplicate public route")
    files = {}
    assets = ["style.css", "icons.svg", "paper.svg", "dm-sans-OFL.txt", "cormorant-garamond-OFL.txt",
              "media/dm-sans.woff2", "media/cormorant-garamond.woff2"]
    assets += [f"media/{key}.webp" for key in (*ART, "crest", "frame", "medal", "seer")]
    for name in assets:
        path = ROOT / "public" / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Invalid static asset: {name}")
        files[name] = path.read_bytes()
    if brand is not None:
        notices = ["Fernweh Realms by Curia Regis and contributors",
                   "https://github.com/DevCuriaRegis/Fernweh-Website",
                   "Independent adaptation with replacement identity artwork.",
                   "Original editorial content and eligible illustrations under CC BY-SA 4.0.",
                   "https://creativecommons.org/licenses/by-sa/4.0/",
                   "Official marks excluded. Replacement artwork supplied by the operator."]
        for name in ("LICENSE",
                     "LICENSES/CC-BY-SA-4.0.txt"):
            notices.append((ROOT / name).read_text(encoding="utf-8"))
        files["licenses.txt"] = "\n\n".join(notices).encode()
    paths = set(routes.values()) | {"/"+f for f in files}
    errors = {"/404.html": ("Page not found", "That page could not be found."),
              "/500.html": ("The portal is resting", "Please try again in a few minutes.")}
    for path, (title, message) in errors.items():
        rows.append((path, title, paper(title, f"<p>{message}</p>" + link("/", "Return to the Chronicle"))))
    for path, title, body in rows:
        html = layout(path, title, body)
        html = re.sub(r'href="(/[^"]*)"', lambda m: f'href="{routes.get(m[1], m[1])}"', html)
        if path in errors:
            name = path[1:]
            meta = '<meta name="robots" content="noindex">'
        else:
            name = routes[path][1:] + "index.html"
            meta = f'<link rel="canonical" href="{origin}{routes[path]}">'
        html = html.replace("</head>", meta+"</head>")
        if brand is not None:
            html = brand.apply(html, path)
        checker = Audit(paths, origin)
        checker.feed(html)
        checker.close()
        files[name] = html.encode()
    urls = "".join(f"<url><loc>{origin}{url}</loc></url>\n" for url in sorted(routes.values()))
    files["sitemap.xml"] = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                            + urls + '</urlset>\n').encode()
    files["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n".encode()
    return files
