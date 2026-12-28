"""Offline Gemini contract tests. No real provider or connector operations."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import owner_agent as a

PATH='/v1/gateway/fixture'
def envelope(**changes):
    p=a.evidence()
    text=a.encode(dict(dict(category='inventory_purchase',evidence=p['evidence'],scope_digest=a.digest(p)),**changes))
    return {'modelVersion':a.GEMINI,'candidates':[{'finishReason':'STOP','content':{'role':'model','parts':[{'text':text}]}}]}

class Gemini(unittest.TestCase):
    def setUp(self):
        self.addCleanup(patch.stopall)
        self.net=patch.object(a.http.client,'HTTPConnection').start()
        self.cli=patch.object(a.subprocess,'run').start()
        self.cli.return_value=SimpleNamespace(stdout=a.encode({'match':'connected','connector':{'gateway_base_url':'http://sprite.internal'+PATH}}))
        self.response=self.net.return_value.getresponse.return_value
        self.response.status=200
        self.response.read.return_value=a.encode(envelope()).encode()

    def test_disabled(self):
        for kwargs in [{},{'gemini':True},{'no_billing':True}]:
            self.assertEqual(a.run(PATH,**kwargs)['stage'],'policy')
        self.net.assert_not_called()
        self.cli.assert_not_called()

    def test_mock_transport(self):
        result=a.run(PATH,gemini=True,no_billing=True)
        self.assertEqual(result['status'],'owner_review_required')
        self.assertEqual(self.cli.call_args.args[0],['/.sprite/bin/sprite-env','connectors','find','gemini'])
        self.cli.assert_called_once()
        self.net.return_value.request.assert_called_once()
        method,path,raw,headers=self.net.return_value.request.call_args.args
        self.assertEqual((method,path),('POST',PATH+'/v1beta/models/gemini-3.1-flash-lite:generateContent'))
        self.assertEqual(headers,{'Content-Type':'application/json'})
        request=a.parse(raw)
        self.assertEqual(set(request),{'contents','generationConfig'})
        self.assertEqual(request['generationConfig']['responseMimeType'],'application/json')
        self.assertNotIn('amount',a.encode(request))
        self.assertEqual((result['model_attempts'],result['model_calls']),(1,1))

    def test_stubs(self):
        result=a.run(None,gemini=True,stub=lambda _:envelope())
        self.assertEqual(result['proposal'],a.evidence())
        self.assertEqual((result['mode'],result['stub_calls'],result['model_calls']),('simulated',1,0))
        self.assertIsNone(result['elapsed_ms'])
        self.net.assert_not_called()
        self.cli.assert_not_called()

    def test_invalid_choices(self):
        for changes in [dict(category='needs_review'),dict(category='approve'),dict(evidence='wrong'),
                        dict(scope_digest='old'),dict(amount=999)]:
            result=a.run(None,gemini=True,stub=lambda _:envelope(**changes))
            self.assertEqual(result['status'],'held')
            self.assertIsNone(result['proposal'])

    def test_blocked_or_tool(self):
        tool=envelope()
        tool['candidates'][0]['content']['parts'][0]['functionCall']={}
        stopped=envelope()
        stopped['candidates'][0]['finishReason']='MAX_TOKENS'
        for body in [tool,stopped,{},dict(envelope(),modelVersion='other'),
                     dict(envelope(),promptFeedback={'blockReason':'SAFETY'})]:
            self.assertEqual(a.run(None,gemini=True,stub=lambda _:body)['status'],'held')

    def test_no_fallback(self):
        self.response.status=429
        r=a.run(PATH,gemini=True,no_billing=True)
        self.assertEqual((r['status'],r['model_attempts'],r['model_calls']),('held',1,0))
        self.net.return_value.request.assert_called_once()
        self.cli.assert_called_once()

    def invoke(self):
        import io
        with patch('sys.argv',['owner_agent.py','--owner-live-free-once',
                 '--gemini-no-billing-verified','--gateway-path',PATH]),patch('sys.stdout',new_callable=io.StringIO) as output:
            status=a.main()
            return status,a.parse(output.getvalue())

    def test_pinned_cli(self):
        code,r=self.invoke()
        self.assertEqual((code,r['status']),(0,'owner_review_required'))
        self.cli.assert_called_once_with(['/.sprite/bin/sprite-env','connectors','find','gemini'],
            capture_output=True,check=True,timeout=4,stdin=a.subprocess.DEVNULL,
            env={'PATH':'/usr/local/bin:/usr/bin:/bin'})

    def test_discovery_diagnostics(self):
        for exc,label in [(FileNotFoundError('REDACT'),'executable_missing'),
                          (a.subprocess.CalledProcessError(1,'REDACT'),'nonzero_exit'),
                          (a.subprocess.TimeoutExpired('REDACT',4),'timeout')]:
            self.cli.side_effect=exc
            code,r=self.invoke()
            self.assertEqual((code,r['diagnostic'],r['model_attempts']),(2,'discovery_'+label,0))
            self.assertNotIn('REDACT',a.encode(r))
        self.net.assert_not_called()

    def test_response_diagnostics(self):
        for status,body,label in [(429,b'REDACT','http_429'),(200,b'REDACT','gateway_invalid_json'),
                                  (200,b'{}','response_invalid_or_unavailable'),
                                  (200,a.encode(envelope(evidence='REDACT')).encode(),'validation_invalid_or_unavailable')]:
            self.response.status=status
            self.response.read.return_value=body
            code,r=self.invoke()
            self.assertEqual((code,r['diagnostic'],r['model_attempts']),(2,label,1))
            self.assertNotIn('REDACT',a.encode(r))

class Manifest(unittest.TestCase):
    def test_frozen_manifest(self):
        from manifest_check import verify
        from ledger import ROOT
        raw=(ROOT/'source-manifest.json').read_bytes()
        self.assertEqual(verify(raw)['status'],'matched')
        for bad in [raw.replace(b'37',b'38'),raw+b'extra',b'']:
            with self.assertRaises(ValueError):
                verify(bad)
