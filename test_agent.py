"""No real gateway, subprocess discovery or provider traffic in these tests."""
import unittest
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
import owner_agent as a

PIN='/v1/gateway/mock-free'

def reply(text):
    return {'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':text}}]}

class Agent(unittest.TestCase):
    def setUp(self):
        self.p=a.evidence()
        self.choice={'category':'inventory_purchase','evidence':self.p['evidence'],
                     'scope_digest':a.digest(self.p)}
        # Legacy branch enabled only in isolated tests with both transports mocked.
        patch.object(a,'OPENROUTER_ENABLED',True).start()
        self.net=patch.object(a.http.client,'HTTPConnection',side_effect=AssertionError('no network')).start()
        self.cli=patch.object(a.subprocess,'run',side_effect=AssertionError('no discovery')).start()
        self.addCleanup(patch.stopall)

    def test_simulation(self):
        result=a.run(None,stub=lambda request:reply(a.encode(self.choice)))
        self.assertEqual(result['proposal'],self.p)
        self.assertEqual(result['status'],'owner_review_required')
        self.assertEqual((result['model_calls'],result['model_attempts'],result['stub_calls'],result['elapsed_ms'],result['mode']),
                         (0,0,1,None,'simulated'))

    def test_hold(self):
        for update in [dict(category='needs_review'),dict(category='pay'),dict(evidence='other'),
                       dict(scope_digest='old'),dict(amount=1),dict(command='anything')]:
            result=a.run(None,stub=lambda request:reply(a.encode(dict(self.choice,**update))))
            self.assertIsNone(result['proposal'])
            self.assertEqual(result['status'],'held')

    def test_malformed(self):
        for body in [None,{},reply(''),reply('{"category":0,"category":1}'),reply('x'*32769),
                     {'choices':[dict(reply(a.encode(self.choice))['choices'][0],finish_reason='length')]}]:
            result=a.run(None,stub=lambda request:body)
            self.assertEqual(result['status'],'held')
            self.assertIsNone(result['proposal'])

    def test_minimal(self):
        request=a.payload(self.p)
        self.assertEqual(request['model'],'openrouter/free')
        self.assertFalse(request['provider']['allow_fallbacks'])
        self.assertLess(len(a.encode(request)),1024)
        for forbidden in ('payroll','tax','gross','Flake Orchard','Authorization','1250025'):
            self.assertNotIn(forbidden,a.encode(request))

    def test_scope_before_inference(self):
        with patch.object(a,'PIN','invalid'):
            result=a.run(None,stub=lambda x:self.fail('fixture drift'))
        self.assertEqual((result['status'],result['stub_calls']),('held',0))

    def test_path_rejection(self):
        for path in ('https://invalid.example','/v1/gateway/list',PIN+'?query',PIN+'/../x',PIN+'%2f'):
            with self.assertRaises(ValueError):
                a.discovery(path)
        self.cli.assert_not_called()

    def test_discovery_parser(self):
        self.cli.side_effect=None
        for match,url in [('connected','https://invalid.example'+PIN),('restricted','http://sprite.internal'+PIN),
                          ('connected','http://sprite.internal'+PIN+'-other')]:
            self.cli.return_value=SimpleNamespace(stdout=a.encode(dict(match=match,connector=dict(gateway_base_url=url))))
            with self.assertRaises(ValueError):
                a.discovery(PIN)
        self.cli.return_value=SimpleNamespace(stdout=a.encode(dict(match='connected',connector=dict(gateway_base_url='http://sprite.internal'+PIN))))
        self.assertEqual(a.discovery(PIN),PIN+'/api/v1/chat/completions')

    def test_http_contract(self):
        self.net.side_effect=None
        conn=self.net.return_value
        response=conn.getresponse.return_value
        response.status=307
        with self.assertRaises(ValueError):
            a.post(PIN+a.ROUTE,a.payload(self.p))
        conn.request.assert_called_once()
        self.assertEqual(conn.request.call_args.args[3],{'Content-Type':'application/json'})
        self.net.assert_called_once_with('sprite.internal',timeout=12)
        conn.close.assert_called_once()

    def test_gateway_error(self):
        self.cli.side_effect=FileNotFoundError('sensitive text')
        result=a.run(PIN)
        self.assertEqual((result['status'],result['stage'],result['model_calls']),('held','discovery',0))
        self.assertNotIn('sensitive text',a.encode(result))
        self.net.assert_not_called()

    def test_mocked_counter_logic_only(self):
        # Synthetic transport test, never a live receipt.
        self.cli.side_effect=None
        self.cli.return_value=SimpleNamespace(stdout=a.encode(dict(match='connected',connector=dict(gateway_base_url='http://sprite.internal'+PIN))))
        self.net.side_effect=None
        response=self.net.return_value.getresponse.return_value
        response.status=200
        response.read.return_value=a.encode(reply(a.encode(self.choice))).encode()
        with patch.object(a.time,'monotonic_ns',side_effect=[0,55000000]):
            result=a.run(PIN)
        self.assertEqual((result['model_attempts'],result['model_calls'],result['elapsed_ms']),(1,1,55))
        self.assertEqual(result['status'],'owner_review_required')
        self.net.return_value.request.assert_called_once()
