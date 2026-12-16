"""Allowlisted public projections. No game database, network or write client."""
from dataclasses import dataclass
from datetime import datetime, timezone
import re



@dataclass(frozen=True)
class Character:
    name: str
    race: str
    role: str
    side: str
    level: int
    guild: str
    talent: str
    trades: str
    health: int
    mana: int
    intellect: int
    stamina: int
    wins: int
    rating: int | None
    progress: str
    awards: tuple
    bot: bool = False


SEER = Character("Vaelor", "Blood elf", "Mage", "Horde", 70, "The Chartmakers",
                 "Arcane · 40 / 0 / 21", "Tailoring & Enchanting", 6840, 9230, 410, 285,
                 24, 1460, "Karazhan · 4 encounters", ("Star Reader", "Into the Tower"))
WARDEN = Character("Aveline", "Human", "Paladin", "Alliance", 68, "Amber Watch",
                   "Holy · 41 / 18 / 0", "Mining & Jewelcrafting", 8250, 6490, 265, 372,
                   16, None, "Outland · 5 dungeons", ("Keeper of the Ford",), True)
PUBLIC = (SEER, WARDEN)
AWARDS = {"Star Reader": "Discover all three observatories.",
          "Into the Tower": "Complete the first tower encounter.",
          "Keeper of the Ford": "Escort the Amber Watch across the river."}

SLOTS = (("Head", "Crown of Dusk"), ("Neck", "Astral Pendant"), ("Shoulders", "Gilded Mantle"),
         ("Back", "Nightfall Cape"), ("Chest", "Vest of Echoes"), ("Shirt", "Linen Shirt"),
         ("Tabard", "Guild Colours"), ("Wrists", "Braided Cuffs"), ("Hands", "Stargazer’s Grips"),
         ("Waist", "Compass Belt"), ("Legs", "Moonwoven Leggings"), ("Feet", "Traveller’s Boots"),
         ("Finger I", "Signet of Dawn"), ("Finger II", "Signet of Mist"),
         ("Trinket I", "Jade Needle"), ("Trinket II", "Amber Dial"),
         ("Main hand", "Orb of the North"), ("Off hand", "Book of Tides"), ("Ranged / relic", "Skyglass"))



def status(snapshot, now):
    fields = {"online", "humans", "bots", "maintenance", "verified"}
    if (type(snapshot) is not dict or set(snapshot) != fields
            or any(type(snapshot[k]) is not bool for k in ("online", "maintenance"))
            or any(type(snapshot[k]) is not int or not 0 <= snapshot[k] <= 100000
                   for k in ("humans", "bots"))
            or type(snapshot["verified"]) is not int or not 0 <= now - snapshot["verified"] <= 300
            or (not snapshot["online"] and (snapshot["humans"] or snapshot["bots"]))):
        return ("Development", "Unavailable", "Unavailable", "Unknown", "Never")
    stamp = datetime.fromtimestamp(snapshot["verified"], timezone.utc)
    return ("Online" if snapshot["online"] else "Offline", snapshot["humans"], snapshot["bots"],
            "In progress" if snapshot["maintenance"] else "None", stamp.strftime("%d %b %H:%M UTC"))
