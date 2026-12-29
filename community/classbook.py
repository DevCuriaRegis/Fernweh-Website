import realm_config
"""Class field guide. Tree order, talent names, rank text and art come from the calculator."""
from html import escape as esc
from pathlib import Path
import json,re
ROOT=Path(__file__).parent
import settings
DATA=settings.metadata('talents',{})
CSS=(ROOT/'classbook.css').read_bytes()
BASE='/guide/classes/'
CALC='/guide/talents/'
# Art, roles, resource, Alliance, Horde, armour, weapons, introduction,
# combat, solo, group play, player combat, quest.
CLASSES={
'warrior':(
'crossing','Tank · Melee damage','Rage',
'Cloth, leather, mail and shields. Train plate at 40.',
'One- and two-handed axes, swords and maces, daggers, fist weapons, staves, polearms, bows, guns, crossbows and thrown weapons. Dual wield at 20.',
'A warrior learns to read a battlefield by sound. A shield rings behind you, a bowstring snaps on the ridge, and you have one heartbeat to decide where the line must hold.',
'Build rage by striking and taking damage. Battle, Defensive and Berserker Stance open different abilities. A stance change can cost stored rage, so plan the next interrupt before spending your last few points.',
'Charge isolated enemies and carry rage into the next safe pull. A good weapon changes your pace dramatically. Bandages and food cover the long gaps between opportunities to recover health.',
'As a tank, face enemies away from the party and keep rage available for Shield Block. As damage, wait for threat before attacking a second target. Battle Shout strengthens nearby physical attackers.',
'Use Hamstring before chasing. Keep Intercept for an escape attempt and switch to a shield for Spell Reflection when you can anticipate a cast. Roots and distance can strand you.',
'At level 30, follow The Islander to Fray Island. The Affray tests you in successive bouts on the way to Berserker Stance.'),
'paladin':(
'spire','Tank · Healer · Melee damage','Mana',
'Cloth, leather, mail and shields. Train plate at 40.',
'One- and two-handed swords, axes and maces, and polearms.',
'On a road thick with Scourge, a single raised hammer can turn a retreat into a rally. Knights of the Silver Hand and the Blood Knights of Silvermoon draw on the Light through very different traditions.',
'Maintain one seal, release it with Judgement and seal again. Auras support nearby party members. Blessings let you tailor protection, regeneration or threat to each ally. Mana spent early on damage may be needed for a rescue.',
'A slow two-hander and a damage seal reward steady pulls. A shield and Consecration can handle packs once your gear and mana allow. Save enough for a heal between swings.',
'Coordinate blessings with other paladins. Cleanse can remove a poison, disease and magic effect together. A protection paladin relies on incoming healing through Spiritual Attunement and can run dry on trivial pulls.',
'Blessing of Freedom breaks a pursuit open. Hammer of Justice buys a healing window. Watch Forbearance before relying on another immunity and beware interrupts on Holy spells.',
'At 20, Alliance paladins can pursue The Test of Righteousness for Verigan’s Fist. Blood Knights have their own weapon quest, The Blood-Tempered Ranseur.'),
'hunter':(
'grove','Ranged physical damage','Mana · Pet focus',
'Cloth and leather. Train mail at 40.',
'Bows, guns, crossbows, thrown weapons, daggers, fist weapons, staves, polearms, one- and two-handed axes and swords. Dual wield at 20.',
'A trail of snapped reeds tells a hunter how many beasts passed and which one limped. The companion at your side already knows which way the wind is blowing.',
'Your shots consume mana and ammunition. Your companion spends focus independently. Let Auto Shot fire between special attacks, keep a clear firing lane and switch aspects as the fight changes.',
'Send the pet first and give Growl time to work. Feed it, train its skills and carry ammunition. If an enemy closes inside bow range, use Wing Clip and move back.',
'Turn Growl off when a party tank holds the target. Lay Freezing Trap away from area damage and use Misdirection to help the tank establish threat. Recall your pet before jumping down a ledge.',
'Flare exposes stealth, while Concussive Shot and traps help maintain range. A pillar can block your next shot even when your pet is still attacking.',
'Taming the Beast begins at level 10 with your local hunter trainer. Complete the follow-up training to learn how to maintain your permanent companion.'),
'rogue':(
'warden','Melee damage','Energy · Combo points',
'Cloth and leather.','Daggers, fist weapons, one-handed swords and maces, bows, guns, crossbows and thrown weapons. Dual wield at 10.',
'A scout outside a fortress sees a locked gate. A rogue sees the guard who carries the key, the length of his patrol and the quiet moment when the torches change hands.',
'Energy returns in ticks. Builders place combo points on your current enemy and finishers spend them. Changing targets can lose the investment. Pool energy before a stun so you can follow it immediately.',
'Use Sap to split a camp. A hard-hitting main hand makes Sinister Strike reliable from the front. Keep Vanish available when a patrol threatens to turn a duel into a crowd.',
'Keep Slice and Dice active on long targets. Kick dangerous casts and use Feint or Vanish to manage threat. Coordinate Expose Armor with the tank because it competes with Sunder Armor.',
'Choose between a long Kidney Shot and a damaging finish. Blind allows a reset, but stray damage breaks it. Bleeds and area attacks can spoil a return to stealth.',
'Alliance rogues can take Klaven’s Tower at 20 as part of poison training. Bring lockpicking skill and study the tower patrol before entering.'),
'priest':(
'spire','Healer · Ranged spell damage','Mana',
'Cloth.','One-handed maces, daggers, staves and wands.',
'At a battlefield chapel, a priest hears prayers from both sides of the door. A word can steady a frightened friend or send terror through the ranks outside.',
'Choose between an absorb, a heal over time and a direct heal according to when damage will land. Time your mana expenditure to leave periods of uninterrupted Spirit regeneration.',
'Shield before a risky pull, apply Shadow Word: Pain and finish with a wand. Spirit Tap rewards landing the killing blow on an experience-bearing foe. Keep Psychic Scream away from crowded camps.',
'Dispel Magic and Cure Disease often save more mana than healing through a debuff. A shield on a rage tank can delay rage from incoming hits. Reserve it for spikes when appropriate.',
'Use the terrain to interrupt enemy sight lines. Psychic Scream can peel attackers, while Mana Burn pressures a healer who stands in the open. Plan around being interrupted in your primary school.',
'The Balance of Light and Shadow is a level-60 priest challenge tied to the Eye of Divinity. Protect the fleeing peasants with careful healing and disease removal.'),
'shaman':(
'crossing','Healer · Melee or ranged damage','Mana',
'Cloth, leather and shields. Train mail at 40.','Daggers, fist weapons, staves, one- and two-handed axes and maces. Enhancement can unlock dual wield.',
'The spirits of a dry valley may answer a shaman with thunder. A moment later the same hands call water from the earth to mend a wounded companion.',
'Place one totem of each element. Replacing a totem changes the benefit immediately. Shocks share a cooldown, so using Frost Shock for a slow can leave Earth Shock unavailable for an interrupt.',
'Open with Lightning Bolt and let an imbued weapon finish the pull. Move beyond a camp before placing another full set of totems. Recall abandoned totems to reclaim some mana.',
'Choose Windfury or a caster benefit for your party. Keep the group in range and coordinate Bloodlust or Heroism. Chain Heal works best when injured allies stand near each other.',
'Grounding Totem can intercept a hostile spell. Purge removes enemy buffs. Totems are vulnerable to quick attacks, so place them behind cover when possible.',
'At 20, Call of Water leads to the water totem. Your route depends on faction. Visit the trainer before embarking on a long journey.'),
'mage':(
'spire','Ranged spell damage','Mana',
'Cloth.','Daggers, one-handed swords, staves and wands.',
'In a tower over the violet dusk, a mage marks three circles in chalk. One is for the flame, one for the frost and one for the portal home.',
'Match the school to the enemy. Conjure water before you leave town, make a mana gem and plan a safe channel for Evocation. Long casts demand a clear line of sight.',
'Start at maximum range. Frost Nova gives you time to step clear and cast again. Practise pulling two enemies before trying to hold a pack inside Blizzard.',
'Agree on a Polymorph target and keep it outside splash damage. Remove Lesser Curse can save the healer a long struggle. Offer water and Arcane Intellect before the first pull.',
'Trade Blink against a stun or gap closer, then use Counterspell when an important heal begins. Burning both escapes at once leaves little protection against the next assault.',
'Magecraft opens a level-50 journey to Archmage Xylem in Azshara. Its later tasks take you into the Sunken Temple.'),
'warlock':(
'warden','Ranged spell damage','Mana · Soul shards',
'Cloth.','Daggers, one-handed swords, staves and wands.',
'A warlock knows every clause of a demon’s bargain. The true work begins when the summoning circle fades and the creature must obey beyond its edge.',
'Life Tap turns health into mana. Drain Soul supplies shards from eligible enemies as they die. Choose one curse per target and a demon whose abilities suit the encounter.',
'Let a Voidwalker engage while your damage spells take hold. Fear gives breathing room but may send a target into another pack. Leave bag space for shards and carry a Healthstone.',
'Assign curses before the pull. Provide Healthstones, prepare a Soulstone and summon late arrivals with two helpers. Use Life Tap when the healer has room to spare.',
'A Felhunter can interrupt or dispel. A Succubus can disable a second enemy. Separate Fear targets from heavy damage and protect yourself from melee pressure before tapping.',
'Look for The Binding during demon training. The level-10 chain teaches you to subdue a Voidwalker before summoning it as a companion.'),
'druid':(
'grove','Tank · Healer · Melee or ranged damage','Mana · Bear rage · Cat energy',
'Cloth and leather.','Daggers, fist weapons, staves and one- or two-handed maces. Feral forms use their own attack speeds.',
'From the boughs of Teldrassil to the open plains of Mulgore, druids carry the same wild oath. Claws, antlers and leaves are different answers to a single call.',
'Bear Form generates rage. Cat Form uses energy and target-bound combo points. Leaving a form to heal and shifting back costs mana, so reserve enough for both actions.',
'Bear handles dangerous packs. Cat can prowl past enemies and open from behind. Heal between fights while your mana allows, and use Travel Form for short journeys outdoors.',
'Carry a separate set of gear for each role. Rebirth can restore a fallen ally in combat and requires a reagent. Coordinate Innervate with the healer before a long fight.',
'Shifting clears many movement impairments. Use Cyclone to separate opponents, remembering that the target also becomes immune to friendly healing and your damage.',
'At 10, Heeding the Call takes you toward Moonglade. Body and Heart completes the trial for Bear Form.')}

# One field note per ordered TalentTab. The named talent and the final talent
# on each page pull their rank text and icon from the shared catalog.
SPECS={
'warrior':[
('Melee pressure','Mortal Strike','Time a heavy two-handed swing with Mortal Strike to limit healing. Overpower punishes dodges. A disarm or a long stretch out of reach starves the next attack. Look for a strong weapon, strength and hit, with resilience for arena play.'),
('Sustained melee','Bloodthirst','Build rage with two weapons, then alternate Bloodthirst and Whirlwind. Sweeping Strikes rewards a second target in reach. Frequent misses leave gaps in the rhythm. Value hit, attack power and critical strike.'),
('Shield tank','Shield Slam','Use Shield Block before a crushing swing and Revenge after a defensive reaction. Shield Slam brings front-loaded threat, but scattered casters are harder to gather. Start with critical-hit protection, armour and stamina, then add block value and expertise.')],
'paladin':[
('Single-target healing','Divine Favor','Use Flash of Light for steady wounds and Holy Light for heavy blows. Divine Favor pairs with Illumination to make a critical heal predictable. Spread damage strains this toolkit. Seek bonus healing, intellect, spell critical strike and mana regeneration.'),
('Pack tank','Holy Shield','Keep Righteous Fury up, place Consecration where the enemies will stand and refresh Holy Shield before its charges run out. Casters outside the circle need careful pulls. Build defence and stamina, work toward full attack-table coverage and add spell damage for threat.'),
('Melee support','Seal of Command','Let a slow two-hander carry Seal of Command. Crusader Strike refreshes judgements on the enemy, a valuable service in a group with several paladins. Movement costs swings. Look for strength, melee hit and critical strike.')],
'hunter':[
('Pet-led damage','Bestial Wrath','Keep your pet on the target during Bestial Wrath and weave Steady Shot between automatic shots. Recall early when ground effects threaten your companion. Ranged hit, agility and attack power help sustain the partnership.'),
('Ranged burst','Aimed Shot','Open from cover with Aimed Shot to reduce healing. Scatter Shot can interrupt pursuit and Trueshot Aura strengthens the party. A long opening cast is easy to break. Prefer high ranged weapon damage, attack power and hit.'),
('Control and raid support','Wyvern Sting','Use traps to split a pull and Wyvern Sting to sideline an enemy. Expose Weakness turns ranged critical hits into a physical damage benefit for allies attacking that target. Stack agility after addressing hit. Control loses value against immune bosses.')],
'rogue':[
('Dagger burst','Cold Blood','Approach from behind with two daggers and exploit poisoned targets with Mutilate. Reserve Cold Blood for a decisive attack. Facing restrictions and poison immunity both hurt. Favour dagger damage, agility, hit and critical strike.'),
('Sustained melee','Blade Flurry','Maintain Slice and Dice and time Adrenaline Rush for uninterrupted uptime. Blade Flurry can strike a second opponent, including a nearby controlled enemy. Match your weapon specialization and seek hit, expertise and agility.'),
('Stealth and control','Preparation','Plan Cheap Shot, Hemorrhage and a finisher around the enemy’s escape. Preparation restores selected cooldowns for another approach. Sustained open fighting is less forgiving. Combine resilience and stamina with attack power.')],
'priest':[
('Defensive support','Power Infusion','Use barriers to gain casting time, then decide whether a partner needs Power Infusion for pressure or Pain Suppression to survive. Prolonged focus can exhaust mana. Value regeneration and healing, with stamina and resilience for PvP.'),
('Group healing','Spirit of Redemption','Precast Greater Heal on a threatened tank and use Prayer of Mending before repeated hits. Circle of Healing reaches nearby members of the chosen target’s party. Widely spread allies reduce its value. Look for healing, Spirit and mana per five seconds.'),
('Damage and mana support','Shadowform','Maintain Vampiric Touch and Shadow Word: Pain, weaving Mind Blast between Mind Flay channels. Shadow damage returns mana to your party while Vampiric Touch is active. Holy healing requires leaving Shadowform. Account for Shadow Focus when choosing hit and shadow damage.')],
'shaman':[
('Ranged spell damage','Elemental Mastery','Cast Lightning Bolt for efficiency and Chain Lightning when a second target is safe. Time Elemental Mastery for burst. Relocation interrupts casting and may strand your totems. Balance nature damage, spell critical strike and hit after talents.'),
('Melee support','Stormstrike','Pair Stormstrike with weapon imbues and sustain Flurry through critical strikes. Unleashed Rage rewards a physical party. Watch threat during Windfury bursts. Favour slow weapons, strength, expertise and enough hit after Dual Wield Specialization.'),
('Chain healing','Mana Tide Totem','Place Earth Shield on a frequent target and aim Chain Heal so its jumps find injured neighbours. Save Nature’s Swiftness for a sudden emergency. Isolated allies need direct healing. Choose bonus healing, mana per five seconds and intellect.')],
'mage':[
('Mana-driven burst','Arcane Power','Repeated Arcane Blast casts accelerate at a steep mana cost. Switch to cheaper spells to let the debuff expire. Pair Arcane Power with a safe casting window. Value intellect and spell damage, and account for Arcane Focus when adding hit.'),
('Sustained fire damage','Combustion','Maintain the fire vulnerability from Improved Scorch when assigned, then cast Fireball. Combustion encourages critical hits that feed Ignite. Fire immunity can halt your main attack. Seek spell hit, fire damage and critical strike.'),
('Control and ranged damage','Ice Barrier','Use Frostbolt slows to keep space, then exploit frozen targets with Shatter. Ice Barrier protects your next cast and your elemental adds a ranged freeze. Bosses often resist control. Choose frost damage and hit, adding resilience for PvP.')],
'warlock':[
('Damage over time','Siphon Life','Spread Corruption and Siphon Life across durable enemies. Use Shadow Bolt between refreshes and avoid cutting off the last tick. Short pulls leave little time for damage to mature. Seek spell damage and distinguish Suppression’s Affliction hit from Destruction hit.'),
('Demon partnership','Soul Link','Soul Link shifts part of incoming damage to your demon. Fel Domination helps replace a fallen companion. Losing the demon strips away much of the protection. Mix stamina and spell damage, adding resilience against players.'),
('Direct spell damage','Ruin','Build around Shadow Bolt or use Immolate with Incinerate. Ruin makes a critical direct hit particularly dangerous. Movement costs casts and sudden critical hits draw threat. Prioritize spell hit, spell damage and critical strike.')],
'druid':[
('Ranged spell support','Moonkin Form','Use Starfire or Wrath between refreshes of Moonfire and Insect Swarm. Moonkin Aura rewards grouping with casters. Long encounters strain mana. Seek spell hit, spell damage and intellect, with regeneration for endurance.'),
('Bear tank or cat damage','Leader of the Pack','Use Mangle to strengthen bleeds and Shred from behind in Cat Form. In Bear Form, maintain Lacerate and save rage for threat. One talent path can cover both jobs, but swap gear. Bears want armour, stamina and critical-hit protection. Cats favour agility, hit and feral attack power.'),
('Healing over time','Swiftmend','Refresh stacked Lifebloom before it expires for sustained healing or let it bloom for a final burst. Swiftmend consumes Rejuvenation or Regrowth for immediate healing. Tree of Life restricts spell choice and movement. Build bonus healing and Spirit.')]
}
# Milestones in the calculator's DBC grid order. Trailing empty ranks are omitted.
BUILDS={
'warrior':[
('0.050501.0','Leveling · A fighting retreat','Cruelty improves melee critical chance. Piercing Howl slows a pack when a pull goes wrong.'),
('0.0.005501','PvE tank · Last Stand','Anticipation and Shield Specialization lead to an emergency health reserve for dungeon pulls.'),
('05020321.0.0','PvP · Staying power','Improved Charge and Anger Management help fund attacks. Improved Overpower rewards a dodge.')],
'paladin':[
('0.0.05203001','Leveling · Command','Benediction saves mana and Deflection helps against melee. Use Seal of Command with a slow weapon.'),
('0.0500503.0','PvE tank · Righteous Fury','Redoubt and Toughness support a shield. Three ranks of Improved Righteous Fury add damage reduction while the buff is active.'),
('05503101520130531051.050251030103.0','PvE healing · Holy Light','Illumination, Holy Shock and Divine Illumination support sustained tank healing. Protection adds Blessing of Kings and stronger Concentration Aura for the party.')],
'hunter':[
('0520300050501.0.0','Leveling · Intimidation','Endurance Training and Thick Hide help your companion hold the line. Intimidation stuns an enemy and adds threat.'),
('0.0505001.0','PvP · Healing pressure','Lethal Shots and Efficiency lead into Aimed Shot. Time the healing reduction with your partner’s attack.'),
('0.0.02303022','Trap control','Hawk Eye gives extra distance. Clever Traps extends the time a frozen opponent stays out of the fight.')],
'rogue':[
('0.32005001.0','Leveling · Riposte','Deflection creates opportunities for Riposte. Improved Sinister Strike keeps attacks affordable against enemies facing you.'),
('0053201.0.0','PvE damage · Finisher economy','Malice and Ruthlessness support frequent finishers. Relentless Strikes can return energy for the next attack.'),
('0.0.500231','PvP · First contact','Master of Deception and Camouflage help you approach unseen. Dirty Tricks extends the reach of Sap and Blind.')],
'priest':[
('0.0.50023001','Leveling · Shadow channel','Spirit Tap rewards finishing blows. Longer Shadow Word: Pain and Mind Flay give you time to kite.'),
('05023001.0.0','Dungeon support · Inner Focus','Strengthen Fortitude and shields, then use Inner Focus to cast an expensive heal without its mana cost.'),
('0.23005003.0','PvE healing · Inspiration','Healing Focus reduces pushback and Divine Fury shortens direct casts. A critical heal can improve the tank’s armour.')],
'shaman':[
('0.50050001.0','Leveling · Affordable shocks','Thundering Strikes creates more chances for Shamanistic Focus to reduce the cost of your next shock.'),
('550001.0.0','PvE damage · Clearcasting','Convection reduces costs and Concussion adds damage. Elemental Focus rewards spell critical strikes.'),
('0.0.05005001','PvE healing · Totem reach','Tidal Focus and Totemic Focus reduce upkeep. Totemic Mastery helps a party spread out around a pull.')],
'mage':[
('0.0.050500001','Leveling · Icy Veins','Reduce Frostbolt cast time, improve critical damage with Ice Shards and use Icy Veins for a difficult enemy.'),
('0.50500001.0','PvE damage · Fire starter','Open with Pyroblast when you have time. Improved Fireball and Ignite support the follow-up.'),
('25000503002.0.0','PvP · Counterspell','Arcane Concentration helps conserve mana. Improved Counterspell adds silence even when you catch no cast.')],
'warlock':[
('15022005.0.0','Leveling · Drain tank','An instant Corruption leaves time to channel Drain Life. Fel Concentration helps preserve the channel under attack.'),
('0.00502301.0','PvP · Replacement demon','Demonic Embrace boosts stamina and Fel Domination shortens the dangerous window after losing a pet.'),
('0.0.5050005','PvE damage · Shadow Bolt','Bane accelerates Shadow Bolt. Devastation adds critical chance and Improved Shadow Bolt benefits subsequent shadow attacks.')],
'druid':[
('0.5020301.0','Leveling · Feral Charge','Ferocity conserves resources, Thick Hide helps in Bear Form and Feral Charge closes the gap to a caster.'),
('0.50302003.0','PvE tank · Bear threat','Feral Instinct improves bear threat. Sharpened Claws adds critical chance to form attacks.'),
('50012201.0.0','PvE damage · Insect Swarm','Shorter Wrath casts combine with Focused Starlight and Improved Moonfire. Insect Swarm also reduces enemy hit chance.'),
('0.0.505003','PvE healing · Intensity','Improve the party’s Mark of the Wild and shorten Healing Touch. Intensity lets some Spirit regeneration continue during casting.')]
}

def build_url(k,code='0.0.0',level=70):
    return f'{CALC}#{k}.{level}.{code}'

def badge(k):
    return f'<i aria-hidden="true" class="cbBadge {k}"></i>'

def icon(i):return f'<img src="/armory/_icons/i6{i}.png" alt="">'

def navigation(active):
    links=''
    for k,c in DATA.items():
        current=' aria-current="page"' if k==active else ''
        links+=f'<a href="{BASE}{k}/" title="{c["name"]}" aria-label="{c["name"]}"{current}>{badge(k)}</a>'
    return '<nav class="cbPick" aria-label="Choose a class">'+links+'</nav>'

def banner(k):
    c=DATA[k]
    art,roles,power=CLASSES[k][:3]
    return f'''<div class="cbScene {k}"><img alt="" src="/media/{art}.webp">{badge(k)}
    <div><h2>{c['name']}</h2><span>{roles}</span><small>{power}</small></div></div>'''

def index():
    out=''
    for k,c in DATA.items():
        trees=''.join(f'<a href="{BASE}{k}/#tree-{i}">{icon(t["icon"])}{t["name"]}</a>' for i,t in enumerate(c['trees']))
        out+=f'''<section class="cbEntry">{banner(k)}<p>{CLASSES[k][7]}</p>
        <div class="cbSchools">{trees}</div><div class="cbLinks"><a href="{BASE}{k}/" class="button">View Class</a>
        <a href="{build_url(k)}">Talent Calculator ›</a></div></section>'''
    return out

def ability(n):
    uid='ability-'+str(n['id'])
    text,meta=n['ranks'][0]
    return f'''<button type="button" class="cbAbility" popovertarget="{uid}">{icon(n["icon"])}{esc(n["name"])}</button>
    <div class="cbTip" popover id="{uid}"><strong>{esc(n["name"])}</strong><small>Talent rank 1 · {esc(meta)}</small>
    {esc(text)}<button popovertarget="{uid}" popovertargetaction="hide">Close</button></div>'''

RACES=settings.metadata('races',{})
def race_links(k,side):
    return ', '.join(f'<a href="/guide/races/{slug}/">{r["name"]}</a>' for slug,r in RACES.items()
                     if r["side"]==side and k in r["classes"])

def guide(k):
    alliance,horde=race_links(k,'Alliance'),race_links(k,'Horde')
    c=DATA[k]
    art,roles,power,armor,weapons,lore,play,solo,pve,pvp,quest=CLASSES[k]
    jumps=''.join(f'<a href="#tree-{i}">{t["name"]}</a>' for i,t in enumerate(c['trees']))
    out=banner(k)+f'''<p class="lead">{lore}</p><nav class="cbSchools">{jumps}<a href="#builds">Builds</a></nav>
    <h2>Taking up the calling</h2><p>{play}</p><dl class="cbFacts">'''
    for name,value in [('Alliance',alliance),('Horde',horde),('Armour',armor),('Weapons',weapons)]:
        out+=f'<dt>{name}</dt><dd>{value}</dd>'
    out+='</dl><small>Weapon lists include trainable skills. Visit a weapon master for unfamiliar types. Polearms require level 20 where available.</small>'
    for name,value in [('On the road',solo),('Dungeons &amp; raids',pve),('Battlegrounds &amp; arenas',pvp),('Class quest',quest)]:
        out+=f'<p><strong>{name} · </strong>{value}</p>'
    out+='<h2>Three paths of mastery</h2><p>Select a talent icon to inspect its first rank.</p>'
    for i,(t,(role,first,note)) in enumerate(zip(c['trees'],SPECS[k])):
        one=next(n for n in t['nodes'] if n['name']==first)
        cap=t['nodes'][-1]
        out+=f'''<section class="cbSpec" id="tree-{i}"><h3>{icon(t['icon'])}{t['name']}<small>{role}</small></h3>
        <p>{note}</p><div class="cbSpells">{ability(one)}{ability(cap)}</div>
        <a href="{build_url(k)}">Plan {t['name']} in the Talent Calculator ›</a></section>'''
    out+='<h2 id="builds">Talent builds</h2><p>These examples spend every point available at the level shown. Use them as milestones and adjust for your weapons, party and opponents. Some talents improve spells learned later.</p>'
    out+='<small>Tree order · '+' / '.join(t['name'] for t in c['trees'])+'</small>'
    for code,label,why in BUILDS[k]:
        pts=[sum(map(int,part)) for part in code.split('.')]
        level=9+sum(pts)
        out+=f'''<section class="cbBuild"><h3>{label}</h3><strong>Level {level} · {' / '.join(map(str,pts))}</strong>
        <p>{why}</p><a class="button" href="{build_url(k,code,level)}">Open Build in Talent Calculator</a></section>'''
    return out+f'<a href="{BASE}">‹ All classes</a>'

def pages(template):
    pages={}
    for k in ['',*DATA]:
        path=BASE+k+'/' if k else BASE
        title=DATA[k]['name'] if k else 'Classes'
        s=template.replace('<title>Classes ·','<title>'+title+' ·').replace('href="'+realm_config.ORIGIN+'/guide/classes/"','href="'+realm_config.ORIGIN+path+'"')
        s=s.replace('</head>','<link rel="stylesheet" href="/armory/_classes.css?v=1"></head>')
        content='<div class="cbBook"><div class="cbEra">The Burning Crusade · 2.4.3 · 8606</div>'+navigation(k)
        if k:
            content+=guide(k)
            s=re.sub(r'<h1 class="section">Classes</h1>.*?(?=<a class="" href="/guide/">)',lambda _:f'<h1 class="section">{title} Guide</h1>'+content+'</div>',s,flags=re.S)
        else:
            s=s.replace('<a class="" href="/guide/">',content+index()+'</div><a class="" href="/guide/">')
        pages[path]=s
    return pages
