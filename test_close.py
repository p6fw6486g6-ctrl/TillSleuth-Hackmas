import unittest,tempfile
from ledger import *
A='Mallow Pier'
B='Frostbell Hill'
O='2026-10'
N='2026-11'
class Check(unittest.TestCase):
    def setUp(self):
        self.rows,self.receipt=Sample().receive()
        self.rule=close(self.rows,A,O)['proposal']
        self.db=database(':memory:')
        self.addCleanup(self.db.close)
        self.assertEqual(ingest(self.db,self.rows),37)
    def test_frozen(self):
        for line in (ROOT/'SHA256SUMS').read_text().splitlines():
            sha,name=line.split()
            self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),sha)
        self.assertEqual(len({r['id'] for r in self.rows}),37)
        for r in self.rows:
            self.assertEqual(r['id'],'-'.join(r[k] for k in ('store','period','source')))
        for key,expected in json.loads((ROOT/'answers.json').read_text()).items():
            case=close(self.rows,key[:-8],key[-7:],self.rule)
            self.assertEqual({k:case[k] for k in expected},expected)
            self.assertEqual(case['complete'],expected['operating_profit'] is not None)
            for item in case['rows']:
                self.assertEqual(item['sha256'],digest(item['row']))
    def test_cash(self):
        c=close(self.rows,A,O,self.rule)
        self.assertEqual((c['included'],c['actual'],c['gap'],c['status']),(600000,480000,0,'Matched • split settlement'))
        pending=close(self.rows,A,O,self.rule,asof='2026-11-01')
        self.assertEqual((pending['status'],pending['gap']),('Pending settlement',170000))
        c=close(self.rows,B,O)
        self.assertEqual((c['gap'],c['status']),(12500,'Suspected short pay'))
    def test_retry(self):
        self.assertEqual(ingest(self.db,self.rows),0)
        with self.assertRaises(ValueError):
            ingest(self.db,[dict(self.rows[0],id='new'),dict(self.rows[0],gross=1)])
        self.assertEqual(len(all_rows(self.db)),37)
    def test_missing(self):
        for source in ['inventory','payroll','contract','lease','invoice','platform','pos','bank0','credit']:
            c=close([r for r in self.rows if r['source']!=source],B,N)
            self.assertFalse(c['complete'])
            self.assertIsNone(c['operating_profit'])
        self.assertFalse(close(self.rows,A,N,self.rule,'CAD')['complete'])
    def test_reuse(self):
        cold=close(self.rows,A,N)
        learned=close(self.rows,A,N,self.rule)
        self.assertEqual(cold['digest'],learned['digest'])
        self.assertEqual((cold['metrics']['label_reviews'],learned['metrics']['label_reviews']),(1,0))
        for update in [dict(schema='items/2'),dict(vendor='Other'),dict(label='CLOUD CURD 8l'),dict(currency='CAD')]:
            rows=[dict(r,**update) if r['id']==A+'-'+N+'-invoice' else r for r in self.rows]
            self.assertFalse(close(rows,A,N,self.rule)['complete'])
        rows=[dict(r,label='CLOUD CURD 8L') if r['store']==B and r['source']=='invoice' else r for r in self.rows]
        self.assertFalse(close(rows,B,N,self.rule)['complete'])
        for rule in [dict(self.rule,version=2),dict(self.rule,action='run')]:
            self.assertFalse(close(self.rows,A,N,rule)['complete'])
        self.rows[0]['gross']+=1
        self.assertFalse(close(self.rows,A,N,self.rule)['complete'])
    def test_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.sqlite'
            db=database(path)
            ingest(db,self.rows)
            token=pack(db,self.receipt)['token']
            decide(db,'approve',token)
            db.close()
            db=database(path)
            self.assertEqual(active(db),self.rule)
            decide(db,'reopen',pack(db,self.receipt)['token'])
            with self.assertRaises(ValueError):
                decide(db,'approve',token)
            self.assertIsNone(active(db))
            db.close()
    def test_unknown(self):
        with self.assertRaises(NotImplementedError):
            NativeSprites().receive()
        self.rows[0]['tax']=None
        self.assertFalse(close(self.rows,A,O,self.rule)['complete'])
        self.rows[0]['tax']=1.0
        with self.assertRaises(ValueError):
            close(self.rows,A,O,self.rule)
    def test_actual_settlement_labels(self):
        for store,month,book,cash,gap,label in [
            (A,O,600000,480000,0,'Matched • split settlement'),
            (A,N,550000,440000,0,'Matched'),
            (B,O,400000,307500,12500,'Suspected short pay'),
            (B,N,450000,360000,0,'Matched')]:
            c=close(self.rows,store,month,self.rule)
            self.assertEqual((c['included'],c['actual'],c['gap'],c['status']),(book,cash,gap,label))
        rows=[dict(r,date='2026-12-05') if r['id']==A+'-'+N+'-bank0' else r for r in self.rows]
        before=close(rows,A,N,self.rule,asof='2026-12-04')
        after=close(rows,A,N,self.rule)
        self.assertEqual((before['status'],before['operating_profit']),('Suspected short pay',None))
        self.assertEqual((after['status'],after['operating_profit']),('Matched • late settlement',701000))
    def test_partial_statements(self):
        for source,field in [('payroll','gross'),('inventory','ending'),('invoice','amount'),('contract','base'),('platform','cost')]:
            rows=[dict(r,**{field:None}) if r['source']==source else r for r in self.rows]
            case=close(rows,B,N)
            self.assertFalse(case['complete'])
            self.assertIsNone(case['operating_profit'])
        extra=dict(self.rows[-1],id='unexpected',source='miscellaneous')
        self.assertFalse(close(self.rows+[extra],B,N)['complete'])
    def test_guest_data(self):
        decide(self.db,'approve',pack(self.db,self.receipt)['token'])
        guest=pack(self.db,self.receipt,True)
        self.assertEqual((guest['token'],guest['rule'],guest['history']),(None,None,[]))
        self.assertFalse(guest['cases'][2]['complete'])
        self.assertTrue(guest['cases'][3]['complete'])
    def test_measured_comparison(self):
        cold=pack(self.db,self.receipt)
        decide(self.db,'approve',cold['token'])
        warm=pack(self.db,self.receipt)
        left,right=warm['cold'],warm['cases'][2]
        self.assertEqual(left,cold['cases'][2])
        self.assertEqual(left['rows'],right['rows'])
        self.assertNotEqual(cold['cases'][0]['digest'],left['digest'])
        self.assertEqual(left['metrics'],dict(rows=9,label_reviews=1,matches=0,model_calls=0,connector_calls=0))
        self.assertEqual(right['metrics'],dict(rows=9,label_reviews=0,matches=1,model_calls=0,connector_calls=0))
        self.assertEqual((left['operating_profit'],right['operating_profit']),(None,701000))
        self.assertEqual(len(warm['history']),1)
        self.assertIsNone(warm['changed']['applied'])
        self.assertFalse(warm['changed']['complete'])
    def test_near_trace(self):
        decide(self.db,'approve',pack(self.db,self.receipt)['token'])
        report=pack(self.db,self.receipt)
        near=report['near']
        actual=report['cases'][2]
        changed=[b['row']['id'] for a,b in zip(actual['rows'],near['rows']) if a!=b]
        self.assertEqual(changed,['Mallow Pier-2026-11-invoice'])
        self.assertEqual(near['proposal']['scope']['label'],'CLOUD CURD 9L')
        self.assertIsNone(near['applied'])
        self.assertIsNone(near['operating_profit'])
        self.assertFalse(near['complete'])
        self.assertTrue(actual['complete'])
        self.assertIsNone(report['preview'])
    def test_preview_isolation(self):
        before=self.db.total_changes
        g=pack(self.db,self.receipt,guest=True)
        self.assertEqual(g['preview']['digest'],g['cold']['digest'])
        self.assertEqual(g['preview']['metrics']['matches'],1)
        self.assertFalse(g['near']['complete'])
        self.assertFalse(g['cases'][2]['complete'])
        self.assertEqual(before,self.db.total_changes)
        self.assertIsNone(active(self.db))
    def test_scope_scenarios(self):
        decide(self.db,'approve',pack(self.db,self.receipt)['token'])
        for guest in (False,True):
            r=pack(self.db,self.receipt,guest)
            for key in ('other_store','changed','near'):
                hold=r[key]
                self.assertFalse(hold['complete'])
                self.assertIsNone(hold['operating_profit'])
                self.assertIsNone(hold['applied'])
                self.assertEqual(hold['metrics']['model_calls'],0)
            self.assertEqual(r['other_store']['store'],B)
            self.assertEqual(r['other_store']['proposal']['scope']['label'],'CLOUD CURD 8L')
            self.assertTrue(r['cases'][3]['complete'])
            self.assertEqual(r['recorded_test']['model_calls'],1)
            self.assertEqual((r['preview'] if guest else r['cases'][2])['metrics']['matches'],1)
