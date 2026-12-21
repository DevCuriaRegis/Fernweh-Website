import settings
from html import escape
import re
SUBJECT=f'{settings.site["name"]} · Verify your email address'
def letter(name,link):
    plain=f"""{settings.site["name"]} | The Royal Post

Greetings, {name}!

Verify your email address within one hour. Sign in to the account that requested this letter and confirm the change.
{link}

If you did not request this, ignore this letter. Never share this link or your password.
Support: {settings.mail['reply']}

{settings.site["name"]}
Knowledge. Creation. Preservation."""
    body=f'''<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#071f1c;padding:18px 6px"><tr><td align="center">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;border:4px double #bf9953;background:#f7e6bd;color:#412814;font:17px/1.55 Georgia,serif">
<tr><td align="center" style="background:#103b32;color:#f4d08a;padding:23px 8px;border-bottom:3px ridge #c09951">
<div style="font:12px Georgia,serif;letter-spacing:3px;color:#e6bd73">◆　THE ROYAL POST　◆</div>
<div style="font:small-caps bold 34px Georgia,serif;color:#ffe2a0">{settings.site["name"]}</div>━━━ ❦ ━━━</td></tr>
<tr><td style="padding:24px 8%;color:#422916;font:17px/1.55 Georgia,serif">
<strong>Greetings, {escape(name)}!</strong><br><br>
We received a request to bind this address to your Fernweh account. Sign in to the account that requested this letter, then confirm the address on the next page.
<div style="text-align:center;padding:26px 0"><a href="{escape(link)}" style="display:inline-block;background:#11473a;border:3px double #d7b05f;color:#ffdf97;text-decoration:none;font:bold 17px Georgia,serif;padding:13px 17px">Verify Email Address</a></div>
<strong>This seal expires in one hour.</strong> You can request another letter under My Account → Email.<br><br>
If you did not request this change, ignore this letter. Never share this link or your password.<br>
<a style="color:#165443" href="mailto:{settings.mail['reply']}">{settings.mail['reply']}</a><br><br>
<i>With honour,</i><br><strong>{settings.site["name"]}</strong></td></tr>
<tr><td align="center" style="background:#103b32;color:#ebcb88;font:small-caps 15px Georgia,serif;padding:16px">Knowledge. Creation. Preservation.</td></tr></table></td></tr></table>'''
    return plain,body

def preview(name):
    rules=[]
    def convert(m):
        rules.append('.gate-account .postpreview .l%d{%s}'%(len(rules),m[1]))
        return 'class="l%d"'%(len(rules)-1)
    html=re.sub('style="([^"]+)"',convert,letter(name,'#preview')[1])
    return '<div id="preview" class="postpreview">'+html+'</div>', ''.join(rules)
