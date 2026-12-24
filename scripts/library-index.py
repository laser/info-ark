"""Build derivative reading and search files. Only the builder needs extra packages."""
import gzip,json,math,sqlite3,sys
from pathlib import Path

root=Path('library')
def places(file):
    import mapbox_vector_tile
    with sqlite3.connect(file.as_uri()+'?mode=ro',uri=True) as db:
        if db.execute('pragma quick_check').fetchone()!=('ok',):raise ValueError(file)
        found={}
        query='select zoom_level,tile_column,tile_row,tile_data from tiles where zoom_level in (7,9,10)'
        for z,x,y,raw in db.execute(query):
            n=2**z
            layer=mapbox_vector_tile.decode(gzip.decompress(raw)).get('place_labels')
            if not layer:continue
            for feat in layer['features']:
                props=feat['properties']
                if props['kind'] not in ('state_capital','city','town','village','hamlet','suburb','island','locality'):continue
                name=props.get('name_en') or props.get('name')
                if not name or feat['geometry']['type']!='Point':continue
                u,v=feat['geometry']['coordinates']
                lon=(x+u/layer['extent'])/n*360-180
                lat=math.degrees(math.atan(math.sinh(math.pi*(2*(y+v/layer['extent'])/n-1))))
                found[name,round(lon,2),round(lat,2)]=[name,round(lon,5),round(lat,5),props['kind'],int(props.get('population',0))]
    result=sorted(found.values(),key=lambda x:-x[-1])
    print(file.name,len(result),result[:2],flush=True)
    file.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':
    for p in sorted((root/'maps').glob('*.mbtiles')):
        if len(sys.argv)==1 or p.name.startswith(sys.argv[1]):
            places(p.resolve())
