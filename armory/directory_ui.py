# SPDX-License-Identifier: MPL-2.0
"""Directory filters shared by the demonstration and the public edition."""
from html import escape as esc
import re
from urllib.parse import parse_qs, urlencode
from catalog import CLASSES, RACES
from ui import frame, icon

OPTIONS={"class":("Class",sorted(CLASSES.values())), "race":("Race",sorted(RACES.values())),
         "faction":("Faction",["Alliance","Horde"])}
NOTICE = """<section id="armory-policy"><h2>Public Armory</h2>
<p>Characters from level 1 to 70 appear automatically after a save, whether online or offline.
PlayerBots are included. Profiles show saved equipment, active talents, guild and rank,
available character statistics and PvP results. Names and profile links are searchable
and shareable. Changes normally appear after the next successful synchronization.</p>
<p>Deleted characters leave the directory on refresh. A rename keeps the same link.
For removal, open an in-game support ticket from your character. Start the message with
“Armory privacy” and the character name. Never send a password. The operator will verify
ownership privately. Removal cannot recall copies already made by other visitors.</p></section>"""


def parameters(raw):
    if len(raw)>768 or re.search(r"%(?![0-9A-Fa-f]{2})",raw):
        raise ValueError
    pairs=parse_qs(raw,keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=8)
    if set(pairs)-{"q","guild","class","race","min","max","faction","page"} or any(len(v)!=1 for v in pairs.values()):
        raise ValueError
    filters={k:v[0].strip() for k,v in pairs.items() if v[0].strip()}
    for k,(_,options) in OPTIONS.items():
        if k in filters and filters[k] not in options:
            raise ValueError
    q=filters.get("q","")
    guild=filters.get("guild","")
    if q and (not 2<=len(q)<=12 or not q.isalpha()):
        raise ValueError
    if len(guild)>48 or any(not (x.isalnum() or x in " ’'-") for x in guild):
        raise ValueError
    page=filters.pop("page","1")
    if not re.fullmatch("[1-9][0-9]{0,6}",page):
        raise ValueError
    lo,hi=filters.get("min","1"),filters.get("max","70")
    if not all(re.fullmatch("[1-9][0-9]?",n) for n in (lo,hi)) or not 1<=int(lo)<=int(hi)<=70:
        raise ValueError
    return filters,int(page),int(lo),int(hi)


def directory(data,raw,demo,stale):
    filters,page,lo,hi=parameters(raw)
    q,guild=filters.get("q",""),filters.get("guild","")
    needle,group=q.casefold(),guild.casefold()
    rows=[]
    for k,c in data["profiles"].items():
        if (lo<=c["level"]<=hi and needle in c["name"].casefold()
                and group in (c["guild"] or "").casefold()
                and c["role"]==filters.get("class",c["role"])
                and c["race"]==filters.get("race",c["race"])
                and c["faction"]==filters.get("faction",c["faction"])):
            rows.append((c["name"].casefold(),k,c))
    rows.sort()
    count=len(rows)
    pages=max(1,(count+5)//6)
    if page>pages:
        raise ValueError
    controls=""
    for field,(title,choices) in OPTIONS.items():
        options="".join(f'<option{" selected" if filters.get(field)==x else ""}>{esc(x)}</option>' for x in choices)
        controls+=f'<label>{title}<select name="{field}"><option value="">All</option>{options}</select></label>'
    for key,title,placeholder in (("min","Min level",1),("max","Max level",70)):
        controls+=f'<label>{title}<input name="{key}" type="number" min="1" max="70" placeholder="{placeholder}" value="{filters.get(key,"")}"></label>'
    controls+=f'<label>Guild<input name="guild" value="{esc(guild)}" maxlength="48" placeholder="Any guild"></label>'
    body=f'''<form class="lookup" action="/armory/" method="get">
    <label for="player">Character name</label><div><input id="player" name="q" value="{esc(q)}"
    placeholder="All characters or part of a name" minlength="2" maxlength="12">
    <button>Search</button></div><div class="filters">{controls}</div></form>
    <div class="summaryline"><strong>{count} {"character" if count==1 else "characters"}</strong>
    <a href="/armory/">Clear filters</a></div>'''
    if not demo:
        body+='<p class="hint">Saved profiles · <a href="/privacy/#armory-policy">Public listing and removal</a></p>'
    if not count:
        body+='<p class="hint">No matching characters.</p>'
    for _,key,c in rows[(page-1)*6:page*6]:
        clan=" · "+esc(c["guild"]) if c["guild"] else ""
        badge='<small class="bot">PlayerBot</small>' if c.get("bot") else ""
        body+=f'''<a class="player" href="/armory/{key}/"><span class="crest">{icon("shield")}</span>
        <span><b>{esc(c["name"])}</b>{badge}<small>Level {c["level"]} · {esc(c["race"])} {esc(c["role"])}</small>
        <small>{esc(c["faction"])}{clan}</small></span><span aria-hidden="true">›</span></a>'''
    if pages>1:
        def link(n,text):
            url=esc(urlencode(dict(filters,page=n)))
            return f'<a href="/armory/?{url}">{text}</a>' if 1<=n<=pages else ""
        body+=f'<nav class="pages">{link(page-1,"‹ Previous")} Page {page} of {pages} {link(page+1,"Next ›")}</nav>'
    return frame("Character Armory",body,demo,data,stale)
