"""Public capabilities. Gate, recovery, core mail, permissions and the vault have no switch."""
from dataclasses import dataclass
from pathlib import Path
import threading
import time

@dataclass(frozen=True)
class Feature:
    name: str
    purpose: str
    routes: tuple
    needs: tuple = ()
    optional: tuple = ()

FEATURES = {}
def feature(key, name, purpose, routes, needs='', optional=''):
    FEATURES[key] = Feature(name, purpose, tuple(routes.split()), tuple(needs.split()), tuple(optional.split()))

feature('forums','Community Forums','Discussions, moderation, alerts and correspondence.','/forums /administration/community /administration/archives /administration/accounts','forum_tables','armory post')
feature('armory','Living Armory','Public profiles, equipment and comparisons.','/armory','character_views','guilds pvp achievements library')
feature('library','Living Encyclopedia','Local index, suggestions and tooltips.','/database /account/database','book')
feature('talents','Talent Calculator','Plan a TBC talent build.','/guide/talents','talent_pack')
feature('classes','Class Guides','Illustrated class handbooks.','/guide/classes','class_pages','talents')
feature('races','Race Guides','Lineages and race selector.','/guide/races','race_pages')
feature('professions','Profession Guides','Trainers, ranks and recipes.','/guide/professions /account/professions','recipes','library')
feature('ledger','Artisan’s Ledger','Shopping, pairings, planner, journal and directory.',
        ' '.join('/guide/professions/'+x for x in 'ledger shopping-list calculator pairings journal directory data script'.split()),'professions','armory')
feature('observatory','Living Realm Observatory','Public watch, rates, notices and milestones. The status strip stays available.','/realm /realmstatus /realm-status /account/realm','','observations')
feature('census','Realm Census','Aggregated population by faction, class and level.','/realm/census','observatory observations')
feature('history','Realm History','Recorded population and service observations.','/realm/history','observatory observations')
feature('calendar','Realm Calendar','Upcoming events and calendar export.','/realm/calendar /realm/events','observatory','observations')
feature('achievements','Achievements','Guide, character awards and achievement rankings.','/achievements /extensions/achievements /realm/firsts','award_view','observations')
feature('bots','PlayerBots','Show the identified AI citizen breakdown. Accounting and exclusion rules always remain in force.','/extensions/playerbots','','observations')
feature('transmog','Transmogrification','Appearance extension handbook. Does not install the gameplay extension.','/extensions/transmog','transmog_page','observations')
feature('guilds','Guild Directory','Guild profiles, recruitment and guild search.','/armory/guild /realm/guilds','guild_views','armory observatory')
feature('pvp','Arena & PvP','Team search, PvP guides and competition statistics.','/armory/arena /guide/arenas /guide/battlegrounds','competition','armory')
feature('post','Royal Post · community mail','Forum email notifications only. Verification, security and recovery remain available.','','forums delivery')
feature('news','Royal Scriptorium','Homepage stories, archive and editorial desk.','/news /patches /account/scriptorium','chronicle')
feature('media','Media Gallery','Public media collection. Shared site images stay available.','/media','gallery')
feature('ascension','Ascension','Ascension guide and Hall of Champions.','/ascension /armory/champions','standings','armory achievements pvp')
for key,name in [('auction-house','Auction house'),('barber','Barber services'),('dual-spec','Dual specialization'),('dummies','Training dummies')]:
    feature(key,name,'Local extension guide. Gameplay availability is reported separately.','/extensions/'+key,key+'_page','observations')

TABLES = {
    'forum_tables': 'forum_members forum_boards forum_posts forum_sections forum_config forum_threads forum_roster forum_people forum_cases forum_events forum_profiles forum_dialogs forum_letters forum_mutes forum_log forum_penalties forum_marks forum_boxes forum_reports',
    'character_views':'portal_characters sheet_snapshot sheet_identity sheet_skills portal_gear_i5',
    'award_view':'asc_awards', 'guild_views':'sheet_directory sheet_guild sheet_skills',
    'artisan_views':'forum_roster sheet_skills sheet_spell sheet_reputation', 'portraits':'portrait_features forum_roster', 'competition':'sheet_competition', 'standings':'asc_identity'
}
ROUTES = sorted(((p,key) for key,feat in FEATURES.items() for p in feat.routes),key=lambda x:-len(x[0]))
def route(path):
    path = path.split('?',1)[0].split('#',1)[0].removesuffix('index.html').rstrip('/')
    if path=='/guide/professions/directory':
        import realm_config
        if not realm_config.current().deps.get('artisan_views'):return 'unavailable'
    if path=='/realm/guilds':
        import realm_config
        if not realm_config.current().deps.get('milestones'):return 'unavailable'
    if path in ('/realmstatus/live','/database/style','/forums/forums.css','/realm/style','/guide/professions/style') or path.startswith(('/realm/art/','/guide/professions/art/','/armory/_gear','/armory/_icons/','/armory/_portraits/')):
        return None
    if path in ('/armory/_talents.css','/armory/_talents.json'):return 'talents'
    if path=='/armory/_classes.css':return 'classes'
    if path=='/armory/_races.css':return 'races'
    if path.startswith('/media/') and '.' in path.rsplit('/',1)[1]:
        return None
    for prefix,key in ROUTES:
        if path==prefix or path.startswith(prefix+'/'):
            if key in ('calendar','guilds','achievements') and path.startswith('/realm/') and not enabled('observatory'):
                return 'observatory'
            if path.startswith('/armory/') and not enabled('armory'):
                return 'armory'
            return key
    return None

_cached = (0,{})
_lock = threading.Lock()
def table_state(query):
    try:
        tables = {row['t'] for row in query('SELECT TABLE_NAME t FROM information_schema.tables WHERE table_schema=DATABASE()')}
    except Exception:
        tables = set()
    return {name:set(names.split())<=tables for name,names in TABLES.items()} | {'status_view':'portal_status' in tables, 'milestones':{'asc_identity','forum_roster'}<=tables, 'roster':'forum_roster' in tables}

def detect(query):
    """Bounded catalog lookup once per minute. No reads from private character rows."""
    global _cached
    with _lock:
        if time.monotonic() < _cached[0]:
            return _cached[1]
        import portal, library, ledger, observatory, chronicle, post
        status = table_state(query)
        status['award_view']=False
        status.update(book=library.INDEX.is_file(),recipes=ledger.PACK.is_file(),
                      observations=bool(observatory.stamp('meta')),delivery=post.LIVE,
                      chronicle=Path(chronicle.DB).is_file(),gallery='/media/' in portal.PAGES,
                      talent_pack=bool(portal.CALC_HTML),class_pages=bool(portal.CLASS_GUIDES),race_pages=bool(portal.RACE_GUIDES))
        for k in ('transmog','auction-house','barber','dual-spec','dummies'):
            status[k+'_page']='/extensions/'+k+'/' in portal.PAGES
        _cached = time.monotonic()+60,status
        return status

def reasons(key,values,deps):
    missing=[]
    for item in FEATURES[key].needs:
        if item in FEATURES:
            if not values['module.'+item] or reasons(item,values,deps):missing.append(item)
        elif not deps.get(item):missing.append(item)
    return missing

def enabled(key):
    import realm_config as config
    return not key or config.current().active.get(key,False)

def allowed(path):
    return enabled(route(path))
