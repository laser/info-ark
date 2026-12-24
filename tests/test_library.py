"""Fast local checks. Use make library-verify for full file digests."""
import gzip
import http.client
import json
import math
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import offline_library as lib
from unittest.mock import patch


@unittest.skipUnless((lib.ROOT/'.venv/bin/omlx').is_file(),'MLX launcher')
class LibraryCommand(unittest.TestCase):
    def test_shell_completion(self):
        import workstation
        for cmd in ('library', 'library/'):
            with patch.object(lib, 'serve') as serve:
                workstation.main([cmd])
                serve.assert_called_once_with()
        for url in ('http://127.0.0.1:18742/#map', 'http://127.0.0.1:18743/'):
            self.assertIn(url, workstation.HELP)


@unittest.skipUnless(all(lib.mbtiles(s).exists() for s in lib.STATES), 'Run make library-install first')
class Library(unittest.TestCase):
    def setUp(self):
        server=ThreadingHTTPServer((lib.HOST,0),partial(lib.Handler,directory=lib.LIB))
        server.wiki=None
        self.server=server
        Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def get(self,path,expected=200):
        client=http.client.HTTPConnection(*self.server.server_address,timeout=5)
        try:
            client.request('GET',path,headers={'Host':f'{lib.HOST}:{lib.PORT}'})
            r=client.getresponse()
            self.assertEqual(r.status,expected,path)
            return r.read()
        finally:
            client.close()

    def test_shelf(self):
        self.assertIn(b'Field library',self.get('/'))
        catalog=json.loads(self.get('/catalog'))
        self.assertEqual(len(catalog['pdf']),sum(1 for folder in ('reference','manuals') for _ in (lib.LIB/folder).glob('*.pdf')))
        for p in catalog['pdf']:
            self.assertTrue(self.get('/'+p).startswith(b'%PDF'))
        self.assertIn('javascript',catalog['docs'])
        self.assertIn('python~3.12',catalog['docs'])
        self.get('/../cache/pi/auth.json',404)
        self.get('/sources/git/info-ark.bundle',404)

    def test_city_tiles(self):
        for state,city in zip(lib.STATES,['Sacramento','Phoenix','Reno','Portland']):
            places=json.loads(self.get(f'/maps/{state}-shortbread-1.0.json'))
            _,lng,lat,*_=next(p for p in places if p[0]==city)
            n=2**13
            x=int((lng+180)*n/360)
            y=int(n*(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2)
            raw=gzip.decompress(self.get(f'/tiles/{state}/13/{x}/{y}.pbf'))
            self.assertIn(b'streets',raw)
            self.assertIn(b'street_labels',raw)
