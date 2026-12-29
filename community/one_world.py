"""Native ONE stores spell records in the 216-word 8606 Spell.dbc, not the SQL overrides."""
import struct

def spells(records):
    scalar=dict(Id=0,Category=1,Attributes=5,RequiresSpellFocus=16,CastingTimeIndex=22,
                RecoveryTime=23,CategoryRecoveryTime=24,SpellLevel=33,DurationIndex=34,
                PowerType=35,ManaCost=36,RangeIndex=40,EquippedItemClass=62,
                ManaCostPercentage=195,SpellFamilyName=199,SchoolMask=215)
    triples=dict(Effect=65,EffectDieSides=68,EffectBaseDice=71,EffectDicePerLevel=74,
                 EffectRealPointsPerLevel=77,EffectBasePoints=80,EffectApplyAuraName=95,
                 EffectAmplitude=98,EffectItemType=107,EffectMiscValue=110,
                 EffectMiscValueB=113,EffectTriggerSpell=116)
    for key,start in triples.items():
        scalar.update({key+str(i+1):start+i for i in range(3)})
    for key,start,count in [('Reagent',46,8),('ReagentCount',54,8),('Totem',44,2),('TotemCategory',212,2)]:
        scalar.update({key+str(i+1):start+i for i in range(count)})
    for row,text in records:
        if len(row)!=216:raise ValueError('Expected build 8606 Spell.dbc')
        out={'SpellName':text(row[127]),'Rank1':text(row[144])}
        for key,i in scalar.items():
            v=row[i]
            if 77<=i<80:
                v=struct.unpack('<f',struct.pack('<I',v))[0]
            elif i in (35,62) or 46<=i<54 or 68<=i<71 or 80<=i<83 or 110<=i<116:
                if v>=2**31:v-=2**32
            out[key]=v
        yield out

def adapt(table,row):
    if table=='creature_template':
        row.update(Faction=row['FactionAlliance'],SpellList=0)
        for i in range(1,5):row['DisplayId'+str(i)]=row['ModelId'+str(i)]
    if table=='quest_template':row['BreadcrumbForQuestId']=0
    return row

# ONE QuestDef.h, QuestActor and QuestRole. Select only fixed identifiers.
RELATIONS={
    f'{entity}_{suffix}': f'quest_relations WHERE actor={actor} AND role={role}'
    for actor,entity in enumerate(('creature','gameobject'))
    for role,suffix in enumerate(('questrelation','involvedrelation'))
}
