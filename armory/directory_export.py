# SPDX-License-Identifier: MPL-2.0
"""Public reader. No private roster, account fields or direct character tables."""
import argparse
import hashlib
import hmac
import os
from pathlib import Path
import sys
import time
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import CLASSES, RACES, Catalog, allocate
from reader import ITEM, SPELL, STAT_FIELDS, enchant_ids, inspect_item
from snapshot import publish, secret, exclusions

DIRECTORY = "fernweh_directory"
READER = "fw_directory"
MEMBER = ("guid,name,race,class,gender,level,health,guild_name,guild_rank,bot,"
          "totalHonorPoints,arenaPoints,totalKills,todayKills,yesterdayKills")
PVP = ("totalHonorPoints","arenaPoints","totalKills","todayKills","yesterdayKills")


def public_id(identity, guid):
    if type(guid) is not int or guid <= 0:
        raise ValueError("Invalid character key")
    return hmac.new(identity, b"fernweh/character/v2/"+str(guid).encode(), hashlib.sha256).hexdigest()[:32]


def project(cursor, cat, identity, blocked, started):
    def read(statement, args=()):
        cursor.execute(statement, args)
        return cursor.fetchall()

    def definitions(table, fields, column, ids):
        ordered = sorted(ids - {0})
        result = {}
        for offset in range(0, len(ordered), 400):
            batch = ordered[offset:offset+400]
            marks = ",".join(["%s"] * len(batch))
            query = f"SELECT {fields} FROM tbcmangos.{table} WHERE {column} IN ({marks})"
            result.update((r[column],r) for r in read(query,batch))
        return result

    # Do not silently publish an empty directory if the policy is disabled.
    if len(read("SELECT ready FROM policy_ready WHERE ready=1")) != 1:
        raise ValueError("Visibility policy inactive")
    people, by_guid, gear, skills, classes = {}, {}, {}, {}, set()
    for c in read(f"SELECT {MEMBER} FROM members ORDER BY name,guid"):
        g = c["guid"]
        key = public_id(identity, g)
        if key in blocked:
            continue
        if g in by_guid or key in people or c["bot"] not in (0,1):
            raise ValueError("Ambiguous character")
        cls, race = c["class"], c["race"]
        classes.add(cls)
        p = dict(name=c["name"], level=c["level"], race=RACES[race], role=CLASSES[cls],
                 faction="Alliance" if race in (1,3,4,7,11) else "Horde",
                 gender={0:"Male",1:"Female"}.get(c["gender"]), guild=c["guild_name"],
                 rank=c["guild_rank"] if c["guild_name"] else None, bot=bool(c["bot"]),
                 health=c["health"], pvp={f:c[f] for f in PVP if c[f] is not None},
                 arena={}, gear={}, stats={}, builds=[])
        people[key] = by_guid[g] = p
        gear[g], skills[g] = {}, set()
    for row in read("SELECT guid,spell FROM learned"):
        if row["guid"] in skills:
            skills[row["guid"]].add(row["spell"])
    for row in read(f"SELECT guid,{STAT_FIELDS} FROM saved_stats"):
        if row["guid"] in by_guid:
            by_guid[row["guid"]]["stats"] = {f:row[f] for f in STAT_FIELDS.split(",") if row[f] is not None}
    for row in read("SELECT guid,bracket,personal_rating,rating,played_season,wons_season FROM arena"):
        if row["guid"] in by_guid:
            arena = by_guid[row["guid"]]["arena"]
            bracket = str(row["bracket"])
            if bracket in arena:
                raise ValueError("Duplicate bracket")
            arena[bracket] = {f:row[f] for f in ("personal_rating","rating","played_season","wons_season")
                              if row[f] is not None}
    item_ids = set()
    for row in read("SELECT guid,slot,item_template,itemEntry,enchantments,randomPropertyId FROM equipped"):
        g, slot = row["guid"], str(row["slot"])
        if g not in gear:
            continue
        if (slot in gear[g] or not 0 <= row["slot"] <= 18 or not row["itemEntry"]
                or row["itemEntry"] != row["item_template"]):
            raise ValueError("Invalid equipment link")
        row["ench"] = enchant_ids(row["enchantments"])
        gear[g][slot] = row
        item_ids.add(row["itemEntry"])
        for enchant in row["ench"][2:5]:
            if enchant in cat.enchants.rows:
                item_ids.add(cat.enchants.rows[enchant][32])
    items = definitions("item_template",ITEM,"entry",item_ids)
    spell_ids = {s for cls in classes for t in cat.tabs[cls] for n in t["nodes"] for s in n["spells"]}
    spell_ids.update(item[f"spellid_{i}"] for item in items.values() for i in range(1,6))
    spell_ids.update(cat.references(spell_ids))
    spells = definitions("spell_template",SPELL,"Id",spell_ids)
    tabs = {CLASSES[c]:cat.tabs[c] for c in classes}
    for g, p in by_guid.items():
        p["builds"].append(dict(label="Saved active build",ranks=allocate(tabs[p["role"]],skills[g])))
        p["gear"] = {slot:inspect_item(row,items,spells,cat) for slot,row in gear[g].items()}
    return dict(version=2,synced=started,profiles=people,
                trees={CLASSES[cls]:cat.trees(cls,spells) for cls in classes})


def cycle(folder, settings):
    import pymysql
    if (folder/"realm.toml").exists() or (folder/"reader.secret").exists():
        raise ValueError("Private test directory forbidden")
    signing, identity = secret(folder/"public.hex"), secret(folder/"identity.hex")
    if signing == identity:
        raise ValueError("Use independent keys")
    blocked = exclusions(folder/"excluded.txt")
    password = (folder/"directory.secret").read_text("utf-8").rstrip("\r\n")
    if not password:
        raise ValueError("Empty password")
    cat = Catalog(folder/settings["dbc"])
    with pymysql.connect(host="127.0.0.1", port=settings["port"], user=READER, password=password,
                         database=DIRECTORY, charset="utf8mb4", local_infile=False,
                         cursorclass=pymysql.cursors.DictCursor,connect_timeout=4,
                         read_timeout=20,write_timeout=5) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT CURRENT_USER() AS principal,CURRENT_ROLE() AS inherited")
            auth = cursor.fetchone()
            if auth["principal"] != READER+"@127.0.0.1" or auth["inherited"] is not None:
                raise ValueError("Unexpected account")
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            started = int(time.time())
            cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            data = project(cursor,cat,identity,blocked,started)
    if time.time()-started >= 120 or blocked != exclusions(folder/"excluded.txt"):
        raise ValueError("Expired or changed policy")
    data["synced"] = int(time.time())
    publish(folder/"directory.snapshot",data,signing,version=2)


def schedule(job, interval, once=False, clock=time.monotonic, sleep=time.sleep):
    if type(interval) is not int or not 15 <= interval <= 120:
        raise ValueError("Choose 15 to 120 seconds")
    while True:
        start = clock()
        try:
            job()
            print("Directory refreshed.",flush=True)
        except Exception as exc:
            print("Refresh failed ("+type(exc).__name__+").",file=sys.stderr,flush=True)
            if once:
                return 1
        if once:
            return 0
        sleep(max(1,interval-(clock()-start)))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("--watch",action="store_true")
    args = parser.parse_args()
    folder = args.config.resolve().parent
    if folder.is_relative_to(Path(__file__).resolve().parents[1]):
        sys.exit("Private configuration must be outside Git")
    settings = tomllib.loads(args.config.read_text("utf-8"))
    if set(settings) - {"port","dbc","interval"} or not {"port","dbc"} <= set(settings):
        sys.exit("Unexpected directory configuration")
    sys.exit(schedule(lambda:cycle(folder,settings),settings.get("interval",60),not args.watch))
