"""Offline verification of one synthetic source manifest. No network capability."""
import hashlib
import sys
from ledger import Sample, encode, digest

def expected():
    rows,receipt=Sample().receive()
    return (encode(dict(version=1,origin='synthetic',file='statements.json',
                        sha256=receipt['sha256'],rows=len(rows),
                        row_ids=digest(sorted(r['id'] for r in rows))))+'\n').encode()

def verify(raw):
    if raw!=expected():
        raise ValueError('Source manifest mismatch')
    return {'status':'matched','manifest_sha256':hashlib.sha256(raw).hexdigest(),
            'model_calls':0,'origin':'synthetic'}

if __name__=='__main__':
    try:
        print(encode(verify(sys.stdin.buffer.read(1025))))
    except ValueError:
        print(encode({'status':'held'}))
        raise SystemExit(2)
