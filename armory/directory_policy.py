# SPDX-License-Identifier: MPL-2.0
"""Public snapshot schema and immediate, operator-controlled suppression."""
import re
from catalog import CLASSES, RACES
from snapshot import Cache, exclusions, secret


def require(ok):
    if not ok:
        raise ValueError("Invalid public projection")


def number(n):
    return type(n) is int and 0 <= n < 2**32


def label(value, limit=128):
    return type(value) is str and len(value)<=limit and all(c.isprintable() or c in "\n\r\t" for c in value)


def icon(value):
    return type(value) is str and re.fullmatch("[a-z0-9_-]{0,96}",value)


def validate(data):
    require(set(data["trees"]) <= set(CLASSES.values()))
    for trees in data["trees"].values():
        require(len(trees)==3)
        ids=set()
        for t in trees:
            require(set(t)=={"name","nodes"} and label(t["name"]) and t["nodes"])
            cells=set()
            for n in t["nodes"]:
                require(set(n)=={"id","row","col","needs","ranks"} and number(n["id"]) and n["id"] not in ids)
                ids.add(n["id"])
                require(number(n["row"]) and n["row"]<=8 and number(n["col"]) and n["col"]<=3)
                cell=(n["row"],n["col"])
                require(cell not in cells)
                cells.add(cell)
                require(type(n["needs"]) is list and all(label(x,512) for x in n["needs"]))
                require(1<=len(n["ranks"])<=5)
                for spell in n["ranks"]:
                    require(set(spell)=={"icon","name","text"} and label(spell["name"])
                            and icon(spell["icon"]) and label(spell["text"],8192))
    for c in data["profiles"].values():
        require(number(c["level"]) and 1<=c["level"]<=70 and number(c["health"]))
        require(type(c["bot"]) is bool and c["gender"] in ("Male","Female",None))
        require(c["race"] in RACES.values() and c["faction"] in ("Alliance","Horde"))
        require(c["role"] in CLASSES.values() and type(c["name"]) is str and 2<=len(c["name"])<=12)
        require(all(c[f] is None or label(c[f]) for f in ("guild","rank")))
        require(set(c["pvp"]) <= {"totalHonorPoints","arenaPoints","totalKills","todayKills","yesterdayKills"})
        require(all(number(v) for block in (c["stats"],c["pvp"]) for v in block.values()))
        require(set(c["arena"]) <= {"2","3","5"})
        for values in c["arena"].values():
            require(set(values) <= {"personal_rating","rating","played_season","wons_season"}
                    and all(number(v) for v in values.values()))
        require(len(c["builds"])==1 and c["builds"][0]["label"]=="Saved active build")
        for item in c["gear"].values():
            require(label(item["name"],255) and icon(item["icon"]) and number(item["quality"]))
            require(type(item["lines"]) is list and all(label(line,16384) for line in item["lines"]))


class Directory:
    def __init__(self, folder):
        self.folder=folder
        if any((folder/f).exists() for f in ("realm.toml","reader.secret","directory.secret","identity.hex","armory.snapshot")):
            raise ValueError("Separate web-only directory required")
        self.cache=Cache(folder/"directory.snapshot",secret(folder/"public.hex"),version=2)

    def get(self, now):
        try:
            data, delayed=self.cache.get(now)
            blocked=exclusions(self.folder/"excluded.txt")
            floor=int((self.folder/"minimum.txt").read_text("ascii").strip())
            if not data or floor<0 or data["synced"]<floor:
                return None, True
            if blocked:
                data=dict(data,profiles={k:p for k,p in data["profiles"].items() if k not in blocked})
            return data, delayed
        except (OSError, ValueError, KeyError, TypeError):
            return None,True
