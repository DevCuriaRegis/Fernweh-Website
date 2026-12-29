from html import escape
import re
import gate, realm_config as config

# Title, text, button
SEALS = {
'community':('Community correspondence','Your notification center has updates. Sign in to read them. Manage email subscriptions under Community preferences.','Visit notifications'),
'welcome': ('Welcome to Fernweh Realms', 'Beyond the Guardian Gate, the road is yours. You may play now. To secure your way back, sign in and confirm this address within one hour.', 'Verify your email address'),
'verify': ('Verify Your Email Address', 'One last seal belongs on your record. Sign in to the requesting account and confirm this address within one hour.', 'Verify address'),
'verified': ('Email Verification Successful', 'The keeper has sealed your record. You can now recover your account name and password through the Guardian Gate.', ''),
'reset': ('Recover Your Password', 'A request to reset your game and website password reached the Gate. Choose a new password within 30 minutes. The seal opens once.', 'Choose a new password'),
'names': ('Recover Your Account Name', 'The following account names bear the seal of this address. Keep this letter private.', ''),
'password': ('Your Password Has Changed', 'Your game and website password changed. We signed out all website sessions. Existing game connections may continue.', ''),
'replace': ('Confirm Your New Email Address', 'Sign in to the requesting account and confirm within one hour. The previous address remains in place until then.', 'Confirm new address'),
'changed': ('Your Email Address Has Changed', 'A replacement address was verified. This mailbox can no longer recover that account.', ''),
'alert': ('Account Security Notification', 'A request to replace your verified email reached the Royal Post. Until confirmation, your present address remains in force.', ''),
'login': ('Account Security Notification', 'The Guardian Gate recorded a successful website sign-in. Review active sessions under Account Security.', '')
}
VERIFY=('welcome','verify','replace')

def name():
    return config.get('letter') or config.get('website')

def subject(kind):
    return SEALS[kind][0].replace('Fernweh Realms',name())

def letter(kind,link='',names=()):
    _,body,button=SEALS[kind]
    title=subject(kind)
    artwork=config.ART[config.get('art.gate')][1]
    if names:body+=' '+', '.join(names)
    caution='Use the Guardian Gate to sign in. Never share a password.' if kind=='community' else ('If you did not request this, ignore this letter. Never share a seal or password.' if button or kind=='names'
             else 'If you do not recognize this activity, secure your account and contact support immediately.')
    plain='\n\n'.join(filter(None,[name()+'  •  The Royal Post',title,body,button,link,caution,config.REPLY,config.get('organization')+'\n'+config.get('motto')]))
    action=f'<a href="{escape(link)}" style="display:inline-block;background:#11473a;border:3px double #d7b05f;color:#ffdf97;text-decoration:none;font:bold 17px Georgia,serif;padding:13px 17px">{button}</a>' if button else '◆　❦　◆'
    html=f'''<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#071f1c;padding:18px 6px"><tr><td align="center">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;border:4px double #bf9953;background:#f7e6bd;color:#412814;font:17px/1.55 Georgia,serif">
<tr><td align="center" style="background:#103b32;color:#f4d08a;padding:23px 8px;border-bottom:3px ridge #c09951">
<div style="font:12px Georgia,serif;letter-spacing:3px;color:#e6bd73">◆　THE ROYAL POST　◆</div>
<div style="font:small-caps bold 34px Georgia,serif;color:#ffe2a0">{escape(name())}</div><img src="{gate.ORIGIN}{artwork}" width="480" alt="The Guardian Gate" style="display:block;width:100%;max-width:480px;height:auto"></td></tr>
<tr><td style="padding:24px 8%;color:#422916;font:17px/1.55 Georgia,serif">
<strong>{escape(title)}</strong><br><br>{escape(body)}
<div style="text-align:center;padding:26px 0">{action}</div>
{escape(caution)}<br>
<a style="color:#165443" href="mailto:{escape(config.REPLY)}">{escape(config.REPLY)}</a><br><br>
<i>With honour,</i><br><strong>{escape(config.get('organization'))}</strong></td></tr>
<tr><td align="center" style="background:#103b32;color:#ebcb88;font:small-caps 15px Georgia,serif;padding:16px">{escape(config.get('motto'))}</td></tr></table></td></tr></table>'''
    return plain,html

def preview(kind):
    rules=[]
    def convert(m):
        if m[1].startswith('display:block'):return 'class="post-art"'
        if m[1].startswith('color:#165443'):return 'class="l8"'
        if m[1].startswith('background:#103b32;color:#ebcb88'):return 'class="l9"'
        rules.append('.gate-account .postpreview .l%d{%s}'%(len(rules),m[1]))
        return 'class="l%d"'%(len(rules)-1)
    html=re.sub('style="([^"]+)"',convert,letter(kind,'#preview' if SEALS[kind][2] else '',('Wayfarer',) if kind=='names' else ())[1])
    return '<div class="postpreview">'+html+'</div>', ''.join(rules)
