# SPDX-License-Identifier: MPL-2.0
"""Print a reviewable column list. Never connects to a database or issues grants."""
from pathlib import Path
import sys
import tomllib
import re

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader import ITEM, SPELL, STAT_FIELDS


def columns(config):
    tables = {
        "characters": "guid,name,race,class,gender,level,health,deleteDate",
        "character_spell": "guid,spell,disabled",
        "character_inventory": "guid,bag,slot,item,item_template",
        "item_instance": "guid,owner_guid,itemEntry,enchantments,randomPropertyId",
    }
    if any(r.get("consent") is True and r.get("guild") is True for r in config.get("roster", [])):
        tables.update(guild_member="guid,guildid", guild="guildid,name")
    if config.get("playerbots", True):
        tables["ai_playerbot_random_bots"] = "bot,owner,event,value"
    if config.get("dualspec", False):
        tables["custom_dualspec_talent"] = "guid,spell,spec"
        tables["custom_dualspec_characters"] = "guid,spec_count,active_spec"
    if config.get("stats", False):
        tables["character_stats"] = "guid," + STAT_FIELDS
    for name, fields in tables.items():
        yield config["characters"], name, fields
    yield config["world"], "item_template", ITEM
    yield config["world"], "spell_template", SPELL


if __name__ == "__main__":
    cfg = tomllib.loads(Path(sys.argv[1]).read_text("utf-8"))
    for schema, table, fields in columns(cfg):
        if not re.fullmatch("[A-Za-z0-9_]{1,64}",schema):
            sys.exit("Invalid schema")
        print(f"{schema}.{table} SELECT ({fields})")
