"""Saved-state review only. Never write a character or assume a login lock."""
import json,os,time,math,threading
from datetime import datetime,timezone
from pathlib import Path
from html import escape as e
from urllib.parse import quote,parse_qsl
from collections import OrderedDict
import gate,sheet

SERVICES='/account/characters/'
REVIEW=SERVICES+'recovery/'
import settings
LOOKUP=settings.metadata('recovery',{'maps':{},'zones':{}})
COOLDOWN=max(1,int(os.getenv('FERNWEH_RECOVERY_HOURS','12')))*3600
LIMITS=OrderedDict()
LOCK=threading.Lock()
REASONS={
 'online':'This character is online. Use the in-game Help menu if you are stuck.',
 'home':'The saved home could not be verified. Please contact support.',
 'dead':'A dead or ghost character cannot be moved by this service.',
 'battle':'This character has a battleground or arena state.',
 'instance':'The saved location is an instance or an unsupported map.',
 'travelling':'A flight or transport journey is still recorded.',
 'pending':'The last logout was recent or a character update is pending. Check again later.',
 'hearth':'Your Hearthstone is still on cooldown.',
 'cooldown':'The recovery cooldown is still active.',
 'unavailable':'Automatic character recovery is currently unavailable. No changes have been made to your character.',
}
HELP='<p class="aid7">If you can enter the game, open Help and choose Unstuck. Otherwise, visit <a href="/support/">Help &amp; Support</a>.</p>'

def throttle(uid):
    with LOCK:
        now=time.monotonic()
        while LIMITS and next(iter(LIMITS.values()))[0]<=now-600:
            LIMITS.popitem(last=False)
        if uid not in LIMITS and len(LIMITS)>=4096:return False
        entry=LIMITS.setdefault(uid,[now,0])
        if entry[1]>=8:return False
        entry[1]+=1
        return True

def area(zone):
    return e(gate.ZONES.get(str(zone),'Unknown'))

def home_ok(c):
    mid=c['home_map']
    entry=LOOKUP['maps'].get(str(mid))
    return bool(entry and mid in (0,1,530) and entry[0]==0 and entry[1]<=c['expansion']
                and c['coords'] and c['home_zone'] and LOOKUP['zones'].get(str(c['home_zone']))==mid)

def remaining(last):
    return max(0,math.ceil(last+COOLDOWN-time.time())) if last else 0

def duration(seconds):
    h,m=divmod(math.ceil(seconds/60),60)
    return ' and '.join(f'{n} {unit}{"s" if n!=1 else ""}' for n,unit in ((h,'hour'),(m,'minute')) if n)

def reason(c):
    if c['online']:return 'online'
    if not home_ok(c):return 'home'
    if c['dead']:return 'dead'
    if c['battle'] or LOOKUP['maps'].get(str(c['map']),[-1])[0] in (3,4):return 'battle'
    if c['map'] not in (0,1,530):return 'instance'
    for key in ('travelling','pending','hearth'):
        if c[key]:return key
    if remaining(c['last_success']):return 'cooldown'
    # Offline flags are not a reservation. Never turn this result into authorization.
    return 'unavailable'

def history(query,identity):
    rows=query('CALL recovery_list(%s,%s)',identity)
    html='<h2 class="gilt" id="history">Recovery History</h2>'
    if not rows:return html+'<p>No recovery checks or completed moves recorded.</p>'
    for r in rows:
        date=datetime.fromtimestamp(r['recorded'],timezone.utc).strftime('%d %b %Y · %H:%M UTC')
        status='Completed' if r['outcome']=='completed' else 'Check only · No move'
        html+=f'<details class="log7"><summary>{e(r["character_name"])} · {date} · {status}</summary>'
        html+=sheet.row('Saved area',area(r['from_area']))+sheet.row('Home',area(r['home_area']))
        html+=e(REASONS.get(r['outcome'],''))+'</details>'
    return html

def services(a,query,classes,races):
    identity=a['id'],a['username'].upper()
    chars=query('CALL gate_roster(%s,%s)',identity)
    out='<p>Trapped beyond the familiar paths? Check your saved location and home before seeking help.</p>'
    if not chars:out+='<p>No characters on this account.</p>'
    saved={}
    if gate.config.IMPLEMENTATION=='one':
        from backpack import snapshots
        saved=snapshots(query,identity)
    for c in chars:
        out+=gate.character_panel(dict(c,owner_id=a["id"]),classes,races,True)
        out+=saved.get(c["name"],"")
    return out+history(query,identity)

def route(path,env,a,query,render,classes,races,headers):
    identity=a['id'],a['username'].upper()
    nav='<p><a href="/account/dashboard/">‹ My Account</a></p>' if path==REVIEW else ""
    def page(title,body,code=200):
        return code,gate.account_page(path,title,nav+body,render)
    post=env['REQUEST_METHOD']=='POST'
    if path==SERVICES:return page('Character Services',services(a,query,classes,races))
    if post:
        data=gate.posted(env,{'character','csrf'})
        name=data.get('character','')
        if not gate.valid(data.get('csrf',''),gate.cookie(env,gate.COOKIE),'review:'+name):
            return page('Return to Safety','<p>Refresh Character Services and try again.</p>',403)
        if not throttle(a['id']):return page('Return to Safety','<p>Please wait ten minutes before saving another check.</p>',429)
    else:
        name=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=4)).get('character','')
        if not name:return gate.redirect(headers,SERVICES)
    rows=query('CALL recovery_state(%s,%s,%s)',(*identity,name)) if name.isalpha() and len(name)<=12 else []
    if len(rows)!=1 or rows[0]['name']!=name:return page('Return to Safety','<p>Character unavailable.</p>',404)
    c=rows[0]
    why=reason(c)
    if post:
        try:
            logged=query('CALL recovery_log(%s,%s,%s,%s,%s)',(*identity,name,why,gate.mac(data['csrf'])))
        except Exception as err:
            if err.args[:1]!=(1062,):raise
            return page('Recovery History','<p>This check was already saved. Please wait a minute before saving another.</p>',409)
        if not logged or logged[0]['saved']!=1:return page('Recovery History','<p>Character unavailable.</p>',404)
        return gate.redirect(headers,SERVICES+'#history')
    body='<section class="player7 return7"><h2><img alt="" class="sigil" src="/armory/_icons/inv_misc_rune_01.png"> '+e(name)+'</h2>'
    body+=sheet.row('Last saved area',area(c['zone']))+sheet.row('Saved home',area(c['home_zone']) if home_ok(c) else 'Unverified')
    body+=sheet.row('Recorded status','Online' if c['online'] else 'Offline')
    body+='<p>'+e(REASONS[why])+'</p>'
    if why!='unavailable':body+='<p>Automatic website recovery is currently unavailable.</p>'
    left=remaining(c['last_success'])
    if left:body+='<p>Recovery cooldown remaining · '+duration(left)+'</p>'
    token=gate.csrf(gate.cookie(env,gate.COOKIE),'review:'+name)
    body+=f'''</section>{HELP}<p>Save this check to your private history for reference. This will not move your character or start a cooldown.</p>
    <form class="review7" method="post" action="{REVIEW}">
    <input type="hidden" name="csrf" value="{token}"><input type="hidden" name="character" value="{e(name)}">
    <button>Save check to history</button><a href="{SERVICES}">Cancel</a></form>'''
    return page('Return to Safety',body)
