"""The Realm Foundry. Owner authority is resolved by the portal on every request."""
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl
import administration as admin
import gate, observatory, post, security
import realm_config as cfg
import realm_modules as mods

PATH = admin.url('foundry')
# Existing proxy permits large, owner-authored forms only on this channel.
PUBLISH = '/account/scriptorium/'
ACTION = PUBLISH+'?foundry=1'
e = admin.e
SECTIONS = {
    'overview': ('Workshop','The seals of this installation','crown'),
    'identity': ('Realm Identity','Names, titles and the inscription beneath every page.','scroll'),
    'art': ('Heraldry & Artwork','Choose locally installed illustrations and metalwork.','picture'),
    'connection': ('Realm Connection','Inspect the bound realm and describe its public ruleset.','globe'),
    'rates': ('Realm Rates','Publish map awards, trade skills, treasure and guild rules.','compass'),
    'modules': ('Modules','Decide which services welcome visitors.','book'),
    'registration': ('Registration','Open or close new account creation.','key'),
    'post': ('Royal Post','Inspect delivery and the name on each letter.','scroll'),
    'community': ('Community','Set public destinations and words of welcome.','shield'),
    'localization': ('Localization','Choose a realm clock and regional conventions.','globe'),
    'vault': ('Configuration Vault','Review, restore or carry settings to another realm.','key')
}
ANVIL = '''<svg class="rf-die" aria-hidden="true" viewBox="0 0 100 100" stroke="currentColor" fill="none" stroke-width="1.5">
<circle cx="50" cy="50" r="45" fill="#071f1d"/><circle cx="50" cy="50" r="40"/>
<path d="M50 1l5 10-5 9-5-9zM50 80l5 9-5 10-5-10zM1 50l10-5 9 5-9 5zm79 0 9-5 10 5-10 5z" fill="#b98741"/>
<path d="M25 48h47v8c-13 1-15 7-8 10l4 4H34l4-4c7-4 3-8-3-9z" fill="#876031"/>
<path d="M30 52h38M41 66h19M48 45L63 21l8 5 1 8-19 12M40 20l2 10 8 3-8 2-2 9-3-9-8-2 8-3z"/>
</svg>'''

def destination(section):
    return PATH+'?section='+section

def hidden(name,value):
    return f'<input type="hidden" name="{name}" value="{e(value)}">'

def start(raw,section,signature=''):
    rev=cfg.current().revision
    scope=f'foundry:{rev}:{section}:'+signature
    return (f'<form class="rf-form" method="post" action="{ACTION}">'+hidden('revision',rev)+
            hidden('section',section)+hidden('csrf',gate.csrf(raw,scope)))

def seal(label='Review changes'):
    return f'<div class="rf-end"><button type="submit">{e(label)}</button></div></form>'

def timestamp(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).strftime('%d %b %Y · %H:%M UTC') if stamp else 'Not recorded'

def unit(k):
    if k in mods.FEATURES: return mods.FEATURES[k].name
    return k.replace('_',' ')

def status(key,values):
    if not values['module.'+key]:return 'Off'
    missing=mods.reasons(key,values,cfg.current().deps)
    if missing:return 'Needs '+', '.join(map(unit,missing))
    switch={'bots':'PlayerBots','census':'Census','history':'History'}.get(key)
    if switch and observatory.settings()[0].get(switch,'1')!='1':return 'Hidden by Observatory policy'
    if key=='bots' and not observatory.meta().get('bots',True):return 'No published classification'
    return 'Enabled'

def workshop():
    c=cfg.current()
    out='<div class="rf-places">'
    for key,(label,desc,icon) in list(SECTIONS.items())[1:]:
        out+=f'<a href="{destination(key)}">{admin.icon(icon)}<span><strong>{e(label)}</strong>{e(desc)}</span></a>'
    out+='</div>'
    blocked=[unit(k) for k in mods.FEATURES if c.values['module.'+k] and not c.active[k]]
    if blocked:out+='<p>Waiting for dependencies · '+e(' · '.join(blocked))+'</p>'
    return out

def guide(section,info):
    if section=='connection':
        meta=observatory.meta()
        rows=[('Canonical origin',cfg.ORIGIN),('Public realmlist',cfg.ADDRESS),('Bound realm',cfg.RID),
              ('Supported client','The Burning Crusade · 2.4.3 · 8606'),('Service',info[0]),
              ('Authentication',info[3]),('World',info[4]),('Observation',timestamp(observatory.stamp('meta'))),
              ('Observed client',meta.get('client','Unavailable')),('Observed cap',meta.get('cap','Unavailable')),
              ('Reported extensions',', '.join(meta.get('extensions',[])) or 'No published list')]
        out='<div class="rf-ledger">'+''.join(admin.row(*r) for r in rows)+'</div>'
        deps=cfg.current().deps
        out+='<details><summary>Integration requirements</summary>'+''.join(admin.row(unit(k),'Detected' if v else 'Unavailable') for k,v in deps.items())+'</details>'
        return out+'<p>The operator selects the realm and matching database views, probes and public origin together at installation. These fields change the realm guide only. Levels above 70 and other client schemas are unsupported.</p>'
    if section=='post':
        return (admin.row('Delivery identity',cfg.SENDER)+admin.row('Public reply address',cfg.REPLY)+
                admin.row('Notification emails',status('post',cfg.current().values))+admin.post_room(True)+
                '<p>Delivery needs the operator’s mail switch, credentials and a running worker. A heartbeat confirms the worker, not SMTP acceptance. The sender and reply address remain protected.</p>')
    if section=='community':
        return '<p>Use a site path or public HTTPS destination without queries or tokens. This guidance supplements the <a href="/forums/rules/">Community Rules</a>. Manage acknowledgment and forum identity in <a href="/forums/configuration/">forum administration</a>. The forum switch is in <a href="?section=modules">Modules</a>.</p>'
    return '<p>'+{
        'identity':'Use plain text. Legal notices and upstream credits remain in place. Public destinations accept a site path or HTTPS address.',
        'rates':'Blank fields follow the latest realm export. Enter final multipliers for each map, independent of character level. Starting funds are in copper. These inscriptions never change gameplay.',
        'registration':'Closing registration leaves sign-in, email confirmation and recovery open. Guardian Gate protections remain mandatory. Email verification is required for email recovery.',
        'modules':'An enabled service waits if a requirement is missing. Switches preserve stored data. Gate, security, recovery, account mail and owner access cannot be switched off. Extension guides describe gameplay and do not control the server.',
        'localization':'These conventions apply to public discussion and observation timestamps and Observatory totals. Records, calendar exports and audit dates remain in UTC. English is the installed language.',
        'art':'Each miniature shows an installed asset. Choose its name to assign it. The first choice restores the installation artwork. Private assets remain local and are omitted from exports.'
    }[section]+'</p>'

def control(key,f,value):
    before=after=''
    if f.kind=='bool' or f.options:
        choices=[(1,'Enabled'),(0,'Disabled')] if f.kind=='bool' else [(x,cfg.ART[x][0] if key.startswith('art.') and x in cfg.ART else x.title() if x=='crown' else x) for x in f.options]
        widget=f'<select name="{key}">'+''.join(f'<option value="{e(x)}"{" selected" if x==value else ""}>{e(label)}</option>' for x,label in choices)+'</select>'
    elif f.kind=='zone':
        widget=f'<input name="{key}" required list="rf-zones" value="{e(value)}"><datalist id="rf-zones">'+''.join(f'<option value="{e(z)}"></option>' for z in sorted(cfg.ZONES))+'</datalist>'
    else:
        typ='inputmode="decimal" maxlength="18"' if f.kind in ('factor','int') else f'maxlength="{f.limit}"'
        widget=f'<input name="{key}" {typ} value="{e(value)}"{" required" if f.kind=="text" else ""}>'
        if f.kind=='optional' and f.limit>180:
            widget=f'<textarea name="{key}" maxlength="{f.limit}" rows="3">{e(value)}</textarea>'
    if key.startswith('module.'):
        k=key[7:]
        spec=mods.FEATURES[k]
        desc=spec.purpose
        for label,keys in [('Requires',spec.needs),('Optional',spec.optional)]:
            if keys:desc+=' '+label+' '+', '.join(map(unit,keys))+'.'
        before='<small>'+e(desc)+'</small>'
        deps=cfg.current().deps
        detected=[unit(d) for d in spec.needs if d not in mods.FEATURES and not deps.get(d)]
        detection='Missing '+', '.join(detected) if detected else 'Installed'
        after='<small>'+e(detection)+' · '+e(status(k,cfg.current().values))+'</small>'
    if key.startswith('rate.'):
        rate=key[5:]
        rates=observatory.meta().get('rates',{})
        base,_,suffix=rate.rpartition('.')
        v=rates.get(rate)
        if base in cfg.XP:v=rates[base]*rates.get(rate,1) if base in rates else None
        after='<small>Export · '+e(f'{v:g}' if v is not None else 'No value')+'</small>'
    if key.startswith('art.'):
        after='<span class="rf-previews">'
        for x in f.options:
            if x=='crown':after+=admin.icon('crown')
            else:
                n,url,rights,credit=cfg.ART[x]
                after+=f'<span><img src="{url}" alt="" loading="lazy">{e(n)}</span>'
        after+='</span>'
    return f'<label><b>{e(f.label)}</b>{before}{widget}{after}</label>'

def vault(raw,before):
    rev=cfg.current().revision
    out='<h4>Portable settings</h4><p>Export public values only. Import merges the supplied fields with this installation. Private artwork, roles, credentials, revision history and realm bindings stay here.</p>'
    out+=f'<div class="ra-actions"><a download href="{PATH}?export=1">Export JSON</a></div>'
    out+=start(raw,'import')+'<label class="rf-full">Paste a compatible JSON document<textarea name="document" maxlength="65536" rows="5" required></textarea></label>'+seal('Review import')
    out+='<h4>Royal register</h4><p>Each seal records the acting account and the changed fields. Restoration creates another revision. Keep separate backups of site data.</p>'
    for n in range(min(before-1,rev),max(0,min(before-1,rev)-12),-1):
        doc=cfg.read(n)
        actor='Owner account '+str(doc['actor']) if doc['actor'] else 'Local operator'
        out+=f'<details><summary>Revision {n} · {e(doc["action"])} · {timestamp(doc["stamp"])}</summary><p>{e(actor)}</p>'
        out+=diff(cfg.read(n-1)['values'],doc['values'])
        if n!=rev:out+=start(raw,'restore')+hidden('target',n)+seal('Review restoration')
        out+='</details>'
    if rev==0:out+='<p>The installation defaults are in use. No revisions have been sealed.</p>'
    older=min(before-1,rev)-11
    if older>1:out+=f'<a href="?section=vault&amp;before={older}">Earlier revisions</a>'
    if rev:out+=start(raw,'defaults')+seal('Review restoration of installation defaults')
    return out

def display(v):
    return ('On' if v else 'Off') if type(v) is bool else e(v) if v!='' else 'Automatic'

def diff(old,new):
    out=''
    for k,f in cfg.FIELDS.items():
        if old[k]!=new[k]:
            out+=f'<div><strong>{e(f.label)}</strong><del>{display(old[k])}</del><ins>{display(new[k])}</ins></div>'
    for k,feat in mods.FEATURES.items():
        a,b=status(k,old),status(k,new)
        if a!=b:
            out+=f'<div><strong>{e(feat.name)} · effective</strong><del>{e(a)}</del><ins>{e(b)}</ins></div>'
    return '<div class="rf-diff">'+out+'</div>'

def fields(env):
    if (env.get('HTTP_ORIGIN')!=gate.ORIGIN or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin'
        or env.get('CONTENT_TYPE','').split(';')[0]!='application/x-www-form-urlencoded'):raise PermissionError
    size=int(env.get('CONTENT_LENGTH') or 0)
    cfg.required(0<size<=240000)
    body=env['wsgi.input'].read(size)
    cfg.required(len(body)==size and not re.search(b'%(?![a-fA-F0-9]{2})',body))
    pairs=parse_qsl(body.decode('ascii'),keep_blank_values=True,strict_parsing=True,max_num_fields=110,errors='strict')
    cfg.required(len(pairs)==len(dict(pairs)))
    return dict(pairs)

def password(env,raw,a,pw,query):
    user=a['username'].upper()
    ip=gate.addr(env)
    if not gate.permit(ip,'foundry:'+user):raise PermissionError
    if gate.mac(raw) not in security.snapshot(a['id'],gate.mac(a['version_tag'])):raise PermissionError
    fresh=gate.account(query,user,ip,True)
    if (not fresh or fresh['id']!=a['id'] or fresh['version_tag']!=a['version_tag'] or not post.owner(fresh)
        or not re.fullmatch('[!-~]{1,16}',pw) or not gate.match(user,pw,fresh)):
        raise PermissionError

def signature(bundle):
    return hashlib.sha256(bundle.encode()).hexdigest()

def proposal(env,raw,a,query,headers):
    c=cfg.current()
    data=fields(env)
    section=data.pop('section','')
    token=data.pop('csrf','')
    if data.pop('revision','')!=str(c.revision):raise cfg.Conflict
    sig=signature(data.get('bundle','')) if section=='apply' else ''
    if not gate.valid(token,raw,f'foundry:{c.revision}:{section}:'+sig):raise PermissionError
    if section=='apply':
        if set(data)!={'bundle','confirm','current'} or data['confirm']!='yes':raise PermissionError
        doc=cfg.parse(data['bundle'])
        new=cfg.validated(doc['values'])
        if doc['old']!=signature(cfg.encode(dict(c.values))):raise cfg.Conflict
        with security.guard(a['username']):
            password(env,raw,a,data['current'],query)
            n=cfg.publish(c.revision,new,a['id'],doc['reason'])
        return gate.redirect(headers,destination('vault')+'&sealed='+str(n))
    if section=='restore':
        cfg.required(set(data)=={'target'} and re.fullmatch('[1-9][0-9]{0,11}',data['target']))
        n=int(data['target'])
        cfg.required(n<c.revision)
        new=cfg.read(n)['values']
        reason='Restored revision '+str(n)
    elif section=='defaults':
        cfg.required(not data)
        new=cfg.DEFAULTS
        reason='Installation defaults'
    elif section=='import':
        cfg.required(set(data)=={'document'})
        new=cfg.imported(data['document'],c.values)
        reason='Portable import'
    else:
        wanted={k for k,f in cfg.FIELDS.items() if f.section==section}
        cfg.required(wanted and data.keys()==wanted)
        new=cfg.validated(dict(c.values)|{k:cfg.from_form(k,s) for k,s in data.items()})
        reason=SECTIONS[section][0]
    cfg.required(c.values!=new,'There are no changes to seal.')
    bundle=cfg.encode(dict(reason=reason,values=new,old=signature(cfg.encode(dict(c.values)))))
    out='<h4>Review the seal · '+e(reason)+'</h4><p>Only the changes below will take effect. A revision will be attributed to your account.</p>'+diff(c.values,new)
    out+=start(raw,'apply',signature(bundle))+hidden('bundle',bundle)
    out+='<label>Current password<input type="password" autocomplete="current-password" name="current" maxlength="16" required></label><label class="rf-check"><input type="checkbox" name="confirm" required value="yes"> I approve this revision.</label>'
    return 200,out+seal('Seal and apply')

def route(env,a,query,headers,render,info):
    if not a or not post.owner(a):return 404,render(admin.ROOT,'Page unavailable','')
    if env.get('REQUEST_METHOD') not in ('GET','POST','HEAD'):return 405,''
    c=cfg.current()
    raw=gate.cookie(env,gate.COOKIE)
    if not raw:return 403,''
    section='overview'
    code=200
    try:
        if c.broken:
            raise cfg.Invalid('The vault is unavailable. Writes are paused. Ask the local operator to restore a validated revision.')
        if env['REQUEST_METHOD']=='POST':
            section='vault'
            code,body=proposal(env,raw,a,query,headers)
            if code==303:return code,body
        else:
            pairs=parse_qsl(env.get('QUERY_STRING',''),keep_blank_values=True,max_num_fields=6)
            args=dict(pairs)
            cfg.required(len(args)==len(pairs) and args.keys()<={'section','before','sealed','__read','__enter'})
            section=args.get('section',section)
            cfg.required(section in SECTIONS)
            if section=='overview':body=workshop()
            elif section=='vault':
                before=int(args.get('before',c.revision+1))
                cfg.required(0<before<=c.revision+1)
                body=vault(raw,before)
                if c.revision and args.get('sealed')==str(c.revision):
                    body='<p role="status">Revision '+str(c.revision)+' is in effect.</p>'+body
            else:
                body=guide(section,info)+start(raw,section)
                body+=''.join(control(k,f,c.values[k]) for k,f in cfg.FIELDS.items() if f.section==section)+seal()
                if section=='art':
                    body+='<details><summary>Artwork register and redistribution</summary>'+''.join(admin.row(n,rights+' · '+credit) for n,url,rights,credit in cfg.ART.values())+'</details>'
    except (ValueError,PermissionError,OSError,cfg.Conflict) as exc:
        section='vault'
        code,msg=400,'Unable to read the proposal. Open the workshop and try again.'
        if isinstance(exc,cfg.Invalid):msg=str(exc)
        elif isinstance(exc,PermissionError):code,msg=403,'The seal could not be verified. Reopen the workshop and check your current password.'
        elif isinstance(exc,cfg.Conflict):code,msg=409,'The register has changed. Reopen the workshop and review the latest values.'
        elif isinstance(exc,OSError):code,msg=503,'Storage unavailable. Check the register before trying again.'
        body=f'<p role="alert">{e(msg)}</p><a href="{PATH}">Return to the workshop</a>'
    insignia=f'<div class="rf-mast">{ANVIL}<div><small>{e(cfg.get("realm"))} · Revision {c.revision}</small><h3>{e(SECTIONS[section][0])}</h3></div></div>'
    nav='<nav aria-label="Foundry workshops">'+''.join(f'<a href="{destination(k)}"'+(' aria-current="page"' if section==k else '')+'>'+e(v[0])+'</a>' for k,v in SECTIONS.items())+'</nav>'
    inside=f'<section class="rf ra-wide">{insignia}{nav}<div class="rf-bench">{body}</div></section>'
    import forum_events
    navigation=forum_events.navigation_context('',PATH,a) if mods.enabled('forums') else ('',None,'')
    env['foundry.navigation']=navigation[1:]
    ctx=admin.access(a,navigation[1])
    _,page=admin.frame(PATH,render,ctx,admin.departments(ctx),'Realm Foundry',inside)
    return code,page.replace('</head>','<link rel="stylesheet" href="/login/foundry.css?v=1"></head>',1)

def export(env,a,start):
    permitted=a and post.owner(a) and not cfg.current().broken and env['REQUEST_METHOD'] in ('GET','HEAD')
    b=json.dumps(cfg.portable(cfg.current().values),ensure_ascii=False,indent=2).encode() if permitted else b''
    start('200 OK' if permitted else '404 Not Found',[('Content-Type','application/json'),('Content-Length',str(len(b))),
          ('Content-Disposition','attachment; filename="realm-presentation-v1.json"'),('Cache-Control','private, no-store'),
          ('Vary','Cookie'),('X-Robots-Tag','noindex'),('Referrer-Policy','no-referrer')])
    return [b if env['REQUEST_METHOD']=='GET' else b'']
