# SPDX-License-Identifier: MPL-2.0
from datetime import datetime, timezone
from html import escape as esc
from urllib.parse import quote

from catalog import SLOTS
from views import icon, layout

QUALITY = ("Poor", "Common", "Uncommon", "Rare", "Epic", "Legendary", "Artifact")
GLYPHS = ("crown", "compass", "shield", "star", "shield", "gear", "star", "map", "gear",
          "shield", "compass", "compass", "star", "star", "book", "key", "shield", "gear", "scroll")
ORDER = (0, 1, 2, 14, 4, 3, 18, 8, 9, 5, 6, 7, 10, 11, 12, 13, 15, 16, 17)


def frame(title, body, demo, data=None, stale=False, profile=False):
    if demo:
        note = "Demonstration · fictional characters, items and training trees"
    elif data:
        stamp = datetime.fromtimestamp(data["synced"], timezone.utc).strftime("%d %b %Y · %H:%M:%S UTC")
        note = ("Delayed · " if stale else "") + "Saved state · synced " + stamp
    else:
        note = "Saved realm data unavailable"
    back = '<a href="/armory/">‹ Search</a>' if profile else ""
    content = f'''<div class="ledger"><div class="record">{back}<span>{note}</span></div>
    <div class="paper"><h1 class="section">{esc(title)}</h1>{body}</div></div>'''
    return layout("/armory", title, content).replace("</head>", '<link rel="stylesheet" href="/armory.css"></head>').encode()


def search(data, query, page, demo, stale):
    rows = []
    for k, c in data["profiles"].items():
        if (query and query.casefold() in c["name"].casefold()) or (not query and demo):
            rows.append((c["name"].casefold(), k, c))
    rows.sort()
    start = (page-1)*6
    if start and start >= len(rows):
        raise ValueError("No such page")
    body = f'''<form action="/armory/" method="get" class="lookup">
    <label for="player">Character name</label><div><input id="player" name="q" minlength="2" maxlength="12"
    placeholder="Enter at least two letters" value="{esc(query)}" required autocomplete="off">
    <button>Search</button></div></form>'''
    if demo:
        body += '<p class="hint">Explore a sample profile or try <a href="/armory/?q=Val">Val</a> to search by part of a name.</p>'
    elif not query:
        body += '<p class="hint">Search for a visible character by full or partial name. The Armory shows saved progress, not live activity.</p>'
    if query and not rows:
        body += '<p class="hint">No matching characters. Try another spelling.</p>'
    for _, k, c in rows[start:start+6]:
        guild = ' · ' + esc(c["guild"]) if c["guild"] else ""
        body += f'''<a class="player" href="/armory/{k}/"><span class="crest">{icon("shield")}</span>
        <span><b>{esc(c["name"])}</b><small>Level {int(c["level"])} · {esc(c["race"])} {esc(c["role"])}</small>
        <small>{esc(c["faction"])}{guild}</small></span><span aria-hidden="true">›</span></a>'''
    if len(rows)>6:
        base = "/armory/?q="+quote(query)+"&amp;page="
        prev = f'<a href="{base}{page-1}">‹ Previous</a>' if page>1 else ""
        nxt = f'<a href="{base}{page+1}">Next ›</a>' if start+6 < len(rows) and page<20 else ""
        body += f'<nav class="pages">{prev} Page {page} {nxt}</nav>'
    return frame("Character Armory", body, demo, data, stale)


def art(key, glyph, media):
    if key and key in media:
        return f'<img alt="" src="/armory/icons/{esc(key)}.webp">'
    return icon(glyph)


def tip(key, name, content, quality=""):
    return (f'<div class="tooltip inspect {quality}" popover id="{key}"><strong>{esc(name)}</strong>'
            f'{content}<button popovertarget="{key}" popovertargetaction="hide">Close</button></div>')


def gear(c, media, demo, key):
    cells = []
    for i in ORDER:
        item = c["gear"].get(str(i))
        slot = SLOTS[i]
        if not item:
            cells.append(f'<div class="slot vacant"><i>—</i><span>{slot} · Empty</span></div>')
            continue
        title = item["name"]
        q = item["quality"]
        grade = QUALITY[q] if isinstance(q, int) and 0 <= q < len(QUALITY) else "Unrated"
        glyph = art(item["icon"], GLYPHS[i], media)
        button = (f'<button class="slot q{int(q)}" popovertarget="i{i}" aria-label="{slot} · {esc(title)}">'
                  f'<i>{glyph}</i><span>{slot}</span></button>')
        lines = f'<p>{grade} · {slot}</p>'
        if not demo and item["icon"] not in media:
            lines += '<p class="hint">Fernweh slot symbol · item art unavailable</p>'
        lines += ''.join(f'<p>{esc(s)}</p>' for s in item["lines"])
        cells.append(button + tip(f"i{i}", title, lines, f"q{int(q)}"))
    portrait = "portrait-"+key
    if demo:
        illustration = "seer" if c["role"] == "Mage" else "warden"
        face = f'<img alt="Sample illustration" src="/media/{illustration}.webp">'
    elif portrait in media:
        face = f'<img alt="Character portrait" src="/armory/icons/{portrait}.webp">'
    else:
        face = f'<div class="unknown">{icon("shield")}<br>Portrait unavailable</div>'
    return (f'<div class="equipment frame"><div>{"".join(cells[:8])}</div><div class="portrait">{face}</div>'
            f'<div>{"".join(cells[8:16])}</div><div class="hands">{"".join(cells[16:])}</div></div>')


def talents(c, trees, media):
    sections = []
    summary = ""
    for b, build in enumerate(c["builds"]):
        ranks = build["ranks"]
        parts = []
        totals = [sum(ranks.get(str(n["id"]), 0) for n in tree["nodes"]) for tree in trees]
        for t, tree in enumerate(trees):
            count = totals[t]
            nodes = []
            loc = {}
            for n in tree["nodes"]:
                loc[n["row"],n["col"]] = n
            for row in range(1 + max(x[0] for x in loc)):
                for col in range(4):
                    n = loc.get((row,col))
                    if n is None:
                        nodes.append('<span></span>')
                        continue
                    rank = ranks.get(str(n["id"]), 0)
                    spell = n["ranks"][max(0,rank-1)]
                    title = spell["name"]
                    points = f'{int(rank)}/{len(n["ranks"])}'
                    key = f't{b}-{int(n["id"])}'
                    state = "learned" if rank else "unlearned"
                    glyph = art(spell["icon"], ("compass","star","shield","gear")[col], media)
                    needs = "".join(f'<p>Requires {esc(x)}</p>' for x in n["needs"])
                    description = spell["text"] or "Description unavailable"
                    label = "Current rank" if rank else "Rank 1 preview"
                    content = f'<p>{state.title()} · {points}</p><p>{label} · {esc(description)}</p>{needs}'
                    nodes.append(f'<div><button class="slot talent {state}" popovertarget="{key}" '
                                 f'aria-label="{esc(title)} · {points}"><i>{glyph}</i><b>{points}</b>'
                                 f'<span>{esc(title)}</span></button>{tip(key,title,content)}</div>')
            parts.append(f'<details class="branch" {"open" if t==totals.index(max(totals)) else ""}>'
                         f'<summary>{esc(tree["name"])} <b>{count} point{"" if count==1 else "s"}</b></summary>'
                         f'<div class="nodes">{"".join(nodes)}</div></details>')
        allocation = " / ".join(str(x) for x in totals)
        if not b:
            dominant = trees[totals.index(max(totals))]["name"] if totals.count(max(totals))==1 else ""
            summary = (esc(dominant)+" · " if dominant else "")+allocation
        sections.append(f'<h3>{esc(build["label"])} · {allocation}</h3>{"".join(parts)}')
    return summary, "".join(sections)


def profile(data, key, media, demo, stale):
    c = data["profiles"][key]
    summary, branches = talents(c, data["trees"][c["role"]], media)
    about = " · ".join(esc(x) for x in (c["gender"], c["faction"], c["guild"]) if x)
    if c.get("rank"):
        about += " · " + esc(c["rank"])
    if c.get("bot"):
        about += ' <span class="bot">PlayerBot</span>'
    labels = {"maxhealth":"Max health", "maxpower1":"Max mana", "attackPower":"Attack power", "spellPower":"Spell power"}
    stats = "".join(f'<dt>{esc(labels.get(k,k.title()))}</dt>'
                    f'<dd>{int(v)}</dd>' for k,v in c["stats"].items())
    pvp = ""
    if c.get("pvp") or c.get("arena"):
        labels = dict(totalHonorPoints="Honor points",arenaPoints="Arena points",totalKills="Lifetime honorable kills",
                      todayKills="Today's kills",yesterdayKills="Yesterday's kills")
        items = "".join(f"<dt>{labels[k]}</dt><dd>{v}</dd>" for k,v in c["pvp"].items())
        arena = dict(personal_rating="Personal rating",rating="Team rating",played_season="Season games",wons_season="Season wins")
        for size,results in sorted(c["arena"].items()):
            items += "".join(f"<dt>{size}v{size} · {arena[k]}</dt><dd>{v}</dd>" for k,v in results.items())
        pvp = f'<h2>Honor &amp; arena</h2><dl class="metrics">{items}</dl>'
    policy = '<p class="hint"><a href="/privacy/#armory-policy">Public listing and removal</a></p>' if data["version"]==2 else ""
    body = f'''<div class="identity">Level {int(c["level"])} {esc(c["race"])} {esc(c["role"])}<br>{about}
    <div class="spec">{summary}</div></div><nav class="jump"><a href="#kit">Equipment</a>
    <a href="#stats">Statistics</a><a href="#talents">Talents</a></nav>
    <div id="kit">{gear(c, media, demo, key)}</div><p class="hint">Select a slot to inspect the item.</p>
    <h2 id="stats">Character sheet</h2><dl class="metrics"><dt>Saved health</dt><dd>{int(c["health"])}</dd>{stats}</dl>
    <small>Additional statistics may be saved separately at logout.</small>{pvp}{policy}
    <h2 id="talents">Talents</h2><p class="hint">Gold marks learned talents. Select a talent for its rank and requirements.</p>
    {branches}<p class="hint"><a href="/armory/">Return to search</a></p>'''
    return frame(c["name"], body, demo, data, stale, True)
