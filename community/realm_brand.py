"""Render the existing shell without rewriting articles, member content or script bytes."""
import re
from html import escape
import realm_config as cfg
import realm_modules as mods

def text(k):
    return escape(cfg.get(k))

def art(slot):
    return cfg.ART[cfg.get('art.'+slot)][1]

def theme(env,start):
    styles=[]
    if cfg.get('accent')!='Antique gold':
        color={'Copper':'#efb281','Silver':'#d1e2e2'}[cfg.get('accent')]
        styles.append('html:root{--gold:'+color+'}.ra nav,.ra-panel,.rf-mast{border-color:'+color+'}')
    for slot,selector,tint in [
        ('environment','body:before','linear-gradient(#03130e33,#03120b22 42%,#040807 97%),'),
        ('sky','a.sky','linear-gradient(transparent,#160d3fbf 60%,#0b1123),'),
        ('account','div.personal .hearth,div.personal .first-journey','linear-gradient(90deg,#051d19fe,#0a2d25ea 36%,#04121127 86%),'),
        ('gate','main.guardian','linear-gradient(transparent 31vw,#00120a85 64vw,#031510 100%),'),
        ('ornament','main.guardian h1 a','')]:
        if cfg.get('art.'+slot)!=cfg.SLOTS[slot][1]:
            styles.append(selector+'{background-image:'+tint+'url('+art(slot)+')}')
    b='\n'.join(styles).encode()
    start('200 OK',[('Content-Type','text/css'),('Content-Length',str(len(b))),('Cache-Control','private, no-store')])
    return [b if env['REQUEST_METHOD']=='GET' else b'']

def welcome(home):
    return (home[:home.index('<h2 class="section">The Chronicle</h2>')]+
            '<h2 class="section">'+text('website')+'</h2><p>'+text('description')+'</p>'+
            '<p><a href="/start/">Getting started</a></p>'+home[home.rindex('</article>')+10:])

def shell(page,path):
    realm,site,org=text('realm'),text('website'),text('organization')
    title=text('title') or site
    head,sep,rest=page.partition('</head>')
    if not sep:return page
    head=head.replace(' · Fernweh Realms</title>',' · '+title+'</title>')
    head=head.replace('href="https://fernweh.test/', 'href="'+cfg.ORIGIN+'/')
    head=head.replace('href="/media/seer.webp"','href="'+art('favicon')+'"')
    if cfg.get('accent')!='Antique gold' or any(cfg.get('art.'+s)!=cfg.SLOTS[s][1] for s in ('sky','gate','ornament','account','environment')):
        head+='<link rel="stylesheet" href="/login/realm-theme.css">'
    before,main,after=rest.partition('<main ')
    before=(before.replace('THE FERNWEH DECLARATION','THE '+realm.upper()+' DECLARATION')
            .replace('Fernweh Realms',site).replace('Explore Fernweh','Explore '+realm)
            .replace('src="/media/frame.webp"','src="'+art('emblem')+'"')
            .replace('https://fernweh.test"',text('organization_url')+'"')
            .replace('Curia Regis</a>',org+'</a>')
            .replace('href="/support/"','href="'+text('support')+'"'))
    if cfg.get('art.organization')!='crown':
        before=before.replace('<svg class="icon" aria-hidden="true"><use href="/icons.svg#crown"/></svg>'+org+'</a>',
                              '<img class="icon" src="'+art('organization')+'" alt="">'+org+'</a>',1)
    if cfg.get('community')!='/forums/':
        before=before.replace('href="/forums/">Forums</a>','href="'+text('community')+'">Community</a>',1)
    content,footer,tail=after.rpartition('<footer')
    if not footer:content,tail=after,''
    tail=(tail.replace('https://fernweh.test"',text('organization_url')+'"')
          .replace('Curia Regis</a>',org+'</a>').replace('The Age of Nostalgia',text('footer'))
          .replace('The Fernweh Declaration','The '+realm+' Declaration').replace('Return to Fernweh','Return to '+realm)
          .replace('href="/support/"','href="'+text('support')+'"'))
    original='Fernweh Realms is an independent, noncommercial Curia Regis project.'
    if (org,site)!=('Curia Regis','Fernweh Realms'):
        tail=tail.replace(original,site+' · '+org+'.')
    if cfg.get('credit'):tail=tail.replace('</footer>','<p>'+text('credit')+'</p></footer>',1)
    content=content.replace('>Fernweh</a></strong><span data-realm=', '>'+realm+'</a></strong><span data-realm=')
    content=content.replace('<span>Fernweh</span>Ascension','<span>'+realm+'</span>Ascension')
    if path=='/':
        content=content.replace('<h1>The Burning Crusade Reimagined</h1>','<h1>'+text('headline')+'</h1>',1)
        content=content.replace('<p>Classic gameplay. Modern graphics. A living world.</p>','<p>'+text('subtitle')+'</p>',1)
        if cfg.get('art.hero')!='crossing':
            content=re.sub(r'(<div class="hero frame">)<img [^>]*>',lambda m:m[1]+'<img src="'+art('hero')+'" alt="">',content,count=1)
    if path=='/login/':content=content.replace('Fernweh Realms',site)
    if path.startswith(('/realm/','/realmstatus/')) and cfg.get('zone')!='UTC' and cfg.get('local')!='UTC':
        content=content.replace('<section class="lib rw">','<section class="lib rw"><p>Realm clock · '+text('zone')+'. Calendar days and the time switch use UTC as their reference.</p>',1)
    if path in ('/client/','/account/'):
        content=content.replace('Connect to Fernweh','Connect to '+realm).replace('set realmlist fernweh.test','set realmlist '+cfg.ADDRESS)
    if path=='/account/security/':
        content=content.replace('access to Fernweh Realms.', 'access to '+site+'.')
    if path.startswith(('/guide/','/start/','/extensions/','/support/','/engineering/','/privacy/','/client/')) and not path.startswith('/guide/professions/'):
        # Generated handbooks only. Never apply name substitutions to player messages or forms.
        def prose(m):
            if m[0].startswith('<'):return m[0]
            names={'Fernweh Realms':site,'Fernweh':realm,'Curia Regis':org}
            return re.sub(r'\b(?:Fernweh Realms|Fernweh|Curia Regis)\b',lambda t:names[t[0]],m[0])
        content=re.sub(r'<(?:script|style)\b.*?</(?:script|style)>|<[^>]*>|[^<]+',prose,content,flags=re.S)
    return head+sep+before+main+content+footer+tail

ANCHOR=re.compile(r'<a\b([^>]*?)href="(/[^"]*)"([^>]*)>(.*?)</a>',re.S)
def finish(page,path):
    page=shell(page,path)
    if all(cfg.current().active.values()) and all(cfg.current().deps.get(k) for k in ('milestones','artisan_views')):return page
    if not mods.enabled('ledger'):
        page=re.sub(r'<nav><a href="/guide/professions/">Trades</a>.*?</nav>','<nav><a href="/guide/professions/">Trades</a></nav>',page,flags=re.S)
    if not mods.enabled('media'):
        page=re.sub(r'<section class="box"><h2><svg [^>]*><use href="/icons.svg#picture"/></svg>Featured Artwork</h2>.*?</section>','',page,flags=re.S)
    if not mods.enabled('professions') and mods.enabled('library'):
        page=page.replace('href="/guide/professions/">Professions','href="/database/professions/">Professions')
    if not mods.enabled('news'):
        page=page.replace('<a href="/">News</a>','<a href="/">Home</a>')
    # Keep meaningful prose and character names. Remove inert navigation items.
    def unlink(m):
        dest=m[2]
        if mods.allowed(dest):return m[0]
        if 'sky frame' in m[1]:return ''
        return '<span class="rf-unlinked">'+m[4]+'</span>'
    def prune(fragment):
        if fragment.startswith(('<script','<style','<textarea')):return fragment
        fragment=ANCHOR.sub(unlink,fragment)
        fragment=re.sub(r'<li><span class="rf-unlinked">[^<]*</span></li>','',fragment)
        return re.sub(r'(<nav\b[^>]*>.*?</nav>|<div class="(?:utility|ra-actions)">.*?</div>|<p class="lib">.*?</p>)',
                      lambda m:re.sub(r'<span class="rf-unlinked">(?:<svg.*?</svg>)?[^<]*</span>(?: · )?','',m[0],flags=re.S),fragment,flags=re.S)
    return ''.join(map(prune,re.split(r'(<(?:script|style|textarea)\b.*?</(?:script|style|textarea)>)',page,flags=re.S)))
