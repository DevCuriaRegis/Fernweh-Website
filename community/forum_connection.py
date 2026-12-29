def portal_connection():
    import pymysql
    import realm_config
    if realm_config.PORTABLE:
        # Matching v0.3 restricted adapter. Never fall back to the original installation.
        return pymysql.connect(**portable_connection(),charset='utf8mb4',autocommit=True,
                              connect_timeout=2,read_timeout=3,write_timeout=3,
                              cursorclass=pymysql.cursors.DictCursor)
    raise RuntimeError("Explicit portal configuration required")


def portable_connection():
    """Only the deployment supplies these options. No public override enters this function."""
    import os, re, tomllib
    from pathlib import Path
    with open(os.environ['FERNWEH_CONFIG'],'rb') as stream:
        db=tomllib.load(stream)['database']
    for key in ('user','portal'):
        if not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,30}',db[key]):
            raise ValueError('Check the local portal binding')
    opts=dict(user=db['user'],database=db['portal'])
    if db.get('socket'):
        opts['unix_socket']=db['socket']
    else:
        if db.get('host')!='127.0.0.1':raise ValueError('Use the local database binding')
        opts.update(host='127.0.0.1',port=int(db['port']))
    if db.get('password_file'):
        opts['password']=Path(db['password_file']).read_text().rstrip('\n')
    return opts
