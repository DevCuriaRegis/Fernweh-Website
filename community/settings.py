import os
from pathlib import Path
def check(value,name):
    if not value:raise ValueError(name)

def metadata(name,default):
    try:
        return read_metadata(name,default)
    except (ValueError,OSError,TypeError,RecursionError):
        import logging
        logging.getLogger(__name__).warning('Unavailable local %s catalog',name)
        return default

def read_metadata(name,default):
    path=Path(os.environ['FERNWEH_CONFIG']).parent/'packs'/(name+'.json')
    if not path.exists():return default
    import json
    if path.is_symlink() or path.stat().st_size>32000000:raise ValueError('Check optional '+name+' pack')
    value=json.loads(path.read_text())
    check(type(value)==type(default) and (set(default)<=set(value) if isinstance(default,dict) else len(value)==len(default)),name+' data shape')
    if isinstance(default,dict):
        check(all(type(value[k])==type(v) for k,v in default.items()),name+' keys')
    else:check(all(type(a)==type(b) for a,b in zip(value,default)),name+' entries')
    return value

