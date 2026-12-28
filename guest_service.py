import artwork
"""Private reverse-proxy backend. Only frozen guest bytes enter the request loop."""
from socketserver import TCPServer
from contextlib import closing
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from types import MappingProxyType
import re
from ledger import ROOT,Sample,database,ingest,pack,encode

def authority(value):
    name,sep,port=value.partition(':')
    if (not value.isascii() or len(name)>253 or name=='0.0.0.0' or
        any(not re.fullmatch('[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?',x)
            for x in name.split('.')) or
        sep and (not re.fullmatch('[1-9][0-9]{0,4}',port) or int(port)>65535)):
        raise ValueError('Exact hostname with optional literal port required')
    return value.lower()

def sample_page():
    intro=(ROOT/'index.html').read_text()
    before,body=intro.split('<main id="main">',1)
    after=body.split('</main>',1)[1]
    return (before+'<main id="main" data-direct><p role="status">Opening October’s sample close…</p>'
            +'<a href="/">Back to introduction</a></main>'+after)

def snapshot():
    rows,receipt=Sample().receive()
    with closing(database(':memory:')) as db:
        ingest(db,rows)
        db.execute('PRAGMA query_only=ON')
        report=pack(db,receipt,guest=True)
    if not report['guest'] or report['token'] or report['rule'] or report['history']:
        raise RuntimeError('Guest isolation check failed')
    payload=('application/json',encode(report).encode())
    return MappingProxyType({**{k:('image/png',artwork.read(n)) for k,n in artwork.GUEST.items()},'/sample':('text/html',sample_page().encode()),'/':('text/html',(ROOT/'index.html').read_bytes()),
        '/ui.js':('text/javascript',(ROOT/'ui.js').read_bytes()),
        '/data':payload,'/review.json':payload})

class GuestHandler(BaseHTTPRequestHandler):
    timeout=8
    def log_message(self,*args):
        pass
    def send_error(self,code,*args,**kwargs):
        self.reply(code)
    def reply(self,code,mime='text/plain',body=b''):
        self.close_connection=True
        self.send_response_only(code)
        self.send_header('Connection','close')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Content-Type',mime if mime=='image/png' else mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
        if code==405:
            self.send_header('Allow','GET, HEAD')
        if code==200 and self.path=='/review.json':
            self.send_header('Content-Disposition','attachment; filename="TillSleuth-review.json"')
        self.end_headers()
        if body and self.command=='GET':
            self.wfile.write(body)
    def parse_request(self):
        if not super().parse_request():
            return False
        hosts=self.headers.get_all('Host',[])
        if len(hosts)!=1 or not hosts[0].isascii() or hosts[0].lower() not in self.server.hosts:
            self.reply(403)
        elif self.command not in ('GET','HEAD'):
            self.reply(405)
        elif self.requestline.split()[1]!=self.path or self.path not in self.server.routes:
            self.reply(404)
        else:
            return True
        return False
    def do_GET(self):
        self.reply(200,*self.server.routes[self.path])
    do_HEAD=do_GET

class GuestServer(ThreadingHTTPServer):
    def server_bind(self):
        # Avoid HTTPServer's reverse DNS lookup on the bind address.
        TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address

def serve(bind,hosts):
    allowed=frozenset(authority(h) for h in hosts)
    if not allowed or bind not in ('0.0.0.0','127.0.0.1'):
        raise ValueError('Missing guest deployment boundary')
    routes=snapshot()
    with GuestServer((bind,8080),GuestHandler) as server:
        server.hosts=allowed
        server.routes=routes
        print('Read-only guest ready on port 8080',flush=True)
        server.serve_forever()
