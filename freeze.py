"""Independent synthetic statement authoring. All money in USD cents."""
import json, hashlib
from pathlib import Path
rows=[]
answers={}
def sample(shop,month,gross,tax,sales,delivery,fee,expected,paid,start,buy,credit,end,cogs,wages,burden,labor,rent,royalty,profit):
    key=shop+'-'+month
    def add(kind,**fields):
        rows.append(dict(id=key+'-'+kind,store=shop,period=month,currency='USD',source=kind,**fields))
    add('pos',gross=gross,tax=tax,included_delivery=delivery)
    add('platform',batch=key,gross=delivery,cost=fee,due='2026-'+('11' if month.endswith('10') else '12')+'-03')
    for i,(day,value) in enumerate(paid):
        add('bank'+str(i),batch=key,date=day,amount=value)
    add('invoice',vendor='Flake Orchard',schema='items/1',label='CLOUD CURD 8L' if shop=='Mallow Pier' else 'base mix',amount=buy)
    add('credit',amount=credit)
    add('inventory',opening=start,ending=end)
    add('payroll',gross=wages,employer=burden)
    add('lease',fixed=rent)
    add('contract',bps=500,base='net sales')
    answers[key]=dict(sales=sales,platform=fee,cogs=cogs,payroll=labor,occupancy=rent,franchise=royalty,operating_profit=profit,expected=expected)
sample('Mallow Pier','2026-10',4320011,320001,4000010,600000,120000,480000,[('2026-10-30',310000),('2026-11-02',170000)],400000,1250025,-5025,445000,1200000,1100000,110000,1210000,420000,200001,850009)
sample('Mallow Pier','2026-11',3888000,288000,3600000,550000,110000,440000,[('2026-12-01',440000)],445000,1080000,-10000,415000,1100000,990000,99000,1089000,420000,180000,701000)
sample('Frostbell Hill','2026-10',3240000,240000,3000000,400000,80000,320000,[('2026-11-01',307500)],300000,950000,-20000,330000,900000,800000,80000,880000,360000,150000,None)
sample('Frostbell Hill','2026-11',3456000,256000,3200000,450000,90000,360000,[('2026-11-30',360000)],330000,970000,-10000,340000,950000,850000,85000,935000,360000,160000,705000)
for name,obj in [('statements',rows),('answers',answers)]:
    path=Path(name+'.json')
    path.write_text(json.dumps(obj,indent=2)+'\n')
    print(hashlib.sha256(path.read_bytes()).hexdigest(),path)
