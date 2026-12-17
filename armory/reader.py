# SPDX-License-Identifier: MPL-2.0
"""Database adapter. This module is never required on the web host."""
import re
import time
from catalog import CLASSES, RACES, allocate, icon_key

STATS = {0: "Mana", 1: "Health", 3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina"}
STATS.update(enumerate(("Defense", "Dodge", "Parry", "Block", "Melee hit", "Ranged hit",
                        "Spell hit", "Melee crit", "Ranged crit", "Spell crit", "Melee hit taken",
                        "Ranged hit taken", "Spell hit taken", "Melee crit taken", "Ranged crit taken",
                        "Spell crit taken", "Melee haste", "Ranged haste", "Spell haste", "Hit",
                        "Critical strike", "Hit taken", "Crit taken", "Resilience", "Haste", "Expertise"), 12))
SCHOOLS = ("Physical", "Holy", "Fire", "Nature", "Frost", "Shadow", "Arcane")
SOCKET = {1: "Meta", 2: "Red", 4: "Yellow", 8: "Blue"}
TRIGGER = {0: "Use", 1: "Equip", 2: "On hit", 4: "Soulstone", 5: "On store", 6: "Learn"}
ITEM = ("entry,name,displayid,Quality,RequiredLevel,armor,block,delay,description,itemset,"
        "holy_res,fire_res,nature_res,frost_res,shadow_res,arcane_res,socketBonus")
ITEM += "".join(f",stat_type{i},stat_value{i}" for i in range(1, 11))
ITEM += "".join(f",dmg_min{i},dmg_max{i},dmg_type{i},spellid_{i},spelltrigger_{i}" for i in range(1, 6))
ITEM += "".join(f",socketColor_{i}" for i in range(1, 4))
SPELL = "Id,SpellName,SpellIconID" + "".join(
    f",EffectBaseDice{i},EffectBasePoints{i},EffectDieSides{i},EffectRealPointsPerLevel{i}" for i in range(1, 4))
SPELL += ",DurationIndex,ProcChance,ProcCharges,StackAmount,RangeIndex,MaxAffectedTargets" + "".join(
    f",EffectAmplitude{i},EffectRadiusIndex{i},EffectChainTarget{i},EffectMiscValue{i},EffectPointsPerComboPoint{i}"
    f",EffectApplyAuraName{i}"
    for i in range(1, 4))
STAT_FIELDS = "maxhealth,maxpower1,strength,agility,stamina,intellect,spirit,armor,attackPower,spellPower"


def enchant_ids(text):
    values = [int(x) for x in text.split()]
    if not values:
        return [0] * 11
    if len(values) != 33 or min(values) < 0:
        raise ValueError("Invalid enchantment data")
    return values[::3]


def inspect_item(row, db, spells, catalog):
    item = db[row["itemEntry"]]
    lines = []
    if item["armor"]:
        lines.append(f'{item["armor"]} Armor')
    if item["block"]:
        lines.append(f'{item["block"]} Block')
    for i in range(1, 6):
        if item[f"dmg_max{i}"]:
            school = SCHOOLS[item[f"dmg_type{i}"]]
            lines.append(f'{item[f"dmg_min{i}"]:g}–{item[f"dmg_max{i}"]:g} {school} damage')
    if item["delay"]:
        lines.append(f'Speed {item["delay"]/1000:.2f}')
    for i in range(1, 11):
        k, v = item[f"stat_type{i}"], item[f"stat_value{i}"]
        if v:
            label = STATS.get(k, f"Attribute {k}") + (" rating" if k >= 12 else "")
            lines.append(f"{v:+} {label}")
    for s in SCHOOLS[1:]:
        amount = item[s.lower()+"_res"]
        if amount:
            lines.append(f"{amount:+} {s} resistance")
    for i, key in enumerate(row["ench"]):
        text = catalog.enchants.label(key, 13) or (f"Enchantment {key}" if key else "")
        if 2 <= i <= 4:
            color = item[f"socketColor_{i-1}"]
            if color or key:
                gem = catalog.enchants.rows[key][32] if key in catalog.enchants.rows else 0
                name = db.get(gem, {}).get("name", "")
                desc = " · ".join(x for x in (name, text) if x) or "Empty"
                lines.append(f'{SOCKET.get(color, "Other")} socket · {desc}')
        elif key:
            label = {0: "Enchant", 1: "Temporary", 5: "Socket bonus"}.get(i, "Property")
            lines.append(f"{label} · {text}")
    if item["socketBonus"] and not row["ench"][5]:
        lines.append("Socket bonus inactive · " + (catalog.enchants.label(item["socketBonus"], 13) or "Unknown"))
    if item["itemset"]:
        lines.append("Set · " + (catalog.sets.label(item["itemset"], 1) or str(item["itemset"])))
    if item["RequiredLevel"]:
        lines.append(f'Requires level {item["RequiredLevel"]}')
    for i in range(1, 6):
        key = item[f"spellid_{i}"]
        if key:
            effect = catalog.spell(key, spells)
            trigger = TRIGGER.get(item[f"spelltrigger_{i}"], "Effect")
            lines.append(f'{trigger} · {effect["name"]} {effect["text"]}'.strip())
    if row["randomPropertyId"]:
        lines.append("Random property · base values shown without scaling")
    if item["description"]:
        lines.append(item["description"])
    return dict(name=item["name"], quality=item["Quality"], lines=lines,
                icon=icon_key(catalog.display.label(item["displayid"], 5)))


def project(cursor, catalog, config):
    for option in ("stats", "dualspec", "playerbots", "include_bot", "include_test"):
        if option in config and type(config[option]) is not bool:
            raise ValueError("Expected a boolean policy option")
    world = config["world"]
    if not re.fullmatch("[A-Za-z0-9_]{1,64}", world):
        raise ValueError("Invalid schema")
    def rows(query, values):
        cursor.execute(query, values)
        return cursor.fetchall()

    def lookup(table, fields, column, ids):
        result = {}
        keys = sorted(ids - {0})
        for offset in range(0, len(keys), 400):
            batch = keys[offset:offset+400]
            marks = ",".join(["%s"] * len(batch))
            query = f"SELECT {fields} FROM `{world}`.{table} WHERE {column} IN ({marks})"
            result.update((r[column], r) for r in rows(query, batch))
        return result

    start = int(time.time())
    profiles, equipment, spell_ids, item_ids, classes = {}, {}, set(), set(), set()
    seen, public_keys = set(), set()
    for rule in config.get("roster", []):
        guid, key = rule["guid"], rule["key"]
        if (type(guid) is not int or guid <= 0 or guid in seen or key in public_keys
                or not re.fullmatch("[a-f0-9]{32}", key)):
            raise ValueError("Invalid or duplicate roster identity")
        seen.add(guid)
        public_keys.add(key)
        kind = rule.get("kind")
        if kind not in ("player", "bot", "test") or rule.get("consent") is not True:
            continue
        if kind != "player" and config.get("include_"+kind) is not True:
            continue
        if config.get("playerbots", True) and not config.get("include_bot", False):
            if rows("SELECT 1 FROM ai_playerbot_random_bots WHERE owner=0 AND bot=%s "
                    "AND event='add' AND value>0 LIMIT 1", (guid,)):
                continue
        identity = "SELECT c.name,c.race,c.class,c.gender,c.level,c.health"
        if rule.get("guild") is True:
            identity += (",g.name AS guild FROM characters c LEFT JOIN guild_member m ON m.guid=c.guid "
                         "LEFT JOIN guild g ON g.guildid=m.guildid")
        else:
            identity += " FROM characters c"
        records = rows(identity + " WHERE c.guid=%s AND c.deleteDate IS NULL AND c.name<>''", (guid,))
        if len(records) != 1 or records[0]["name"] != rule["name"]:
            continue
        c = records[0]
        cls, race = c["class"], c["race"]
        if cls not in CLASSES or race not in RACES or not c["name"].isalpha():
            continue
        stats = {}
        if config.get("stats", False):
            data = rows(f"SELECT {STAT_FIELDS} FROM character_stats WHERE guid=%s", (guid,))
            if data:
                stats = data[0]
        trees = catalog.tabs[cls]
        classes.add(cls)
        spell_ids.update(s for t in trees for n in t["nodes"] for s in n["spells"])
        current = {r["spell"] for r in rows("SELECT spell FROM character_spell "
                                            "WHERE guid=%s AND disabled=0", (guid,))}
        builds = [dict(label="Saved build", ranks=allocate(trees, current))]
        if config.get("dualspec", False):
            spec = rows("SELECT spec_count,active_spec FROM custom_dualspec_characters WHERE guid=%s", (guid,))
            if spec:
                active, count = spec[0]["active_spec"], spec[0]["spec_count"]
                if not 0 <= active < count <= 2:
                    raise ValueError("Unsupported build metadata")
                builds[0]["label"] = f"Build {active+1} · active"
                if count == 2:
                    saved = rows("SELECT spell FROM custom_dualspec_talent WHERE guid=%s AND spec=%s",
                                 (guid, 1-active))
                    other = allocate(trees, {r["spell"] for r in saved})
                    if other:
                        builds.append(dict(label=f"Build {2-active} · stored", ranks=other))
        profiles[key] = dict(name=c["name"], race=RACES[race], role=CLASSES[cls],
                             faction="Alliance" if race in (1, 3, 4, 7, 11) else "Horde",
                             gender={0: "Male", 1: "Female"}.get(c["gender"]), level=c["level"],
                             guild=c["guild"] if rule.get("guild") is True else None,
                             health=c["health"], stats=stats, builds=builds, gear={})
        items = rows("SELECT v.slot,v.item_template,i.itemEntry,i.enchantments,i.randomPropertyId "
                     "FROM character_inventory v LEFT JOIN item_instance i "
                     "ON i.guid=v.item AND i.owner_guid=v.guid WHERE v.guid=%s "
                     "AND v.bag=0 AND v.slot BETWEEN 0 AND 18", (guid,))
        equipment[key] = {}
        for row in items:
            slot = str(row["slot"])
            if slot in equipment[key] or not row["itemEntry"] or row["itemEntry"] != row["item_template"]:
                raise ValueError("Inconsistent equipment references")
            row["ench"] = enchant_ids(row["enchantments"])
            item_ids.add(row["itemEntry"])
            for e in row["ench"][2:5]:
                if e in catalog.enchants.rows:
                    item_ids.add(catalog.enchants.rows[e][32])
            equipment[key][slot] = row
    db = lookup("item_template", ITEM, "entry", item_ids)
    spell_ids.update(r[f"spellid_{i}"] for r in db.values() for i in range(1, 6))
    if spell_ids:
        spell_ids.update(catalog.references(spell_ids))
    spells = lookup("spell_template", SPELL, "Id", spell_ids)
    for key, slots in equipment.items():
        profiles[key]["gear"] = {slot: inspect_item(r, db, spells, catalog) for slot, r in slots.items()}
    return dict(version=1, synced=start, profiles=profiles,
                trees={CLASSES[c]: catalog.trees(c, spells) for c in classes})


def extract(config, password):
    import pymysql
    from catalog import Catalog
    catalog = Catalog(config["dbc"])
    if config["user"].lower() in ("root", "admin") or not password:
        raise ValueError("Dedicated reader required")
    conn = pymysql.connect(host="127.0.0.1", port=config["port"], user=config["user"],
                           password=password, database=config["characters"], charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor, connect_timeout=4,
                           read_timeout=20, write_timeout=5, local_infile=False)
    try:
        with conn.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY")
            result = project(cursor, catalog, config)
            if time.time()-result["synced"] > 120:
                raise TimeoutError("Snapshot exceeded its freshness budget")
            return result
    finally:
        conn.close()
