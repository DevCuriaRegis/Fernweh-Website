"""Session entrance shared by Fernweh HTML responses only."""
from html import escape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode
import secrets
from collections import OrderedDict
from threading import Lock

ROOT = Path(__file__).parent
PANEL = (ROOT/'declaration.html').read_text()
STYLE = '<style>'+(ROOT/'declaration.css').read_text()+'</style>'
SCRIPT = '<script>'+(ROOT/'declaration.js').read_text()+'</script>'
COOKIE = '__Host-fernweh-declaration=v1'
# Single-use GET form for script-free entry. Refreshing a bookmarked response
# cannot grant acceptance in a different session. No visitor data is stored.
tokens = OrderedDict()
lock = Lock()


def wrap(page, env, path):
    args = dict(parse_qsl(env.get('QUERY_STRING','')))
    accepted = COOKIE in [p.strip() for p in env.get('HTTP_COOKIE','').split(';')]
    review = args.get('__read')=='1'
    headers = []
    token = secrets.token_urlsafe(18)
    with lock:
        if env['REQUEST_METHOD']=='GET' and tokens.pop(args.get('__enter',''),False):
            accepted=True
            headers.append(('Set-Cookie', COOKIE+'; Path=/; Secure; SameSite=Lax'))
        tokens[token]=True
        if len(tokens)>4096:
            tokens.popitem(last=False)
    show = review or not accepted
    if show:
        page=page.replace('<noscript><meta http-equiv="refresh" content="10"></noscript>','')
    fields = {k:args[k] for k in ('q','section','member','class','rank','sort','page','roster','results','kind','faction','race','min','max','guild','bracket','rating','top','dir') if k in args and path.startswith('/armory/')}
    if path.startswith(('/news/','/patches/')) and 'page' in args:fields['page']=args['page'][:6]
    if path=='/account/characters/recovery/' and 'character' in args:fields['character']=args['character'][:12]
    if path.startswith('/guide/professions/'):
        fields={k:args[k][:9] for k in ('p','goal','start','recipe','item') if k in args and args[k].isascii() and args[k].isdigit()}
    inputs = ''.join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k,v in fields.items())
    panel = PANEL.replace('@HIDDEN@',' data-review' if review else '' if show else ' hidden')
    panel = panel.replace('@TOKEN@',token).replace('@PATH@',escape('/'+quote_path(path))).replace('@FIELDS@',inputs)
    href = escape('?'+urlencode(dict(fields,__read='1')))
    link = f' · <a id="read-declaration" href="{href}">The Fernweh Declaration</a>'
    page = page.replace('<a href="/privacy/">Privacy</a> · <a href="/legal/">Legal</a>', '<a href="/privacy/">Privacy</a> · <a href="/legal/">Legal</a>'+link)
    if 'id="read-declaration"' not in page:
        page=page.replace('</footer>',link+'</footer>')
    start = '<body>'+panel+'<div id="realm-pages"'+(' inert' if show else '')+'>'
    page=page.replace('</head>',STYLE+'</head>',1).replace('<body>',start,1)
    return page.replace('</body>','</div>'+SCRIPT+'</body>',1),headers


def quote_path(path):
    from urllib.parse import quote
    return quote(path.lstrip('/'))
