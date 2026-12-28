"""Derive immutable content exclusively from the audited RC3 guest view."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo
import json
from guest_service import snapshot
import artwork

ROOT=Path(__file__).resolve().parent
NAMES={**artwork.GUEST,'/':'index.html','/sample':'sample.html','/ui.js':'ui.js',
       '/data':'data.json','/review.json':'data.json'}

def payloads():
    routes=snapshot()
    if routes.keys()!=NAMES.keys():
        raise ValueError('Route drift')
    pins=json.loads((ROOT/'route-hashes.json').read_text())
    files={}
    table={}
    for path,name in sorted(NAMES.items()):
        mime,body=routes[path]
        digest=sha256(body).hexdigest()
        if digest!=pins[path] or files.setdefault(name,body)!=body:
            raise ValueError('RC3 mismatch '+path)
        table[path]=(name,mime,digest)
    report=json.loads(files['data.json'])
    if (report['guest'] is not True or report['token'] is not None or
        report['rule'] is not None or report['history']!=[]):
        raise ValueError('Invalid guest report')
    template=(ROOT/'serve.py').read_text()
    if template.count('FILES = {}')!=1:
        raise ValueError('Template mismatch')
    files['serve.py']=template.replace('FILES = {}','FILES = '+repr(table)).encode()
    return files

def build(target):
    with ZipFile(target,'w') as out:
        for name,data in sorted(payloads().items()):
            info=ZipInfo(name,(2026,12,27,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            out.writestr(info,data)
    print(sha256(target.read_bytes()).hexdigest(),target.name)

if __name__=='__main__':
    build(ROOT.parent/'TillSleuth-RC3-Guest.zip')
