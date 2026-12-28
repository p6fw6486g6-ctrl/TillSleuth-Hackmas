import unittest
from unittest.mock import patch
import owner_agent as agent
from ledger import *

class Recorded(unittest.TestCase):
    def test_binding(self):
        p=agent.evidence()
        r=recorded_test(p)
        self.assertEqual(set(r),set('mode model model_attempts model_calls elapsed_ms origin evidence category status stage stub_calls scope_digest request_digest response_digest'.split()))
        self.assertEqual(r['scope_digest'],digest(p))
        self.assertEqual(r['request_digest'],digest(agent.gemini_payload(p)))
        self.assertEqual(r['response_digest'],'4c6a739efb7b018bfa3805ee1101a20a3dca13fbff81f2c6aff57609d029838f')
        self.assertEqual((r['evidence'],r['model'],r['category']),(p['evidence'],agent.GEMINI,'inventory_purchase'))
        self.assertEqual((r['model_attempts'],r['model_calls'],r['elapsed_ms'],r['stub_calls']),(1,1,651,0))
    def test_fail_closed(self):
        p=agent.evidence()
        self.assertIsNone(recorded_test(dict(p,version=2)))
        altered=dict(recorded_test(p),status='approved',extra='unexpected')
        with patch.object(Path,'read_text',return_value=encode(altered)):
            self.assertIsNone(recorded_test(p))
    def test_no_authority(self):
        db=database(':memory:')
        self.addCleanup(db.close)
        rows,receipt=Sample().receive()
        ingest(db,rows)
        for guest in (True,False):
            a=pack(db,receipt,guest)
            with patch('ledger.recorded_test',return_value=None):
                b=pack(db,receipt,guest)
            self.assertEqual(a.pop('recorded_test')['status'],'owner_review_required')
            self.assertIsNone(b.pop('recorded_test'))
            self.assertEqual(a,b)
            self.assertFalse(a['cases'][0]['complete'])
            self.assertIsNone(active(db))
    def test_art_completion_inputs(self):
        db=database(':memory:')
        self.addCleanup(db.close)
        rows,receipt=Sample().receive()
        ingest(db,rows)
        for approved in (False,True):
            if approved:
                decide(db,'approve',pack(db,receipt)['token'])
            reports=pack(db,receipt)
            for case in reports['cases']+[reports[k] for k in ('cold','near','changed','other_store')]:
                self.assertEqual(case['complete'],not case['issues'] and type(case['operating_profit']) is int)
