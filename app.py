import artwork
from ledger import active
from http.server import HTTPServer,BaseHTTPRequestHandler
from ledger import ROOT,database,Sample,ingest,pack,decide,encode

class Handler(BaseHTTPRequestHandler):
    def respond(self,body,mime,download=False):
        self.send_response(200)
        self.send_header('Content-Type',mime if mime=='image/png' else mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        if download:
            self.send_header('Content-Disposition','attachment; filename="TillSleuth-review.json"')
        self.end_headers()
        self.wfile.write(body if isinstance(body,bytes) else body.encode())

    def do_GET(self):
        if self.headers.get('Host')!=self.server.host:
            return self.send_error(403)
        if self.path in artwork.GUEST:
            return self.respond(artwork.read(artwork.GUEST[self.path]),'image/png')
        if self.path==artwork.CHERRY and not self.server.guest and active(self.server.db):
            return self.respond(artwork.read(artwork.LAYERS[-1]),'image/png')
        if self.server.guest and self.path=='/sample':
            from guest_service import sample_page
            return self.respond(sample_page(),'text/html')
        if self.path in ('/','/ui.js'):
            page=self.path=='/'
            self.respond((ROOT/('index.html' if page else 'ui.js')).read_text(),'text/html' if page else 'text/javascript')
        elif self.path in ('/data','/review.json'):
            report=pack(self.server.db,self.server.receipt,self.server.guest)
            if self.path=='/review.json':
                report['token']=None
            self.respond(encode(report),'application/json',self.path=='/review.json')
        else:
            self.send_error(404)

    def do_POST(self):
        if (self.server.guest or self.headers.get('Host')!=self.server.host or self.headers.get('Origin')!='http://'+self.server.host
            or self.path not in ('/approve','/reopen') or self.headers.get('Content-Length')!='64'):
            return self.send_error(403)
        try:
            decide(self.server.db,self.path[1:],self.rfile.read(64).decode())
        except ValueError:
            return self.send_error(409)
        self.path='/data'
        self.do_GET()

def start(path='case.sqlite',port=8371,guest=False):
    server=HTTPServer(('127.0.0.1',port),Handler)
    server.host='127.0.0.1:'+str(server.server_port)
    server.guest=guest
    server.db=database(':memory:' if guest else path)
    rows,server.receipt=Sample().receive()
    ingest(server.db,rows)
    if guest:
        server.db.execute('PRAGMA query_only=ON')
    print('http://'+server.host,flush=True)
    server.serve_forever()

if __name__=='__main__':
    import argparse
    from guest_service import authority,serve
    parser=argparse.ArgumentParser(allow_abbrev=False)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--guest',action='store_true')
    modes.add_argument('--serve-guest',action='store_true')
    parser.add_argument('--bind',choices=('127.0.0.1','0.0.0.0'))
    parser.add_argument('--trusted-host',action='append',type=authority)
    args=parser.parse_args()
    if args.serve_guest:
        if not args.bind or not args.trusted_host:
            parser.error('--serve-guest requires --bind and at least one --trusted-host')
        serve(args.bind,args.trusted_host)
    elif args.bind or args.trusted_host:
        parser.error('Deployment options require --serve-guest')
    else:
        start(port=8372 if args.guest else 8371,guest=args.guest)
