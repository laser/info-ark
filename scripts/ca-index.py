"""Build static offline search files. Street ranges are separate from address points."""
import json, subprocess
from xml.etree import ElementTree
from pathlib import Path
import duckdb as db

cache = Path('cache/lib')
dest = Path('library/maps/ca')
db.execute("set extension_directory='cache/lib/duckdb'; install spatial; load spatial; set threads=6")
db.execute("""create table counties as select NAME county, GEOID code, geom
              from st_read('/vsizip/cache/lib/counties.zip') where STATEFP='06'""")
counties = dict(db.execute('select code,county from counties order by code').fetchall())
assert len(counties)==58
for code, county in counties.items():
    target = cache/'tiger'/f'{code}.parquet'
    if target.exists():continue
    db.execute(f"""copy (
        select '{code}' as code, FULLNAME street, unnest([ZIPL,ZIPR]) zip,
            unnest([try_cast(LFROMHN as int),try_cast(RFROMHN as int)]) lo,
            unnest([try_cast(LTOHN as int),try_cast(RTOHN as int)]) hi,
            unnest([PARITYL,PARITYR]) parity,
            round(st_x(st_startpoint(geom)),6) x1, round(st_y(st_startpoint(geom)),6) y1,
            round(st_x(st_endpoint(geom)),6) x2, round(st_y(st_endpoint(geom)),6) y2
        from st_read('/vsizip/cache/lib/tiger/tl_2025_{code}_addrfeat.zip')
        where FULLNAME is not null
    ) to '{target}.part' (format parquet)""")
    target.with_suffix('.parquet.part').replace(target)
    print(county,flush=True)

if not (cache/'points.parquet').exists():
    release='2026-12-16.0'
    root='https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/'
    url=root+'?list-type=2&prefix=release/'+release+'/theme=addresses/type=address/'
    listing=ElementTree.fromstring(subprocess.check_output(['curl','-fsSL','--retry','5',url]))
    urls=[root+k.text for k in listing.findall('{*}Contents/{*}Key') if k.text.endswith('.parquet')]
    if len(urls)!=64:raise RuntimeError('Incomplete Overture release. Restore the offline map index from backup.')
    db.execute("install httpfs; load httpfs")
    db.execute("""copy (select street,number,postcode,postal_city,address_levels,
                  bbox.xmin as x,bbox.ymin as y,sources[1].dataset as dataset
                  from read_parquet(?) where bbox.xmin between -124.5 and -114.1
                  and bbox.ymin between 32.5 and 42.02 and country='US')
                  to 'cache/lib/points.part' (format parquet)""",[urls])
    (cache/'points.part').replace(cache/'points.parquet')

# Overture names county feeds directly, except for the National Address Database.
db.execute("""create table points as
 select distinct trim(street) street, trim(number) as number, left(postcode,5) zip,
 coalesce(postal_city,address_levels[2].value,'') city,round(x,6) x,round(y,6) y,code
 from 'cache/lib/points.parquet' p join counties c
 on dataset='us/ca/'||replace(lower(county),' ','_')
 where street<>'' and number<>''""")
db.execute("""insert into points
 select distinct trim(street),trim(number),left(postcode,5),coalesce(postal_city,''),round(x,6),round(y,6),code
 from (select * from 'cache/lib/points.parquet' where dataset='National Address Database'
 and address_levels[1].value='CA' and street<>'' and number<>'') p
 join counties c on st_intersects(c.geom,st_point(x,y))""")
assert db.execute('select count(distinct code) from points').fetchone()==(58,)
db.execute("copy points to 'cache/lib/ca-points.parquet' (format parquet)")
dest.mkdir(parents=True,exist_ok=True)
(dest/'counties.json').write_text(json.dumps(counties,indent=2)+'\n')
