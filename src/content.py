"""Editorial catalogue. Plain text only. Slugs identify local pages."""
from dataclasses import dataclass

ART = {
    "crossing": ("The Astral Crossing", "Torchbearers approach a bronze astrolabe above a broken bridge."),
    "grove": ("The Amberwood", "A turquoise stream winds through golden trees and a ruined arch."),
    "warden": ("Keeper of the Compass", "A silver-haired wayfinder in blue armour holds a golden compass."),
    "spire": ("The Skyward Citadel", "A white citadel rises through pink clouds beneath an aurora."),
}

# Title, introduction, specific test objective, addon question
EXTENSIONS = {
    "playerbots": ("PlayerBots", "Call on computer-controlled adventurers when a five-person party "
                   "is a few friends short. The familiar tank, healer and damage roles stay intact, "
                   "but some party members make decisions in software.",
                   "Run a low-level dungeon with one human leader. Check follow distance, recovery "
                   "after a wipe and whether companions yield loot.", "Test party commands without addons first."),
    "auction-house": ("Auction House Bot", "An automated trader could stock common materials and buy "
                      "some listings. A small realm can then sustain crafting between play sessions. "
                      "In the original economy, players supplied those goods.",
                      "Measure prices and stock with the trader off and on. Set safeguards against runaway supply.",
                      "Check the standard auction window before recommending an addon."),
    "achievements": ("Achievements", "A journal of small victories gives explorers goals beyond gear. "
                     "A shared achievement interface belongs to a later era, so this extension needs "
                     "its own way to celebrate a first clear or a long journey.",
                     "Verify one award, repeat the same event and check that it is recorded only once.",
                     "A custom journal may need a client addon. No package has been approved."),
    "dual-spec": ("Dual Specialization", "Keep a second set of talents for another role. A healer "
                  "could switch to a questing build without rebuilding every branch at a trainer, "
                  "a change from the usual single active configuration.",
                  "Check action bars, costs, combat restrictions and persistence after reconnecting.",
                  "Check whether switching works through a trainer or needs an addon."),
    "transmog": ("Transmogrification", "Keep the look of an old favourite while wearing an upgrade. "
                 "The original equipment model ties appearance to the item. Here the design keeps "
                 "combat attributes separate from the cosmetic choice.",
                 "Compare attributes, inspect views and restrictions before and after a cosmetic change.",
                 "Test other players’ views with a clean client before deciding on addon support."),
    "dummies": ("Training Dummies", "A stationary practice target lets a group rehearse a rotation "
                "in town instead of finding a suitable enemy in the wild. It is a rehearsal aid, "
                "not a source of loot or experience.",
                "Check resistances, combat exit, pet behaviour and the absence of rewards.",
                "Test the basic target with the standard combat log. A meter would be optional research."),
    "barber": ("Barber Shop", "Revisit hair and facial options after character creation. The aim is "
               "to keep a character’s identity and progress while opening up choices normally made "
               "only at the start of a Burning Crusade journey.",
               "Verify supported combinations per race, cancellation, price and persistence.",
               "Confirm which choices the existing models can show and whether a custom menu is needed."),
}

# A topic may later acquire structured records and a dedicated renderer behind the same slug.
GUIDE = {
    "races": ("Races", "Alliance travellers can choose human, dwarf, night elf, gnome or draenei. "
              "The Horde gathers orcs, trolls, tauren, undead and blood elves. Pick a starting region "
              "you’d like to explore and check that your class is available."),
    "classes": ("Classes", "Warriors and rogues fight at close quarters. Hunters travel with pets. "
                "Mages and warlocks bring different schools of ranged magic. Priests, druids, paladins "
                "and shamans can each choose a path into healing. Ask your group which roles are missing."),
    "talents": ("Talent trees", "Spend points across three branches as you level. For example, a mage "
                "can lean into Frost for control, Fire for damage or Arcane for resource management. "
                "Plan around your next useful talent before splitting points. A calculator is planned."),
    "professions": ("Professions", "Two primary professions can work together. Herbalism supplies "
                    "Alchemy and Mining can feed Jewelcrafting. Keep some low-level materials on hand "
                    "for recipes you haven’t learnt yet. A searchable recipe book is planned."),
    "equipment": ("Equipment", "Compare an upgrade with the item in the same slot. Look at sockets, "
                  "set bonuses and useful attributes together. Try the Armory’s sample equipment to "
                  "see an item breakdown. A full item index awaits authorised data."),
    "consumables": ("Consumables", "Pack food for your role, drinks for mana users and a few emergency "
                    "potions. Check active effects before replacing a long-lived buff with a short one."),
    "quests": ("Quests", "Group nearby objectives into a loop. Read the last paragraph again before "
               "leaving a hub. An escort or group encounter may be easier to finish with companions. "
               "A searchable quest log is planned."),
    "dungeons": ("Dungeons", "For a first five-player outing, nominate a tank to set the pace, a healer "
                 "to call for breaks and three damage dealers. Agree on one focus mark and one control "
                 "mark. Watch patrols before pulling the next group."),
    "heroics": ("Heroic dungeons", "Heroic versions make familiar halls less forgiving. Check that every "
                "member has the appropriate access before travelling. Review interrupt assignments "
                "and carry a spare crowd-control option."),
    "raids": ("Raids", "A ten-player trip to Karazhan is a chance to practise group assignments. "
              "Arrange tank coverage and healing teams, check the entrance requirements together "
              "and agree on a stopping time. Encounter chapters will follow verified runs."),
    "battlegrounds": ("Battlegrounds", "Play the objective. In a flag match, a defender who reports "
                      "incoming opponents can save the carrier a long detour. In a resource match, "
                      "guarding a quiet position can matter more than chasing a skirmish."),
    "arenas": ("Arenas", "Small teams play around line of sight and cooldowns. Decide who calls "
               "a switch, practise a defensive reset and keep a clear path back to your healer. "
               "There are no live standings here."),
    "reputation": ("Reputation", "Read the quartermaster’s offers before spending a stack of turn-ins. "
                   "Dungeon visits and quests can advance the same standing at different stages."),
    "mounts": ("Mounts", "Budget for riding training as well as the mount itself. While saving for "
               "flight, collect ground routes through the passes and learn where the flight masters wait."),
    "mechanics": ("Gameplay mechanics", "Threat determines who draws an enemy’s attention. Let the "
                  "tank establish a lead, then watch how healing and area damage affect nearby groups. "
                  "Use terrain to bring distant enemies together."),
    "auction": ("Auction house", "Compare the unit price as well as the price of a full stack. "
                "Allow for the deposit when listing a slow seller. A future browser will require "
                "a reviewed, delayed market export. No orders can be placed here."),
}

CATEGORIES = ("Realm news", "Development", "Server patches", "Client patches", "Maintenance",
              "Engineering", "Game guides", "Screenshots", "Project updates", "Seasonal events")


@dataclass(frozen=True)
class Story:
    slug: str
    title: str
    category: str
    art: str
    lead: str
    body: str
    date: str = "2026-12-15"

    def __post_init__(self):
        if self.category not in CATEGORIES or self.art not in ART:
            raise ValueError("Unknown Chronicle category or illustration")


STORIES = [
    Story("founding", "Welcome to Fernweh Realms", "Realm news", "warden",
          "There was a time when an evening’s adventure began long before the login screen. "
          "You checked the realm news, studied a friend’s armour and wondered what lay beyond the next pass.",
          "That little ritual is why we built this portal. Fernweh is a small, noncommercial world for family "
          "and friends, set in the age of The Burning Crusade. Our first milestone is a place to keep our "
          "maps, discoveries and engineering notes together. The gates to the game remain closed here."),
    Story("companions", "Seven additions to a familiar world", "Development", "grove",
          "What happens to a five-player dungeon when only two people are free on a Sunday afternoon? "
          "PlayerBots are the first of seven experiments in making a small realm feel inhabited.",
          "An auction trader could keep materials in circulation. Achievements and dual specialization "
          "offer goals and flexibility. Transmogrification, practice dummies and the barber shop round "
          "out the list. We will check each change in play before calling it ready."),
    Story("ascension", "First light over Ascension", "Project updates", "spire",
          "Picture the same road through the mountains at dawn, with a long shadow moving across the "
          "valley. Could a new renderer change that view while leaving the journey intact?",
          "Fernweh Ascension is our proposed client study. We want to compare the same route on two "
          "systems and record frame times, readability and changes in atmosphere. The illustration "
          "beside this entry is a concept for that study."),
    Story("workshop", "Inside the development realm", "Engineering", "crossing",
          'Fernweh is exploring a customised CMaNGOS TBC realm. Our reference for gameplay is The Burning Crusade 2.4.3, build 8606, in English.',
          'The sample Armory lets readers inspect a character before any live integration. Our next task is to test each proposed extension against familiar journeys and encounters.'),
    Story("curia", "Why Curia Regis keeps a Chronicle", "Project updates", "grove",
          "A new player remembers the night a group got lost. A maintainer remembers which change "
          "finally made the door open. Both stories belong in the same archive.",
          "Fernweh is part of Chapter II of Curia Regis, The Renaissance. The Chronicle will preserve "
          "the reason for each change alongside its result, so a future keeper can decide what to keep."),
    Story("preservation", "Keeping the long road home", "Game guides", "crossing",
          "Try walking a new route with the map closed. A broken tower or a bend in the river becomes "
          "a landmark, and soon you can show somebody else the way.",
          "That is our test for a modern convenience. Does it help friends spend time together, or does it "
          "remove the reason to learn the road? We want to preserve the choices, timing and sense of "
          "place that made the original journey memorable."),
    Story("portal", "Portal notes · The first edition", "Development", "warden",
          'The first public edition of Fernweh brings together the Chronicle, a field guide and two illustrated character sheets.',
          'Walk through the Amberwood in the gallery, compare the equipment carried by Vaelor and Aveline, or read about the changes we want to try. The portal is open for reading. Game access and account registration remain closed.'),
]
