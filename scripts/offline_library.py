"""Serve only the reference collection and its web assets on loopback."""
import functools
import json
import re
import signal
import sqlite3
from socketserver import TCPServer
import subprocess
from contextlib import closing
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
LIB=ROOT/'library'
WEB=ROOT/'config/library'
STATES=('california','arizona','nevada','oregon')
HOST='127.0.0.1'
PORT=18742
WIKI=18743

class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally does a reverse DNS lookup even for 127.0.0.1.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


@functools.lru_cache(maxsize=4)
def mbtiles(state):
    return LIB/'maps'/f'{state}-shortbread-1.0.mbtiles'

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def end_headers(self):
        self.send_header('Content-Security-Policy',"default-src 'self'; connect-src 'self'; worker-src blob:; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        super().end_headers()

    def data(self,body,typ='application/json',gzip=False):
        self.send_response(200)
        self.send_header('Content-Type',typ)
        if gzip:self.send_header('Content-Encoding','gzip')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') not in (f'{HOST}:{PORT}',f'localhost:{PORT}'):
            return self.send_error(403)
        path=urlsplit(self.path).path
        if path=='/':
            html=(WEB/'index.html').read_text()
            if not (LIB/'tools/maplibre-gl.js').exists():
                html=html.replace('<script defer src="/tools/maplibre-gl.js"></script>','').replace('<link rel="stylesheet" href="/tools/maplibre-gl.css">','')
            return self.data(html.encode(),'text/html; charset=utf-8')
        if path=='/catalog':
            items=[str(p.relative_to(LIB)) for cat in ['reference','manuals'] for p in sorted((LIB/cat).glob('*.pdf'))]
            docs=[p.parent.name for p in sorted((LIB/'programming').glob('*/db.json'))]
            return self.data(json.dumps(dict(pdf=items,docs=docs,home=getattr(self.server,'home',False),
                    maps=all(mbtiles(s).is_file() and mbtiles(s).with_suffix('.json').is_file() for s in STATES),
                    addresses=(LIB/'maps/ca/ranges/counts.json').exists() and (LIB/'maps/ca/points/counts.json').exists(),
                    wiki=self.server.wiki is not None and self.server.wiki.poll() is None)).encode())
        match=re.fullmatch(r'/tiles/([a-z]+)/(\d{1,2})/(\d{1,6})/(\d{1,6})\.pbf',path)
        if match and match[1] in STATES:
            z,x,y=map(int,match.groups()[1:])
            if z>14 or max(x,y)>=2**z:return self.send_error(404)
            db=mbtiles(match[1])
            if not db.exists():return self.send_error(404)
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)) as con:
                row=con.execute('select tile_data from tiles where zoom_level=? and tile_column=? and tile_row=?',(z,x,2**z-y-1)).fetchone()
            if not row:
                self.send_response(204)
                self.end_headers()
                return
            return self.data(row[0],'application/vnd.mapbox-vector-tile',row[0][:2]==b'\x1f\x8b')
        return super().do_GET()

    def translate_path(self,path):
        path=urlsplit(path).path
        if path in ['/', '/app.js','/style.css']:
            return str(WEB/('index.html' if path=='/' else path[1:]))
        file=Path(super().translate_path(path)).resolve()
        if file.is_relative_to(LIB) and file.is_file() and file.suffix in ('.pdf','.json','.js','.css','.pbf','.txt','.zip'):
            return str(file)
        return str(WEB/'missing')

def serve(with_wiki=True):
    signal.signal(signal.SIGTERM,lambda *_:exit(0))
    with LocalServer((HOST,PORT),functools.partial(Handler,directory=LIB)) as server:
        server.home=not with_wiki
        server.wiki=None
        zim=next((LIB/'wikipedia').glob('*.zim'),None)
        binary=next((LIB/'tools').glob('kiwix-tools_*/kiwix-serve'),None)
        if with_wiki and zim and binary:
            server.wiki=subprocess.Popen([binary,'-i',HOST,'-p',str(WIKI),'-b',zim],cwd=LIB)
        print(f'Library    http://{HOST}:{PORT}/')
        print(f'Maps       http://{HOST}:{PORT}/#map')
        if server.wiki:
            print(f'Wikipedia  http://{HOST}:{WIKI}/')
        print('Keep this terminal open. Press Ctrl+C to stop.',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.wiki and server.wiki.poll() is None:
                server.wiki.terminate()
                server.wiki.wait(15)
