import realm_config
"""The races of Azeroth, build 8606. Shared compatibility from playercreateinfo."""
from pathlib import Path
from html import escape
import json,re
from sheet import RACE
import classbook as cb
ROOT=Path(__file__).parent
BASE='/guide/races/'
DATA=cb.RACES
CSS=(ROOT/'racebook.css').read_bytes()
SCRIPT=(ROOT/'racebook.js').read_text()
INTRO={
'Alliance':'From the marble quays of Stormwind to the crystal halls of the Exodar, the Alliance holds together through old oaths and new acts of hospitality. Follow the Deeprun Tram and you will find two peoples sharing one mountain. Cross the sea and the watchfires belong to much older guardians.',
'Horde':'The road to Orgrimmar passes a troll fishing village, a tauren caravan and the bones of old wars. Survival brought these travellers together. Across the sea, the Forsaken and the blood elves have joined the Horde with unfinished business of their own.'}
# Homeland, first steps, seat, leadership, speech, mount, stable, history,
# first route, allies/reputation, group play and player combat.
GUIDES={
'human':(
'Kingdom of Stormwind, Elwynn Forest','Northshire Valley','Stormwind City','King Anduin Wrynn, with Highlord Bolvar Fordragon as regent','Common','Horses','Eastvale Logging Camp, eastern Elwynn Forest',
'The first thing you hear in Northshire is the abbey bell. Farther down the road, the hammer blows of Goldshire carry the same rhythm. Stormwind was rebuilt after the First War, and its masons, farmers and knights remember very different versions of what that victory cost.',
'Answer the marshal’s call at the abbey. The vineyard introduces the Defias before the road opens into Goldshire. Follow the thread west to learn why a kingdom with such high walls struggles to protect its farms.',
'Build standing with Stormwind through Elwynn and Westfall. The Deeprun Tram in the Dwarven District links the capital to Ironforge and the workshops of its closest allies.',
'Diplomacy pays off on long Outland reputation grinds. A sword or mace gives a warrior or rogue expertise, while Spirit helps priests who build their equipment around regeneration.',
'Use Perception before crossing a narrow bridge or approaching a defended flag. It improves detection for a short window, so turning toward a likely rogue approach matters.'),
'dwarf':(
'Khaz Modan, Dun Morogh','Coldridge Valley','Ironforge','King Magni Bronzebeard','Common and Dwarven','Rams','Amberstill Ranch, east of Kharanos',
'Smoke from the Great Forge rises through a city cut into the mountain. The Bronzebeards keep clan histories in stone and metal. The Explorers’ League carries that habit into distant ruins, hunting for traces of the Titans and the beginnings of dwarven life.',
'Clear the passes around Anvilmar and cross the tunnel to Kharanos. Frostmane trolls and the troggs in the hills reward a cautious pull. Ironforge lies up the steep road to the north.',
'Ironforge shares its mountain with the exiles of Gnomeregan. Dun Morogh and Loch Modan offer work for the city, while expeditions farther east bring you into Wildhammer country.',
'Stoneform can clear a dangerous bleed without asking the healer for help. Hunters gain a small critical advantage with guns, but compare weapon damage before passing up a better bow.',
'Save Stoneform for stacked poisons or bleeds. A rogue can clean up before Vanish, and a priest can use the brief immunity to cast under pressure.'),
'night-elf':(
'Northern Kalimdor and Teldrassil','Shadowglen','Darnassus','High Priestess Tyrande Whisperwind and Archdruid Fandral Staghelm','Common and Darnassian','Nightsabers','The Cenarion Enclave in Darnassus',
'The kaldorei once measured time in millennia. After the defence of Mount Hyjal cost them their immortality, a new World Tree rose off the coast of Darkshore. Beneath its canopy, Elune’s priestesses and the druids disagree about what a second chance should look like.',
'Begin beneath Aldrassil. Carry the moonwell vessels through Dolanaar and watch for signs of corruption in the tree itself. The portal in Darnassus leads down to the ships at Rut’theran Village.',
'Darnassus standing grows through Teldrassil and Darkshore. The Sentinels defend Ashenvale against the Warsong lumber camps, while the Cenarion Circle links night elf and tauren druids.',
'Quickness adds dodge for a bear tank. Shadowmeld lets a stationary hunter wait out a patrol before a pull. Your pet remains visible unless separately concealed.',
'Choose a quiet spot and meld before combat to guard a flag. Rogues and prowling druids also benefit from the passive stealth improvement. Moving breaks the stationary concealment.'),
'gnome':(
'Gnomeregan, Dun Morogh','Coldridge Valley','Tinker Town in Ironforge','High Tinker Gelbin Mekkatorque','Common and Gnomish','Mechanostriders','Steelgrill’s Depot, near Kharanos',
'The workshop lights in Tinker Town burn long after the Great Forge falls quiet. Troggs and a disastrous attempt to drive them out left Gnomeregan irradiated. Its survivors bring their blueprints to Ironforge, where an invention is often named for the problem it nearly solved.',
'Share the valley road with dwarf recruits. Visit the depot outside Kharanos and look west toward the gates of Gnomeregan. Return later with a party to explore the fallen city.',
'The Gnomeregan Exiles retain a distinct reputation despite their refuge in Ironforge. Seek their engineers and recovery expeditions when you want to earn their trust.',
'Expansive Mind gives mages and warlocks more intellect. Engineering Specialization helps reach demanding skill thresholds earlier, although you still need the profession and its recipes.',
'Escape Artist frees you from roots and slows. Warriors can save Intercept until after the escape, and casters can step behind cover. It does not clear a stun.'),
'draenei':(
'Argus by origin, Draenor in exile','Ammen Vale on Azuremyst Isle','The Exodar','Prophet Velen','Common and Draenei','Elekks','The elekk pens outside the Exodar',
'The draenei carry the memory of Argus in a ship of fractured crystal. Velen’s people followed the naaru through centuries of flight from the Legion. When the Exodar came down among the islands of Kalimdor, healers and artificers had to save their neighbours as well as their own.',
'Search the wreckage for survivors, then travel to Azure Watch. The trail of damaged crystals continues to Bloodmyst Isle, where the red waters reveal how far the crash has touched the land.',
'Exodar quests trace the first meetings with the night elves. In Outland, the Aldor preserve another strand of draenei tradition. Their allegiance in Shattrath competes with that of the Scryers.',
'Check your class before planning party hit. Warriors, paladins and hunters offer Heroic Presence. Priests, mages and shamans bring Inspiring Presence. Stay within 30 yards of the allies relying on you.',
'Gift of the Naaru costs no mana but takes time to cast. Start it behind cover before the next exchange. A warrior can carry that healing forward into a charge.'),
'orc':(
'Draenor, now settled in Durotar','Valley of Trials','Orgrimmar','Warchief Thrall','Orcish','Wolves','The Valley of Honor in Orgrimmar',
'The red earth of Durotar bears the name of Thrall’s father. The orcs who built their new capital here had survived demonic bondage and the internment camps. Clan memory lives on in shamanic rites, in the names of weapons and in the stories told around the fire.',
'The Valley of Trials tests your footing against boars, scorpids and the Burning Blade. Leave by the northern pass for Sen’jin Village and Razor Hill before crossing the river into the Barrens.',
'Orgrimmar quests bind you to the Darkspear and the tauren. In Nagrand, the Mag’har offer a separate reputation and a glimpse of orcish life beyond the blood curse.',
'Command improves hunter and warlock pet damage. Time Blood Fury for an uninterrupted attack window. Its healing penalty can be dangerous to a tank or during heavy raid damage.',
'Hardiness gives a chance to resist stuns. Plan your escape as if the stun will land. A shaman can combine Blood Fury with melee and spell pressure, but should warn a partner before doing so.'),
'undead':(
'The fallen kingdom of Lordaeron','Deathknell in Tirisfal Glades','Undercity','Lady Sylvanas Windrunner','Orcish and Gutterspeak','Skeletal horses','Brill in Tirisfal Glades',
'The crypt door opens onto a country you may remember from another life. Freed from the Lich King’s grasp, the Forsaken built a city under the throne of Lordaeron. Apothecaries, dark rangers and ordinary tradesfolk share a fierce determination to keep their regained will.',
'Leave the shadow of the church at Deathknell and follow the road to Brill. The Scarlet Crusade and the Scourge press from different directions. Descend by lift through the ruined capital to find the trade quarter.',
'Serve Undercity in Tirisfal and Silverpine. Sylvanas has close ties to Quel’Thalas, and the Orb of Translocation above Undercity connects the ruins to Silvermoon.',
'Cannibalize after a fight with humanoids or undead to save supplies. Underwater Breathing makes long submerged objectives easier. Priests can recover health while attacking through Devouring Plague.',
'Will of the Forsaken works against fear, sleep and charm. You can break an existing effect or anticipate one. Save another answer for stuns and physical incapacitation.'),
'tauren':(
'Mulgore, central Kalimdor','Camp Narache on Red Cloud Mesa','Thunder Bluff','High Chieftain Cairne Bloodhoof','Orcish and Taurahe','Kodos','Bloodhoof Village in Mulgore',
'The shu’halo once followed the herds across open plains, moving camp as the seasons turned. The mesas of Thunder Bluff now gather several tribes in one place. The great hunt, the rites of passage and offerings to the Earth Mother keep the old journeys alive.',
'Complete the rites around Camp Narache before descending to Bloodhoof Village. Watch for quillboar camps and Venture Company excavations. The lifts beneath Thunder Bluff lead up to the city’s bridges.',
'Thunder Bluff remembers the orcs who helped Cairne against the centaur. A druid later meets the Cenarion Circle in Moonglade, where faction lines matter less than the health of the wilds.',
'Endurance increases total health, making it particularly useful for warriors and bear druids. Cultivation helps a herbalist reach the next gathering threshold.',
'War Stomp has a short cast. Begin it before the enemy moves away. A shaman can follow the stun with a quick heal, and a druid can shift out of form to set up Cyclone.'),
'troll':(
'The Darkspear Isles, now the coast of Durotar','Valley of Trials','Sen’jin Village and the Valley of Spirits in Orgrimmar','Vol’jin, chief of the Darkspear','Orcish and Troll','Raptors','Sen’jin Village in southern Durotar',
'The Darkspear remember the islands they lost and the sea passage that made allies of Thrall’s orcs. A second exile drove them from the Echo Isles when Zalazane turned his magic against the tribe. Drums, masks and offerings to the loa keep their identity alive on the mainland.',
'Train alongside orcs in the Valley of Trials, then take the road south to Sen’jin Village. Look across the shallows to the Echo Isles. The fight there is a struggle for the tribe’s own home.',
'Work for the Darkspear Trolls around Sen’jin and the wider Horde settlements. The Revantusk in the Hinterlands are another friendly troll community with a different history.',
'Bow Specialization suits a hunter with a strong bow. Beast Slaying helps on long hunting routes. Berserking rewards a clear window of attacking or casting, even at full health.',
'A wounded troll can gain more speed from Berserking. Use the opening for a fast heal or a burst of attacks instead of deliberately taking damage. Rogues and warriors must leave resources for the activation.'),
'blood-elf':(
'Quel’Thalas in northern Lordaeron','Sunstrider Isle in Eversong Woods','Silvermoon City','Regent Lord Lor’themar Theron governs Silvermoon','Orcish and Thalassian','Hawkstriders','The stables outside Silvermoon near the Shepherd’s Gate',
'The sin’dorei took their name in remembrance of those lost when the Scourge broke through Quel’Thalas. Silvermoon’s gilded avenues stand beside a scar that no mason has closed. Magisters, Farstriders and Blood Knights offer different answers to the question of how their people will endure.',
'Master Mana Tap on Sunstrider Isle. Travel through Falconwing Square toward Fairbreeze Village, then trace the Dead Scar south into the Ghostlands. The ruined half of Silvermoon is a warning against wandering too far alone.',
'Eversong rewards Silvermoon City standing. Tranquillien has its own reputation in the Ghostlands, where Forsaken aid matters. In Outland, the Scryers have broken with Prince Kael’thas.',
'Build Mana Tap charges on enemies with mana. Arcane Torrent silences nearby foes and converts the charges into mana or, for rogues, energy. A paladin tank can gather enemy casters by silencing them together.',
'Close the gap before using the short-range silence. A rogue can recover energy during a finishing sequence. A priest can use the pause to escape or cast a heal.')}

def faction(side):
    flag=2 if side=='Alliance' else 1
    return f'<img alt="" src="/armory/_icons/inv_bannerpvp_0{flag}.png">'

def portrait(r,female=False):
    return f'<i aria-hidden="true" class="rbFace rb{RACE[r["id"]]+16*int(female)}"></i>'

def classes(r):
    return ' · '.join(f'<a href="{cb.BASE}{k}/">{cb.DATA[k]["name"]}</a>' for k in r['classes'])

def matrix():
    out='''<section id="lineage" hidden><h2>Choose your path</h2>
    <p>Choose a race or class first. Crossed choices are unavailable. Select again to clear a choice.</p>
    <div class="rbControls"><button data-side="">Both</button><button data-side="Alliance">Alliance</button><button data-side="Horde">Horde</button><button id="clearRace">Reset</button></div>
    <div class="rbGrid" role="group" aria-label="Races">'''
    for k,r in DATA.items():
        out+=f'''<button data-race="{k}" data-faction="{r['side']}" data-jobs="{' '.join(r['classes'])}">{portrait(r)}{r['name']}</button>'''
    out+='</div><div class="rbGrid rbJobs" role="group" aria-label="Classes">'
    for k,c in cb.DATA.items():out+=f'<button data-class="{k}">{cb.badge(k)}{c["name"]}</button>'
    return out+'</div><output aria-live="polite"></output><div class="rbDest"></div></section>'

def index():
    out=matrix()
    for side in INTRO:
        out+=f'<section class="rbFaction {side}"><h2 id="{side.lower()}">{faction(side)}The {side}</h2><p class="lead">{INTRO[side]}</p>'
        for k,r in DATA.items():
            if r['side']!=side:continue
            dest=BASE+k+'/'
            out+=f'''<article class="rbRow"><a href="{dest}" class="rbPair" aria-label="{r['name']}">{portrait(r)}{portrait(r,True)}</a>
            <div><h3><a href="{dest}">{r['name']} ›</a></h3><small>{GUIDES[k][1]}</small><div>{classes(r)}</div></div></article>'''
        out+='</section>'
    return out

def spells(rows):
    out='<div class="rbSpells">'
    for n,item in enumerate(rows):
        uid=('racial' if 'classes' in item else 'priest')+str(n)
        name=escape(item['name'])
        group=', '.join(cb.DATA[k]['name'] for k in item.get('classes',[]))
        label=group or item['meta'].split(' · ')[0]
        out+=f'''<button type="button" popovertarget="{uid}">{cb.icon(item['icon'])}<span>{name}<small>{label}</small></span></button>
        <div class="cbTip" popover id="{uid}"><strong>{name}</strong><small>{group+' · ' if group else ''}{escape(item['meta'])}</small>{escape(item['effect'])}<button popovertarget="{uid}" popovertargetaction="hide">Close</button></div>'''
    return out+'</div>'

def guide(k):
    r=DATA[k];side=r['side']
    land,start,capital,leader,language,mount,stable,lore,first,rep,pve,pvp=GUIDES[k]
    out=f'<section class="rbFaction {side}"><nav class="rbKin" aria-label="{side} races">'
    for slug,race in DATA.items():
        if race['side']==side:
            active=' aria-current="page"' if k==slug else ''
            out+=f'<a href="{BASE}{slug}/"{active}>{portrait(race)}{race["name"]}</a>'
    out+=f'''</nav><div class="rbHero">{portrait(r)}<div>{faction(side)}<strong>{side}</strong></div>{portrait(r,True)}</div>
    <p class="lead">{lore}</p><dl class="cbFacts">'''
    for label,value in [('Homeland',land),('Start',start),('Seat',capital),('Leadership',leader),('Languages',language),('Classes',classes(r))]:
        out+=f'<dt>{label}</dt><dd>{value}</dd>'
    out+=f'''</dl><h2>First journeys</h2><p>{first}</p><p>{rep}</p>
    {spells(r['traits']) if r['traits'] else ''}'''
    if r['priest']:
        out+='<h3>Priest traditions</h3><p>These two spells belong to priests of this race. Values show the first learned version, before equipment bonuses.</p>'+spells(r['priest'])
    out+=f'''<h2>In the field</h2><p><strong>Adventuring · </strong>{pve}</p><p><strong>Player combat · </strong>{pvp}</p>
    <h2>{mount}</h2><p><strong>{stable}.</strong> Visit the local mount vendor after learning Apprentice Riding, available from level 30 in patch 2.4.3. Faster ground mounts require Journeyman Riding at 60.</p>
    <p>For another allied people’s standard mounts, earn Exalted standing with their home faction. Riding restrictions still apply. Only gnomes and dwarves ride mechanostriders, and tauren cannot ride skeletal horses in this era.</p>
    <div class="cbLinks"><a href="{BASE}#{side.lower()}">‹ The {side}</a><a href="{BASE}#lineage">Compare classes</a></div></section>'''
    return out

def pages(template):
    result={}
    for k in ['',*DATA]:
        title=DATA[k]['name'] if k else 'Races of Azeroth'
        path=BASE+k+'/' if k else BASE
        page=template.replace('<title>Races ·','<title>'+title+' ·').replace('href="'+realm_config.ORIGIN+'/guide/races/"','href="'+realm_config.ORIGIN+path+'"')
        page=page.replace('</head>','<link rel="stylesheet" href="/armory/_classes.css?v=1"><link rel="stylesheet" href="/armory/_races.css?v=1"></head>')
        head=f'<h1 class="section">{title}</h1><div class="cbBook rbBook"><div class="cbEra">The Burning Crusade · 2.4.3 · 8606</div>'
        if k:
            page=re.sub(r'<h1 class="section">Races</h1>.*?(?=<a class="" href="/guide/">)',lambda _:head+guide(k)+'</div>',page,flags=re.S)
        else:
            page=page.replace('<h1 class="section">Races</h1>',head).replace('<a class="" href="/guide/">',index()+'</div><a class="" href="/guide/">').replace('</body>','<script>'+SCRIPT+'</script></body>')
        result[path]=page
    return result
