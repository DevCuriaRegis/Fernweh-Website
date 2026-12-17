# SPDX-License-Identifier: MPL-2.0
"""Invented miniature trees, equipment and characters. No client data."""

NAMES = ("Vaelor", "Aveline", "Valea", "Valen", "Valora", "Valeri", "Valis", "Valwyn", "Tavon", "Oriana")
ITEMS = ("Starwatch Circlet", "Frostlight Pendant", "Mantle of Dusk", "Linen Shirt", "Starwatch Robe",
         "Sash of Echoes", "Nightfall Leggings", "Boots of Mist", "Bindings of Dawn", "Frostweave Gloves",
         "Ring of the Ford", "Seal of Night", "Pocket Compass", "Bronze Sundial", "Skyward Cloak",
         "Starwright’s Wand", "Keeper’s Tome", "Crystal Rod", "Chartmakers’ Tabard")


def sample():
    data = dict(version=1, profiles={}, trees={})
    for role, labels in [("Mage", ("Starlight", "Embers", "Winter")),
                         ("Paladin", ("Daybreak", "Vigil", "Valor"))]:
        trees = []
        for j, label in enumerate(labels):
            nodes = []
            for i, suffix in enumerate(("Focus", "Ward", "Echo", "Beacon", "Mastery")):
                ranks = [dict(name=f"{label} {suffix}", icon="", text=f"Illustrative effect · {a+1} marks of {label}.")
                         for a in range(5 if i < 2 else 1)]
                nodes.append(dict(id=j*10+i, row=i//2, col=1+i%2, ranks=ranks,
                                  needs=[f"{i//2*5} points in {label}"] if i>=2 else []))
            trees.append(dict(name=label, nodes=nodes))
        data["trees"][role] = trees
    for index, name in enumerate(NAMES):
        novice = index == 2
        mage = index%2 == 0
        gear = {}
        if not novice:
            for slot, title in enumerate(ITEMS):
                lines = ["+14 Intellect", "+9 Stamina", "Requires level 65"]
                if slot == 0:
                    lines += ["85 Armor", "Red socket · Dawn Ruby · +6 Intellect", "Enchant · Keen Mind",
                              "Set · Starwatch Regalia", "Equip · Restores 4 mana every 5 seconds."]
                gear[str(slot)] = dict(name=title, lines=lines, quality=(3, 2, 4)[slot%3], icon="")
        builds = [dict(label="Build 1 · active", ranks={} if novice else {"0":5, "1":5, "2":1, "20":3})]
        if index == 0:
            builds.append(dict(label="Build 2 · stored", ranks={"10":5, "11":4}))
        data["profiles"][name.lower()] = dict(name=name, role="Mage" if mage else "Paladin",
            race="Blood Elf" if mage else "Human", faction="Horde" if mage else "Alliance",
            level=1 if novice else 70, guild=None if novice else "The Chartmakers",
            gender="Male" if mage else "Female", health=42 if novice else 6840,
            stats={} if novice else dict(stamina=285, intellect=410, maxhealth=6900),
            gear=gear, builds=builds)
    return data
