from datetime import date
from html import escape as esc
from urllib.parse import quote

from content import ART, CATEGORIES, EXTENSIONS, GUIDE, STORIES
from realm import AWARDS, SLOTS, status


def icon(symbol):
    return f'<svg class="icon" aria-hidden="true"><use href="/icons.svg#{symbol}"/></svg>'


def picture(art, style="", decorative=False):
    alt = "" if decorative else ART[art][1]
    return f'<img class="{style}" src="/media/{art}.webp" alt="{esc(alt)}">'


def link(url, title, cls=""):
    return f'<a class="{cls}" href="{esc(url)}">{esc(title)}</a>'


def heading(title):
    return f'<h1 class="section">{esc(title)}</h1>'


def listing(items):
    return '<ul class="directory">' + ''.join(f'<li>{link(*item)}</li>' for item in items) + '</ul>'


def nav(path):
    groups = [
        ("scroll", "The Chronicle", [("/", "Realm News"), ("/news", "News Archive"), ("/patches", "Patch Notes")]),
        ("map", "First Visit", [("/start", "Getting Started"), ("/client", "Client Information")]),
        ("book", "Game Guide", [("/guide", "Guide Index"), ("/armory", "Armory"),
         ("/achievements", "Achievements")] + [("/guide/"+key, GUIDE[key][0]) for key in
         ("classes", "races", "professions", "talents", "dungeons", "raids", "battlegrounds", "arenas")]),
        ("star", "Beyond the Realm", [("/extensions", "Gameplay Extensions"), ("/ascension", "Fernweh Ascension"),
         ("/media", "Media Gallery"), ("/engineering", "Engineering"), ("/support", "Support")])
    ]
    panels = ""
    for symbol, title, links in groups:
        entries = ''.join(f'<li><a href="{url}"' + (' aria-current="page"' if path == url else '') +
                          f'>{label}</a></li>' for url, label in links)
        panels += (f'<details open class="navbox"><summary>{icon(symbol)}{title}</summary>'
                   f'<ul>{entries}</ul></details>')
    return f'<nav aria-label="Portal">{panels}</nav><div class="seer" aria-hidden="true"></div>'


def sidebar():
    state, humans, bots, upkeep, last = status(None, 0)
    account = link("/start", "Getting Started", "button") + link("/client", "Game access closed", "signin")
    shortcuts = ''.join(f'<li><a href="/{url}">{icon(symbol)}{name}</a></li>' for url, symbol, name in [
        ("start", "map", "Getting Started"), ("client", "gear", "Client Information"), ("armory", "shield", "Armory"),
        ("extensions", "star", "Gameplay Extensions"), ("support", "help", "Help & Support")])
    return f'''
    <aside aria-label="Realm information">
      <div class="join frame">{account}</div>
      <section class="box"><h2>{icon("globe")}Realm Status</h2>
        <div class="realm"><strong>Fernweh</strong><span>{state}</span></div>
        <dl class="stats"><dt>Client</dt><dd>2.4.3 · 8606</dd><dt>Players</dt><dd>{humans}</dd>
        <dt>PlayerBots</dt><dd>{bots}</dd><dt>Maintenance</dt><dd>{upkeep}</dd>
        <dt>Last verified</dt><dd>{last}</dd></dl></section>
      <section class="box quick"><h2>{icon("compass")}Quick Links</h2><ul>{shortcuts}</ul></section>
      <section class="box"><h2>{icon("picture")}Featured Artwork</h2>
      <a class="feature" href="/media/grove">{picture("grove")}The Amberwood</a></section>
      <a href="/ascension" class="sky frame"><span>Fernweh</span>Ascension</a>
      <section class="box"><h2>{icon("scroll")}Maintenance</h2>
        <p>No verified schedule.</p>{link("/news?category=Maintenance", "View notices", "notice")}</section>
    </aside>'''


def layout(path, title, content):
    login = link("/start", "Start Here")
    symbol = "map"
    edition = "The Age of Nostalgia · Game access closed"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Fernweh Realms</title><link rel="stylesheet" href="/style.css">
<link rel="icon" href="/media/medal.webp"></head><body>
<a href="#main" class="skip">Skip to content</a>
<header><div class="bar"><div class="wrap top">
<a href="https://curiaregis.dev" class="curia">{icon("crown")}Curia Regis</a>
<div class="utility"><a href="/armory">{icon("shield")}Armory</a><a href="/support">{icon("help")}Support</a>
<span>{icon(symbol)}{login}</span></div></div></div>
<div class="wrap mast"><a href="/" class="logo"><img src="/media/crest.webp" alt="Fernweh Realms home"></a>
<nav aria-label="Highlights"><a href="/">News</a><a href="/guide">Game Guide</a><a href="/extensions">Extensions</a>
<a href="/media">Media</a><a href="/ascension">Ascension</a></nav></div></header>
<div class="wrap columns"><div class="rail">
<details class="mobile"><summary>{icon("book")}Explore Fernweh</summary>{nav(path)}</details>
<div class="desktop">{nav(path)}</div></div>
<main id="main" tabindex="-1">{content}</main>{sidebar()}</div>
<footer class="wrap"><div class="tail">{icon("compass")}</div>
<a href="https://curiaregis.dev">Curia Regis</a> · <a href="/news">Chronicle</a> · <a href="/engineering">Engineering</a>
 · <a href="/privacy">Privacy</a> · <a href="/legal">Legal</a> · <a href="/support">Support</a>
<p>Fernweh Realms is an independent, noncommercial Curia Regis project. Unaffiliated with Blizzard Entertainment.</p>
<small>{edition}</small></footer></body></html>'''


def home(stories=STORIES):
    banner = f'''<div class="hero frame">{picture("crossing")}
    <div><h1>The Burning Crusade Reimagined</h1>
    <p>Classic gameplay. Modern graphics. A living world.</p></div></div>'''
    articles = ""
    for index, story in enumerate(stories[:5]):
        address = "/news/" + story.slug
        articles += f'''<article>
        <div class="storyhead"><div class="seal s{index}">{icon(["scroll","gear","star","compass","crown"][index])}</div>
        <div><h3>{link(address, story.title)}</h3>{byline(story)}</div></div>
        <div class="excerpt"><a class="thumb" href="{address}">{picture(story.art)}</a>
        <p>{story.lead}</p>{link(address, "Read full story ›", "more")}</div></article>'''
    return (banner + '<div class="paper"><h2 class="section">The Chronicle</h2>' + articles +
            link("/news", "Browse the news archive", "button archive") + '</div>')


def byline(story):
    stamp = date.fromisoformat(story.date).strftime("%d %B %Y")
    return (f'<small><time datetime="{story.date}">{stamp}</time> &nbsp;·&nbsp; '
            + link("/news?category=" + quote(story.category), story.category) + '</small>')


def chronicle(path, query, stories=STORIES):
    if path in ("/news", "/patches"):
        category = query.get("category", "")
        if category and category not in CATEGORIES:
            raise ValueError("Unknown news category.")
        categories = ("Client patches", "Server patches") if path == "/patches" else CATEGORIES
        links = " · ".join(link("/news?category="+quote(c), c) for c in categories)
        rows = [(f"/news/{s.slug}", s.title) for s in stories
                if s.category in categories and (not category or s.category == category)]
        return category or ("Patch Notes" if path == "/patches" else "News Archive"), (
            f'<p>{links}</p>' + (listing(rows) if rows else '<p>No verified entries in this section yet.</p>') +
            link("/news", "All news"))
    for story in stories:
        if path == "/news/" + story.slug:
            return story.title, (byline(story) + f'<p class="lead">{story.lead}</p>' +
                                 picture(story.art, "plate") + f'<p>{story.body}</p>' +
                                 link("/news", "Back to the archive"))
    raise ValueError("Story unavailable.")


def catalogue(path):
    if path == "/achievements":
        return "Achievements", ('<img class="medal" src="/media/medal.webp" alt="Gold fern medal">' +
                                '<p>Sample honours from the Armory. Game awards await play testing.</p>' +
                                ''.join(f'<h2>{a}</h2><p>{d}</p>' for a, d in AWARDS.items()) +
                                link("/extensions/achievements", "About the achievements extension"))
    if path == "/media":
        return "Media Gallery", ('<p>Original concept illustrations. Verified gameplay screenshots will have '
                                 'their own collection once captures are cleared for publication.</p>' +
                                 ''.join(f'<a href="/media/{a}">{picture(a,"plate")}{title}</a>'
                                         for a, (title, _) in ART.items()))
    if path.startswith("/media/") and path[7:] in ART:
        key = path[7:]
        return ART[key][0], picture(key, "plate") + '<p>Concept art · Fernweh Realms</p>' + link("/media", "Gallery")
    for base, title, records in (("/guide", "Game Guide", GUIDE), ("/extensions", "Gameplay Extensions", EXTENSIONS)):
        if path == base:
            intro = ("Seven additions selected for the local development realm. Each page lists the next "
                     "play test." if base == "/extensions" else "A field guide to the 2.4.3 reference experience.")
            return title, f'<p>{intro}</p>' + listing([(base+"/"+key, row[0]) for key, row in records.items()])
        if path.startswith(base + "/") and path.split("/", 2)[2] in records:
            item = records[path.split("/", 2)[2]]
            copy = f'<p class="lead">{item[1]}</p>'
            if base == "/extensions":
                copy += (f'<h2>Client addons</h2><p>Requirements unverified. {item[3]}</p>'
                         '<h2>Development status</h2><dl class="stats"><dt>Installation</dt><dd>Owner reported</dd>'
                         '<dt>Configuration</dt><dd>Unconfirmed</dd><dt>Operational</dt><dd>Unconfirmed</dd>'
                         '<dt>Gameplay verified</dt><dd>Pending</dd></dl>'
                         f'<h2>Next test</h2><p>{item[2]}</p>')
            return item[0], copy + link(base, "Back to " + title)
    raise ValueError("Page unavailable.")


def profile(c):
    kind = "PlayerBot" if c.bot else "Human-controlled"
    character = picture("warden", "avatar") if c.bot else (
        '<img class="avatar mage" src="/media/seer.webp" alt="An elven astronomer holding a glowing star">')
    slots = []
    for i, (slot, item) in enumerate(SLOTS):
        bonus = "Cosmetic" if i in (5, 6) else f"+{12+i} {'Stamina' if i%2 else 'Intellect'}"
        label = f"{slot} · {item} · {bonus}"
        slots.append(f'<button type="button" class="slot t{i%4}" aria-label="{label}" '
                     f'popovertarget="item{i}">{icon(["shield","star","crown","globe","gear","book"][i%6])}'
                     f'<span>{slot}</span></button><div class="tooltip" id="item{i}" popover>'
                     f'<strong>{item}</strong><p>{slot} · {bonus}</p>'
                     f'<button popovertarget="item{i}" popovertargetaction="hide">Close</button></div>')
    stats = [("Health", c.health), ("Mana", c.mana), ("Intellect", c.intellect), ("Stamina", c.stamina),
             ("Talents", c.talent), ("Professions", c.trades), ("Arena rating", c.rating or "Unranked"),
             ("Battleground wins", c.wins), ("Progression", c.progress)]
    rows = ''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in stats)
    return c.name, f'''
    <p class="center">Level {c.level} {c.race} {c.role} · {c.side}<br>{c.guild} · {kind} · Sample profile</p>
    <div class="equipment frame"><div>{''.join(slots[:8])}</div>{character}<div>{''.join(slots[8:16])}</div>
    <div class="hands">{''.join(slots[16:])}</div></div><small>Select a slot for item details.</small>
    <h2>Character sheet</h2><dl class="stats">{rows}</dl>
    <h2>Achievements</h2><p>{", ".join(c.awards)}</p>
    {link("/armory", "Back to the Armory")} &nbsp; {''}'''


PAGES = {
    "/client": ("Client Information", '<p>Reference client · The Burning Crusade 2.4.3, build 8606, enGB. '
                'The development realm is separate. No connection details, downloads or game files are provided.</p>'
                '<p>The <a href="/ascension">Ascension initiative</a> is in planning.</p>'),
    "/ascension": ("Fernweh Ascension", '<div class="ascend">' + picture("spire", "plate") +
                   '<strong>Light over the old world</strong></div><p class="lead">A proposed graphics study. '
                   'Keep the timing and choices of classic play while exploring a different view of the landscape.</p>'
                   '<h2>Rendering studies</h2><p>Evaluate Vulkan, dynamic lighting, modern shadows, water, '
                   'atmospheric effects and vegetation. Compare frame times and high-resolution presentation '
                   'against the reference client on the same route.</p><h2>Controls and compatibility</h2>'
                   '<p>Test readable interface scaling, controller support, Windows and Linux compatibility, '
                   'and each custom gameplay extension. All work is planned. '
                   '<a href="https://github.com/Kelsidavis/WoWee">WoWee</a> is a research reference. '
                   'No client or game assets are distributed here.</p>'),
    "/legal": ("Legal", '<p>Fernweh Realms is an independent noncommercial Curia Regis project. Blizzard '
               'Entertainment has no affiliation with or endorsement of this project. Game names and marks '
               'belong to their respective owners. This portal provides original editorial content and concept '
               'art. It offers no proprietary game files.</p><p>Local fonts under the SIL Open Font License · '
               '<a href="/cormorant-garamond-OFL.txt">Cormorant Garamond</a> · '
               '<a href="/dm-sans-OFL.txt">DM Sans</a></p>'),
}


def paper(title, body):
    return '<div class="paper inside">' + heading(title) + body + '</div>'
