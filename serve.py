"""Fixed guest payloads. Run as one process behind a managed HTTPS edge."""
import argparse
import asyncio
from collections import deque
from hashlib import sha256
from pathlib import Path
import re
from types import MappingProxyType

# Populated at build time. The HTTP handler never opens paths.
FILES = {}
LIMIT=16
RATE=120
SECONDS=10
DEADLINE=5

def authority(host):
    name,sep,port=host.partition(':')
    if (not name.isascii() or len(name)>253 or name=='0.0.0.0' or
        any(not re.fullmatch('[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',s)
            for s in name.split('.')) or
        sep and (not re.fullmatch('[1-9][0-9]{0,4}',port) or int(port)>65535)):
        raise ValueError('Exact hostname required')
    return host.lower()

def load():
    root=Path(__file__).resolve().parent
    routes={}
    for path,(file,mime,expected) in FILES.items():
        item=root/file
        if item.is_symlink() or not item.is_file():
            raise ValueError('Invalid payload')
        body=item.read_bytes()
        if sha256(body).hexdigest()!=expected:
            raise ValueError('Content mismatch')
        routes[path]=(mime,body)
    if len(routes)!=10:
        raise ValueError('Build the snapshot first')
    return MappingProxyType(routes)

def respond(status,mime='text/plain',body=b'',head=False,download=False):
    headers=[f'HTTP/1.1 {status}', 'Connection: close', f'Content-Length: {len(body)}',
             'Content-Type: '+mime+('' if mime=='image/png' else '; charset=utf-8'),
             'Cache-Control: '+('private, max-age=600' if mime=='image/png' else 'no-store'),
             'X-Content-Type-Options: nosniff','Referrer-Policy: no-referrer',
             'X-Frame-Options: DENY',
             "Content-Security-Policy: default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"]
    if status.startswith('405'):
        headers.append('Allow: GET, HEAD')
    if download:
        headers.append('Content-Disposition: attachment; filename="TillSleuth-review.json"')
    return ('\r\n'.join(headers)+'\r\n\r\n').encode()+(b'' if head else body)

def reply(raw,hosts,routes):
    lines=raw[:-4].split(b'\r\n')
    bad=respond('400 Bad Request')
    if len(lines)>65 or any(re.search(rb'[^ -~]',line) for line in lines):
        return bad
    match=re.fullmatch(rb'([A-Z]+) (/[^ ]*) HTTP/1\.[01]',lines[0])
    if not match:
        return bad
    method,path=(s.decode() for s in match.groups())
    host=[]
    lengths=[]
    for line in lines[1:]:
        key,sep,val=line.partition(b':')
        if not sep or not re.fullmatch(rb'[a-zA-Z0-9_-]+',key):
            return bad
        key=key.lower()
        if key==b'host':
            host.append(val.strip().lower().decode())
        if key==b'content-length':
            lengths.append(val.strip())
        if key in (b'transfer-encoding',b'expect',b'upgrade'):
            return bad
    if len(host)!=1 or host[0] not in hosts:
        return respond('403 Forbidden')
    if method not in ('GET','HEAD'):
        return respond('405 Method Not Allowed')
    if lengths and lengths!=[b'0']:
        return bad
    if path not in routes:
        return respond('404 Not Found')
    return respond('200 OK',*routes[path],head=method=='HEAD',download=path=='/review.json')

class Gate:
    def __init__(self,hosts,routes):
        self.hosts=frozenset(hosts)
        self.routes=routes
        self.active=0
        self.starts=deque()

    async def handle(self,reader,writer):
        now=asyncio.get_running_loop().time()
        while self.starts and now-self.starts[0]>=SECONDS:
            self.starts.popleft()
        if self.active>=LIMIT:
            writer.write(b'HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nRetry-After: 10\r\nContent-Length: 0\r\n\r\n')
            writer.close()
            return
        self.active+=1
        busy=len(self.starts)>=RATE
        if not busy:
            self.starts.append(now)
        try:
            async with asyncio.timeout(DEADLINE):
                raw=await reader.readuntil(b'\r\n\r\n')
                writer.write(respond('503 Service Unavailable') if busy else reply(raw,self.hosts,self.routes))
                await writer.drain()
        except asyncio.LimitOverrunError:
            writer.write(respond('431 Request Header Fields Too Large'))
        except (TimeoutError,OSError,asyncio.IncompleteReadError):
            writer.transport.abort()
        finally:
            writer.close()
            self.active-=1

async def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--trusted-host',type=authority,action='append',required=True)
    parser.add_argument('--bind',choices=['127.0.0.1','0.0.0.0'],default='127.0.0.1')
    args=parser.parse_args()
    gate=Gate(args.trusted_host,load())
    async with await asyncio.start_server(gate.handle,args.bind,8080,limit=16384,backlog=16) as server:
        print('Guest ready',flush=True)
        await server.serve_forever()

if __name__=='__main__':
    asyncio.run(main())
