"""Offline sanity checks. No database connection or SMTP traffic."""
import os
from pathlib import Path
import tempfile
with tempfile.TemporaryDirectory() as state:
    os.environ['FERNWEH_CONFIG']=str(Path(__file__).with_name('example.toml').resolve())
    os.environ['STATE_DIRECTORY']=state
    import discovery, portal, royal_post, post, letter
    for blank in ('','q=+++','kind=characters&q=&min=4'):
        assert discovery.page(None,blank,portal.CLASSES,portal.RACES).endswith('</form>')
    assert discovery.fields('q=+Jun+',portal.CLASSES,portal.RACES)['q']=='Jun'
    assert 'No matches' in discovery.page(lambda *_: [],'q=Absent',portal.CLASSES,portal.RACES)
    assert portal.route('/account/',{'REQUEST_METHOD':'POST'},())[0]==403
    assert not post.LIVE
    assert royal_post.deliver('verification','test','guest@example.org','subject','body')=='disabled'
    msg=royal_post.compose('guest@example.org',letter.SUBJECT,*letter.letter('Guest','#'))
    assert msg.is_multipart()
    a=dict(id=1,username='Example',created=None)
    db=post.connect()
    post.LIVE=True  # exercise only the SQLite state machine
    def apply(now,**kw):
        with db:return post.update(db,a,kw,now)
    _,(_,token)=apply(1000,action='save',email='guest@example.org',rev='0')
    assert post.check(post.row(db,a),token,4600).startswith('Expired')
    assert not apply(1010,action='resend',rev='1')[1]
    _,(_,new)=apply(1200,action='resend',rev='1')
    assert apply(1201,action='verify',token=token)[0].startswith('Invalid')
    assert apply(1202,action='verify',token=new)[0]=='Email verified'
    assert apply(1203,action='verify',token=new)[0].startswith('Invalid')
    db.close()
    print('Offline checks passed')
