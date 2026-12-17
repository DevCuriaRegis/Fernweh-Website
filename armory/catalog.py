# SPDX-License-Identifier: MPL-2.0
"""Local TBC 8606 metadata. Never ship the backing tables."""
import re
import struct
from expressions import describe, references
from pathlib import Path

CLASSES = {1: "Warrior", 2: "Paladin", 3: "Hunter", 4: "Rogue", 5: "Priest",
           7: "Shaman", 8: "Mage", 9: "Warlock", 11: "Druid"}
RACES = {1: "Human", 2: "Orc", 3: "Dwarf", 4: "Night Elf", 5: "Undead",
         6: "Tauren", 7: "Gnome", 8: "Troll", 10: "Blood Elf", 11: "Draenei"}
SLOTS = ("Head", "Neck", "Shoulders", "Shirt", "Chest", "Waist", "Legs", "Feet",
         "Wrists", "Hands", "Ring I", "Ring II", "Trinket I", "Trinket II",
         "Back", "Main hand", "Off hand", "Ranged / relic", "Tabard")


class Table:
    def __init__(self, folder, name, width):
        data = (Path(folder) / (name + ".dbc")).read_bytes()
        magic, count, fields, stride, strings = struct.unpack_from("<4s4I", data)
        end = 20 + count * stride
        if (magic != b"WDBC" or fields != width or stride != width * 4
                or end + strings != len(data)):
            raise ValueError("Unexpected TBC layout for " + name)
        self.text = data[end:]
        self.rows = {r[0]: r for r in struct.iter_unpack(f"<{width}I", data[20:end])}
        if len(self.rows) != count:
            raise ValueError("Duplicate DBC key")

    def label(self, key, col):
        if key not in self.rows:
            return ""
        offset = self.rows[key][col]
        stop = self.text.index(b"\0", offset)
        return self.text[offset:stop].decode("utf-8")


def icon_key(path):
    stem = path.replace("\\", "/").split("/")[-1].strip().lower()
    stem = re.sub(r"\.(blp|tga)$", "", stem).replace(" _", "_")
    return stem if re.fullmatch("[a-z0-9_-]{1,96}", stem) else ""


def allocate(trees, spells):
    """Player::HasSpell ignores the action-bar active flag. Count highest rank only."""
    return {str(n["id"]): rank for tree in trees for n in tree["nodes"]
            for rank, spell in enumerate(n["spells"], 1) if spell in spells}


class Catalog:
    def __init__(self, folder):
        self.spells = Table(folder, "Spell", 216)
        self.duration = Table(folder, "SpellDuration", 4)
        self.radius = Table(folder, "SpellRadius", 4)
        self.distance = Table(folder, "SpellRange", 38)
        self.icons = Table(folder, "SpellIcon", 2)
        self.display = Table(folder, "ItemDisplayInfo", 25)
        self.enchants = Table(folder, "SpellItemEnchantment", 34)
        self.sets = Table(folder, "ItemSet", 53)
        tabs = Table(folder, "TalentTab", 23)
        talents = Table(folder, "Talent", 21)
        self.tabs = {}
        for cls in CLASSES:
            ordered = sorted((r for r in tabs.rows.values() if r[20] & (1 << (cls-1))),
                             key=lambda r: r[21])
            if [r[21] for r in ordered] != [0, 1, 2]:
                raise ValueError("Expected three ordered TBC trees")
            self.tabs[cls] = []
            for tab in ordered:
                nodes = []
                for r in talents.rows.values():
                    if r[1] != tab[0]:
                        continue
                    ranks = [s for s in r[4:9] if s]
                    if not ranks or any(s not in self.spells.rows for s in ranks):
                        raise ValueError("Missing talent rank definition")
                    nodes.append(dict(id=r[0], row=r[2], col=r[3], spells=ranks,
                                      requires=r[13], minimum=r[16]+1, required_spell=r[20]))
                nodes.sort(key=lambda n: (n["row"], n["col"]))
                self.tabs[cls].append(dict(name=tabs.label(tab[0], 1), nodes=nodes))
        if len(tabs.rows) != 27 or len(talents.rows) != 579:
            raise ValueError("Check the extracted 2.4.3 talent tables")

    def references(self, ids):
        return {ref for key in ids for ref in references(self.spells.label(key, 161))}

    def spell(self, key, world):
        row = world.get(key, {})
        local = self.spells.rows.get(key)
        title = row.get("SpellName") or self.spells.label(key, 127) or f"Spell {key}"
        icon = row.get("SpellIconID", local[124] if local else 0)
        description = self.spells.label(key, 161)
        description = describe(description, key, world, self)
        return dict(name=title, icon=icon_key(self.icons.label(icon, 1)), text=description)

    def trees(self, cls, world):
        names = {n["id"]: self.spell(n["spells"][0], world)["name"]
                 for t in self.tabs[cls] for n in t["nodes"]}
        result = []
        for tree in self.tabs[cls]:
            nodes = []
            for n in tree["nodes"]:
                needs = []
                if n["row"]:
                    needs.append(f'{n["row"] * 5} points in {tree["name"]}')
                if n["requires"]:
                    needs.append(f'{names[n["requires"]]} rank {n["minimum"]}')
                if n["required_spell"]:
                    needs.append(self.spell(n["required_spell"], world)["name"])
                nodes.append(dict(id=n["id"], row=n["row"], col=n["col"], needs=needs,
                                  ranks=[self.spell(s, world) for s in n["spells"]]))
            result.append(dict(name=tree["name"], nodes=nodes))
        return result
