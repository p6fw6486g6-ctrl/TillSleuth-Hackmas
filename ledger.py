"""Local synthetic close engine. One monthly statement per source except deposits."""
import hashlib,json,sqlite3
from datetime import date
from pathlib import Path
from typing import Protocol,TypedDict,Literal

ROOT=Path(__file__).parent
def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'))
def digest(x):
    return hashlib.sha256(encode(x).encode()).hexdigest()

class Transfer(Protocol):
    def receive(self)->tuple[list[dict],dict]: ...
class Sample:
    def receive(self):
        data=(ROOT/'statements.json').read_bytes()
        sha=hashlib.sha256(data).hexdigest()
        if sha!=(ROOT/'SHA256SUMS').read_text().split()[0]:
            raise ValueError('Fixture changed')
        return json.loads(data),dict(origin='synthetic',sha256=sha,native=False)
class NativeSprites:
    def receive(self):
        raise NotImplementedError('Native transfer and receipt verification unavailable')
class Proposal(TypedDict):
    action:Literal['include_in_purchases']
    scope:dict
    effective:str
    version:int
    evidence:str
    review_digest:str
class Reviewer(Protocol):
    def propose(self,row:dict,scope:dict,review_digest:str)->Proposal: ...
class Deterministic:
    def propose(self,row,scope,review_digest):
        return Proposal(action='include_in_purchases',scope=scope,effective=row['period'],
                        version=1,evidence=row['id'],review_digest=review_digest)

def database(path='case.sqlite'):
    db=sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, action TEXT, body TEXT,
      at TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    return db

def ingest(db,rows):
    added=0
    with db:
        for row in rows:
            body=encode(row)
            if db.execute('INSERT OR IGNORE INTO evidence VALUES(?,?)',(row['id'],body)).rowcount:
                added+=1
            elif db.execute('SELECT body FROM evidence WHERE id=?',(row['id'],)).fetchone()[0]!=body:
                raise ValueError('Conflicting row '+row['id'])
    return added

def all_rows(db):
    return [json.loads(x) for x, in db.execute('SELECT body FROM evidence ORDER BY id')]

def group(rows,store,period,currency):
    return sorted([r for r in rows if (r['store'],r['period'],r['currency'])==
                   (store,period,currency)],key=lambda r:r['id'])

def proposal(rows):
    r=next((r for r in rows if r['source']=='invoice'),None)
    if not r or r['label']=='base mix' or r['schema']!='items/1':
        return None
    scope={k:r[k] for k in ('store','currency','vendor','schema','label','source')}
    return Deterministic().propose(r,scope,digest(rows))

def compatible(rule,p,rows):
    if not rule or not p or rule['effective']>p['effective']:
        return False
    origin=group(rows,rule['scope']['store'],rule['effective'],rule['scope']['currency'])
    return rule==proposal(origin) and rule['scope']==p['scope']

def close(rows,store,period,rule=None,currency='USD',asof='2026-12-05'):
    selected=group(rows,store,period,currency)
    s={r['source']:r for r in selected}
    if len(selected)!=len(s):
        raise ValueError('Duplicate monthly source')
    issues=[]
    required={'pos','platform','invoice','credit','inventory','payroll','lease','contract','bank0'}
    for name in s.keys()-required:
        if not (name.startswith('bank') and name[4:].isdigit()):
            issues.append('Unknown source')
    for name in sorted(required-s.keys()):
        issues.append('Missing '+name)
    fields={'pos':('gross','included_delivery'), 'platform':('batch','gross','cost','due'),
            'invoice':('vendor','schema','label','amount'), 'credit':('amount',),
            'inventory':('opening','ending'), 'payroll':('gross','employer'),
            'lease':('fixed',),'contract':('bps','base')}
    for r in selected:
        name=r['source']
        needed=fields.get(name,('amount','batch','date') if name.startswith('bank') else ())
        if any(r.get(k) in (None,'') for k in needed):
            issues.append('Incomplete '+name)
            del s[name]
            continue
        for k in ('gross','tax','included_delivery','cost','opening','ending','employer','amount','fixed','bps'):
            if k=="tax" and r.get(k) is None:
                continue
            if k in r and (type(r[k])!=int or (r[k]>0 if r['source']=='credit' else r[k]<0)):
                raise ValueError('Invalid integer or sign '+r['id'])
    p=proposal(selected)
    reused=compatible(rule,p,rows)
    if 'invoice' in s:
        if s['invoice']['schema']!='items/1':
            issues.append('Changed invoice schema • manual review')
        elif p and not reused:
            issues.append('Unknown supplier label')
    result=dict(store=store,period=period,currency=currency,asof=asof,issues=issues,
                rows=[dict(row=r,sha256=digest(r)) for r in selected],digest=digest(selected),
                proposal=None if reused else p,applied=rule if reused else None,
                metrics=dict(rows=len(selected),label_reviews=int(bool(p and not reused)),
                             matches=int(reused),model_calls=0,connector_calls=0))
    pos=s.get('pos',{})
    plat=s.get('platform',{})
    if pos and pos.get('tax') is None:
        issues.append('Unknown sales tax')
    sales=pos['gross']-pos['tax'] if pos and pos.get('tax') is not None else None
    if plat and pos and (plat['gross']!=pos['included_delivery'] or
                         sales is not None and not 0<=plat['gross']<=sales):
        issues.append('Delivery inclusion mismatch')
    if plat:
        banks=[r for k,r in s.items() if k.startswith('bank')]
        if any(r['batch']!=plat['batch'] for r in banks) or plat['cost']>plat['gross']:
            issues.append('Check payout batch or cost')
        posted=[r for r in banks if r['batch']==plat['batch'] and date.fromisoformat(r['date'])<=date.fromisoformat(asof)]
        expected=plat['gross']-plat['cost']
        actual=sum(r['amount'] for r in posted)
        gap=expected-actual
        status='Matched'
        if gap:
            status=('Pending settlement' if date.fromisoformat(asof)<=date.fromisoformat(plat['due'])
                    else 'Suspected short pay') if gap>0 else 'Excess deposit'
            issues.append(status)
        elif any(date.fromisoformat(r['date'])>date.fromisoformat(plat['due']) for r in posted):
            status='Matched • late settlement'
        elif len(posted)>1:
            status='Matched • split settlement'
        result.update(expected=expected,actual=actual,gap=gap,status=status,due=plat['due'],
                      included=plat['gross'])
    fee=s.get('contract')
    royalty=None
    if fee and sales is not None:
        if fee['base']!='net sales' or fee['bps']>10000:
            issues.append('Unknown contract')
        else:
            royalty=(sales*fee['bps']+5000)//10000
    inv=s.get('inventory')
    pay=s.get('payroll')
    cogs=None
    if inv and 'invoice' in s and 'credit' in s and s['invoice']['schema']=='items/1' and (not p or reused):
        cogs=inv['opening']+s['invoice']['amount']+s['credit']['amount']-inv['ending']
        if cogs<0:
            issues.append('Check inventory')
    lines=dict(sales=sales,platform=plat.get('cost'),cogs=cogs,
               payroll=pay['gross']+pay['employer'] if pay else None,
               occupancy=s.get('lease',{}).get('fixed'),franchise=royalty)
    if any(v is None for v in lines.values()) and not issues:
        issues.append('Incomplete statement')
    profit=None if issues else sales-lines['platform']-cogs-lines['payroll']-lines['occupancy']-royalty
    result.update(lines,complete=not issues,operating_profit=profit)
    return result

def active(db):
    last=db.execute('SELECT action,body FROM events ORDER BY seq DESC LIMIT 1').fetchone()
    return json.loads(last[1]) if last and last[0]=='approve' else None

def review_token(db,p):
    return digest([p,db.execute("SELECT count(*) FROM events").fetchone()[0]])

def decide(db,action,token):
    with db:
        db.execute('BEGIN IMMEDIATE')
        rows=all_rows(db)
        report=close(rows,'Mallow Pier','2026-10')
        p=report['proposal']
        if action not in ('approve','reopen') or not p or report['issues']!=['Unknown supplier label'] or token!=review_token(db,p):
            raise ValueError('Stale or invalid review')
        if (active(db)==p)==(action=='approve'):
            return
        db.execute('INSERT INTO events(action,body) VALUES(?,?)',(action,encode(p)))

def recorded_test(proposal):
    # Display only. Never an input to close(), active() or decide().
    try:
        record=json.loads((ROOT/'recorded-test.json').read_text())
        if digest(record)=='20ddd49711886326c159999da8b2617f21803932139675f19c4a4baa91529e02' and digest(proposal)==record['scope_digest']:
            return record
    except (OSError,ValueError,RecursionError):
        pass
    return None

def pack(db,receipt,guest=False):
    rows=all_rows(db)
    rule=None if guest else active(db)
    cases=[close(rows,shop,m,rule) for m in ('2026-10','2026-11') for shop in ('Mallow Pier','Frostbell Hill')]
    changed=[dict(r,schema='items/2') if r['period']=='2026-11' and r['source']=='invoice' else r for r in rows]
    cold=close(rows,'Mallow Pier','2026-11')
    near=[dict(r,label='CLOUD CURD 9L') if r['id']=='Mallow Pier-2026-11-invoice' else r for r in rows]
    example=cases[0]['proposal'] if guest else rule
    other=[dict(r,label='CLOUD CURD 8L') if r['id']=='Frostbell Hill-2026-11-invoice' else r for r in rows]
    preview=close(rows,'Mallow Pier','2026-11',example) if guest else None
    return dict(other_store=close(other,'Frostbell Hill','2026-11',example),
                recorded_test=recorded_test(cases[0]['proposal'] or cases[0]['applied']),
                scenario_mode='hypothetical October approval' if guest else 'current owner state',
                preview=preview,near=close(near,'Mallow Pier','2026-11',example),
                receipt=receipt,cases=cases,rule=rule,guest=guest,
                token=None if guest else review_token(db,cases[0]['proposal'] or rule),
                cold=cold,changed=close(changed,'Mallow Pier','2026-11',example),
                history=[] if guest else [dict(seq=n,action=a,rule=json.loads(b),utc=t) for n,a,b,t in db.execute('SELECT * FROM events ORDER BY seq')])
