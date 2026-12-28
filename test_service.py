import json,socket,subprocess,sys,threading,unittest
from http.client import HTTPConnection
from guest_service import GuestHandler,GuestServer,authority,snapshot,ROOT

HOST='sample-123.sprites.app'
class Web(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s=cls.server=GuestServer(('127.0.0.1',0),GuestHandler)
        s.routes=snapshot()
        s.hosts=frozenset([HOST,'second.example:8080'])
        threading.Thread(target=s.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
    def request(self,path='/data',host=HOST,method='GET'):
        conn=HTTPConnection(*self.server.server_address,timeout=3)
        try:
            conn.request(method,path,headers={'Host':host,'X-Forwarded-Host':HOST})
            r=conn.getresponse()
            return r.status,r.read()
        finally:
            conn.close()
    def test_external(self):
        for h in (HOST.upper(),'second.example:8080'):
            code,raw=self.request(host=h)
            self.assertEqual(code,200)
            g=json.loads(raw)
            self.assertTrue(g['guest'])
            self.assertEqual((g['history'],g['rule'],g['token']),([],None,None))
            self.assertEqual(g['recorded_test']['elapsed_ms'],651)
            self.assertEqual(self.request('/review.json',h),(200,raw))
        self.assertEqual(self.request('/',method='HEAD'),(200,b''))
    def test_denied(self):
        for h in ('wrong.example',HOST+'.evil',HOST+':8080','second.example','127.0.0.1',''):
            for method in ('GET','POST'):
                self.assertEqual(self.request('/approve',h,method),(403,b''))
        for m in ('POST','PUT','DELETE','OPTIONS','PATCH','TRACE'):
            for path in ('/approve','/reopen','/infer','/data'):
                self.assertEqual(self.request(path,method=m),(405,b''))
    def test_duplicate(self):
        with socket.create_connection(self.server.server_address,timeout=3) as s:
            s.sendall(f'GET / HTTP/1.1\r\nHost: {HOST}\r\nHost: {HOST}\r\n\r\n'.encode())
            self.assertIn(b'403',s.recv(100))
    def test_paths(self):
        for p in ('/../app.py','/%2e%2e/owner_agent.py','//data','/case.sqlite','/owner_agent.py','/recorded-test.json','/data?file=app.py','/infer','/approve','/ui.js/..'):
            self.assertEqual(self.request(p),(404,b''))
    def test_configuration(self):
        for h in ('*','*.example','https://app','a,other','a:0','a:65536','a:443:443','ü.example','0.0.0.0','a.',''):
            with self.assertRaises(ValueError):
                authority(h)
        for args in [['--bind','0.0.0.0'],['--guest','--serve-guest'],['--serve-guest','--bind','0.0.0.0'],['--trusted-host',HOST]]:
            self.assertEqual(subprocess.run([sys.executable,'-B',str(ROOT/'app.py'),*args],capture_output=True,timeout=3).returncode,2)
    def test_direct(self):
        before=self.request()
        status,page=self.request('/sample')
        self.assertEqual(status,200)
        self.assertIn(b'data-direct',page)
        self.assertNotIn(b'Open sample close',page)
        self.assertIn(b'Open sample close',self.request('/')[1])
        self.assertEqual(self.request('/sample',method='HEAD'),(200,b''))
        self.assertEqual(self.request('/sample',host='other.invalid'),(403,b''))
        self.assertEqual(self.request('/sample',method='POST'),(405,b''))
        for path in ('/sample/','/sample?owner=1','//sample','/sample/../data'):
            self.assertEqual(self.request(path),(404,b''))
        self.assertEqual(before,self.request())
