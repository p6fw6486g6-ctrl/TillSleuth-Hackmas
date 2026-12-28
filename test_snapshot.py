import asyncio
import unittest
from unittest.mock import patch
import serve,artwork
from build_guest import payloads,NAMES
from guest_service import snapshot

class Snapshot(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.files=payloads()
        self.assertEqual(set(self.files),{*artwork.GUEST.values(),'serve.py','index.html','sample.html','ui.js','data.json'})
        self.gate=serve.Gate(['guest.example'],snapshot())
        self.http=await asyncio.start_server(self.gate.handle,'127.0.0.1',0,limit=16384)
        self.port=self.http.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.http.close()
        await self.http.wait_closed()

    async def request(self,path='/',method='GET',host='guest.example',extra=''):
        rd,wr=await asyncio.open_connection('127.0.0.1',self.port)
        wr.write(f'{method} {path} HTTP/1.1\r\nHost: {host}\r\n{extra}\r\n'.encode())
        raw=await asyncio.wait_for(rd.read(),2)
        wr.close()
        headers,body=raw.split(b'\r\n\r\n',1)
        return int(headers.split()[1]),headers,body

    async def test_parity(self):
        for path,name in NAMES.items():
            code,headers,body=await self.request(path)
            self.assertEqual((code,body),(200,self.files[name]))
            self.assertEqual(b'attachment' in headers,path=='/review.json')
            code,headers,body=await self.request(path,'HEAD')
            self.assertEqual((code,body),(200,b''))

    async def test_denials(self):
        for path in [artwork.CHERRY,'/owner_agent.py','/approve','/infer','/reopen','/serve.py','/data.json','/case.sqlite','/../app.py','/%2e%2e/','//data','/sample?owner=1','/sample/','/MANIFEST.sha256']:
            self.assertEqual((await self.request(path))[0],404)
        for method in ('POST','PATCH','DELETE','PUT','OPTIONS','TRACE','CONNECT'):
            self.assertEqual((await self.request('/approve',method))[0],405)
        self.assertEqual((await self.request(host='evil.invalid',extra='X-Forwarded-Host: guest.example\r\n'))[0],403)
        self.assertEqual((await self.request(extra='Host: guest.example\r\n'))[0],403)
        for extra in ('Transfer-Encoding: chunked','Content-Length: 2','Upgrade: websocket','Expect: 100-continue'):
            self.assertEqual((await self.request(extra=extra+'\r\n'))[0],400)
        self.assertEqual((await self.request(extra='X-Test: '+'A'*17000+'\r\n'))[0],431)

    async def test_limit(self):
        clients=[await asyncio.open_connection('127.0.0.1',self.port) for _ in range(serve.LIMIT)]
        try:
            self.assertEqual(self.gate.active,16)
            r,w=await asyncio.open_connection('127.0.0.1',self.port)
            self.assertIn(b'503',await r.readline())
            w.close()
        finally:
            for _,w in clients:
                w.close()

    async def test_global_rate(self):
        with patch.object(serve,'RATE',2):
            for value in ('one','two','three'):
                status=(await self.request(extra='X-Forwarded-For: '+value+'\r\n'))[0]
                self.assertEqual(status,503 if value=='three' else 200)

    async def test_deadline(self):
        with patch.object(serve,'DEADLINE',0.05):
            r,w=await asyncio.open_connection('127.0.0.1',self.port)
            w.write(b'GET / HTTP/1.1\r\n')
            self.assertEqual(await asyncio.wait_for(r.read(),1),b'')
            w.close()
