'use strict'
// Same first-word partition as scripts/ca-shards.py. No address text leaves the browser.
const abbreviations = {
  avenue:'ave',street:'st',boulevard:'blvd',road:'rd',place:'pl',lane:'ln',drive:'dr',
  court:'ct',circle:'cir',terrace:'ter',parkway:'pkwy',highway:'hwy',trail:'trl',
  square:'sq',expressway:'expy',point:'pt',north:'n',south:'s',east:'e',west:'w',
  northeast:'ne',northwest:'nw',southeast:'se',southwest:'sw'
}
function words(text){
  return text.toLowerCase().replace(/[^a-z0-9 ]/g,'').trim().split(/ +/)
}
function normalize(text){
  return words(text).map(w=>abbreviations[w]||w).join(' ')
}
function addressBucket(text){
  const tokens=words(text)
  if(tokens.length>1 && /^(n|s|e|w|ne|nw|se|sw)$/.test(abbreviations[tokens[0]]||tokens[0]))tokens.shift()
  let hash=0
  for(const c of tokens[0])hash=(hash*31+c.charCodeAt(0))%512
  return hash
}
async function searchAddress(text){
  const [,number,rest]=text.match(/^(\d+[a-z]?)\s+(.+)$/i)
  const zip=rest.match(/\b(\d{5})(?:-\d{4})?\s*$/)?.[1]
  const line=rest.replace(/\b\d{5}(-\d{4})?\s*$/,'').trim().replace(/\b(ca|california)$/i,'').trim()
  const [street,...parts]=line.split(',')
  const query=normalize(street), city=normalize(parts.join(' '))
  const bucket=addressBucket(street)
  const [counties,points]=await Promise.all([read('/maps/ca/counties.json'),read('/maps/ca/points/'+bucket+'.json')])
  const results=new Map()
  for(const [name,num,post,town,x,y,code] of points){
    if(num.toLowerCase()!==number.toLowerCase() || (zip && post && post!==zip))continue
    const road=normalize(name), locality=normalize(town)
    if(query!==road && (city || query!==road+' '+locality))continue
    if(city && city!==locality && (locality || !zip || post!==zip))continue
    const label=[num+' '+name,town,post,counties[code]+' County'].filter(Boolean).join(', ')
    results.set(label+x+y,{label,x,y,estimate:false})
  }
  if(results.size || !zip || !/^\d+$/.test(number))return [...results.values()]
  // TIGER gives street segments, not building locations. Require ZIP and explicit selection.
  for(const [name,lo,hi,post,parity,x1,y1,x2,y2,code] of await read('/maps/ca/ranges/'+bucket+'.json')){
    const n=Number(number)
    if(post!==zip || n<Math.min(lo,hi) || n>Math.max(lo,hi) || normalize(name)!==query)continue
    if((parity==='O' && n%2===0)||(parity==='E' && n%2===1))continue
    const f=lo===hi?0.5:(n-lo)/(hi-lo)
    const label='Estimated street segment · '+lo+'–'+hi+' '+name+', '+post+' · '+counties[code]+' County (city unverified)'
    results.set(label,{label,x:x1+f*(x2-x1),y:y1+f*(y2-y1),estimate:true})
  }
  return [...results.values()]
}

const el = id => document.getElementById(id)
const read = async path => {
  const r = await fetch(path)
  if (!r.ok) throw Error('Unavailable locally: ' + path)
  return r.json()
}
const states = {california:[-119.4,37.2,5],arizona:[-111.9,34.4,6],nevada:[-116.7,39,6],oregon:[-120.6,44.1,6]}
const title = s => s[0].toUpperCase()+s.slice(1)
let map, places=[], marker, topics=[], body={}, slug=''
function row(parent, label, action) {
  const b=document.createElement('button')
  b.textContent=label
  b.onclick=action
  el(parent).append(b)
}
function style(state) {
  const src = location.origin
  const layer=(id,type,paint,layout={},minzoom=0)=>({id,type,source:'osm','source-layer':id,paint,layout,minzoom})
  const fill=(id,color)=>layer(id,'fill',{'fill-color':color})
  const line=(id,color,width)=>layer(id,'line',{'line-color':color,'line-width':width})
  const label=(id,fields,size,layout={},minzoom=0)=>layer(id,'symbol',{'text-color':'#1c3843','text-halo-color':'#fffff5','text-halo-width':1.4},
    {'text-field':['coalesce',...fields.map(k=>['get',k]),''],'text-size':size,'text-font':['Open Sans Semibold'],...layout},minzoom)
  const major=['match',['get','kind'],['motorway','trunk','primary'],true,false]
  return {version:8,glyphs:src+'/tools/font/{range}.pbf?font={fontstack}',sources:{osm:{type:'vector',tiles:[src+'/tiles/'+state+'/{z}/{x}/{y}.pbf'],maxzoom:14,attribution:'© OpenStreetMap contributors · Geofabrik'}},layers:[
    {id:'paper',type:'background',paint:{'background-color':'#f3efdf'}},
    fill('land',['match',['get','kind'],['wood','forest','grass','park','nature_reserve','meadow'],'#c2dbb5',['residential','industrial'],'#e7e2d6','#ebecd7']),
    fill('ocean','#a7d6ea'),fill('water_polygons','#a7d6ea'),line('water_lines','#7cbdd8',1.3),
    fill('buildings','#d4ccbf'),line('boundaries','#8c768c',1),
    line('streets',['case',major,'#ce6c38',['==',['get','kind'],'secondary'],'#e9aa53','#b0a597'],
      ['interpolate',['linear'],['zoom'],5,['case',major,1,0.3],10,['case',major,2.3,0.65],15,['case',major,5,2]]),
    label('street_labels',['name','ref'],12,{'symbol-placement':'line'},10),
    label('place_labels',['name'],['match',['get','kind'],['city','state_capital'],16,12],{'symbol-sort-key':['-',['to-number',['get','population'],0]]}),
    label('pois',['name'],11,{},16)]}
}
async function showMap() {
  const s=el('state').value, [lng,lat,zoom]=states[s]
  resetResult()
  places=[]
  el('matches').replaceChildren()
  el('place').value=''
  el('place').placeholder=s==='california'?'CA address, town or coordinates':'Town or latitude, longitude'
  if(!map){
    map=new maplibregl.Map({container:'canvas',center:[lng,lat],zoom,style:style(s),maxZoom:18,minZoom:4,renderWorldCopies:false})
    map.addControl(new maplibregl.NavigationControl())
    map.addControl(new maplibregl.ScaleControl({unit:'imperial'}))
    map.on('move',()=>{const p=map.getCenter();el('coords').textContent=p.lat.toFixed(5)+', '+p.lng.toFixed(5)})
    map.on('click',e=>pin(e.lngLat.lng,e.lngLat.lat,false))
  } else {
    marker?.remove()
    map.setStyle(style(s),{diff:false})
    map.jumpTo({center:[lng,lat],zoom})
  }
  try {
    const p=await read('/maps/'+s+'-shortbread-1.0.json')
    if(s===el('state').value)places=p
  } catch {el('matches').textContent='Map index unavailable for this state.'}
}
function pin(x,y,move=true,zoom=13){
  resetResult()
  marker?.remove()
  marker=new maplibregl.Marker({color:'#a53219'}).setLngLat([x,y]).addTo(map)
  if(move)map.jumpTo({center:[x,y],zoom})
  el('coords').textContent=y.toFixed(5)+', '+x.toFixed(5)
  el('matches').replaceChildren()
}
function match(){
  const q=el('place').value.trim().toLowerCase()
  el('matches').replaceChildren()
  if(!q)return
  const xy=q.split(',').map(Number)
  if(xy.length===2&&Math.abs(xy[0])<85&&Math.abs(xy[1])<=180)
    row('matches','Go to '+q,()=>pin(xy[1],xy[0]))
  for(const [name,x,y,kind] of places.filter(p=>p[0].toLowerCase().startsWith(q)).slice(0,8))
    row('matches',name+' · '+kind.replace('_',' ')+' · '+y.toFixed(2)+', '+x.toFixed(2),()=>{el('place').value=name;pin(x,y)})
}
let revision=0
function resetResult(){
  revision++
  el('result').textContent=''
}
el('place').oninput=()=>{resetResult();match()}
el('go').onclick=async ()=>{
  resetResult()
  const q=el('place').value.trim()
  match()
  if(!/^\d+[a-z]?\s+.+/i.test(q) || /^[-+\d. ]+,\s*[-+\d. ]+$/.test(q)){
    const first=el('matches').firstElementChild
    if(first)first.click()
    else el('result').textContent='No matching place. Try a town or latitude, longitude.'
    return
  }
  el('matches').replaceChildren()
  if(el('state').value!=='california'){
    el('result').textContent='Street addresses are available in California only. Try a town or coordinates.'
    return
  }
  const current=revision
  marker?.remove()
  el('result').textContent='Searching offline…'
  try{
    if(!hasAddresses){
      el('result').textContent='Install California addresses from InfoArk Home to search streets.'
      return
    }
    const hits=await searchAddress(q)
    if(current!==revision)return
    function select(hit){
      pin(hit.x,hit.y,true,hit.estimate?15:17)
      el('result').textContent=(hit.estimate?'':'Address point · ')+hit.label
    }
    if(hits.length===1 && !hits[0].estimate)return select(hits[0])
    el('result').textContent=!hits.length?'No address found. Try the street number and street with ZIP only, or search by town.':
      hits[0].estimate?'No address point. Select an approximate street segment below.':
      hits.length+' matches. Choose a location or add a ZIP code.'
    for(const hit of hits.slice(0,10))row('matches',hit.label,()=>select(hit))
  }catch{
    if(current===revision)el('result').textContent='Address index unavailable. Check the library installation.'
  }
}
el('place').onkeydown=e=>{if(e.key==='Enter')el('go').click()}
el('state').onchange=el('reset').onclick=showMap

function article(path) {
  const [page,anchor]=path.split('#')
  const target=el('entry')
  const doc=new DOMParser().parseFromString(body[page]||'<p>Page unavailable. Search the topic index.</p>','text/html')
  doc.querySelectorAll('script,style,iframe,form,object,embed,link,meta,base').forEach(n=>n.remove())
  for(const node of doc.querySelectorAll('*')){
    for(const attr of [...node.attributes])if(!['id','class','colspan','rowspan','href'].includes(attr.name))node.removeAttribute(attr.name)
    if(node.hasAttribute('href')){
      const href=node.getAttribute('href')
      const u=new URL(href,'http://offline/'+page)
      const key=u.pathname.slice(1)
      node.removeAttribute('href')
      if(u.hostname==='offline'&&Object.hasOwn(body,key)){
        node.href='#docs'
        node.onclick=e=>{e.preventDefault();article(key+u.hash)}
      }
    }
  }
  target.replaceChildren(...doc.body.childNodes)
  target.scrollTop=0
  if(anchor)target.querySelector('#'+CSS.escape(decodeURIComponent(anchor)))?.scrollIntoView({block:'nearest'})
}
function search(){
  const q=el('term').value.toLowerCase().replace('.prototype.', '.').replace('()', '')
  el('topics').replaceChildren()
  row('topics','Overview',()=>article('index'))
  for(const item of topics.filter(t=>t.name.toLowerCase().includes(q)).slice(0,200))
    row('topics',item.name,()=>article(item.path))
}
async function docs(){
  const s=el('language').value
  el('entry').textContent='Loading local documentation…'
  const [idx,db]=await Promise.all(['index','db'].map(k=>read('/programming/'+s+'/'+k+'.json')))
  if(s!==el('language').value)return
  slug=s;topics=idx.entries;body=db;el('term').value='';search();article('index')
}
el('term').oninput=search
el('language').onchange=docs
let hasMaps=false, hasAddresses=false
function page(){
  const key=location.hash==='#map' && hasMaps ? '#map' :
    location.hash==='#docs' && el('language').options.length ? '#docs' : '#shelf'
  for(const s of document.querySelectorAll('section'))s.hidden='#'+s.id!==key
  for(const a of document.querySelectorAll('nav a'))a.toggleAttribute('aria-current',a.hash===key)
  if(key==='#map'){if(!map)showMap();else map.resize()}
  if(key==='#docs'&&!slug)docs()
}
read('/catalog').then(c=>{
  el('home').hidden=!c.home
  hasMaps=c.maps
  hasAddresses=c.addresses
  document.querySelector('a[href="#map"]').hidden=!hasMaps
  document.querySelector('a[href="#docs"]').hidden=!c.docs.length
  el('wiki').hidden=!c.wiki
  el('summary').textContent=c.pdf.length+' PDF guides · '+(hasMaps?'4 state maps · ':'')+c.docs.length+' developer references'+(c.wiki?' · English Wikipedia':'')
  for(const file of c.pdf){
    const [cat,name]=file.split('/'),a=document.createElement('a')
    a.href='/'+file.split('/').map(encodeURIComponent).join('/');a.textContent=name.replace('.pdf','').replaceAll('-',' ');el(cat).append(a)
  }
  for(const s of Object.keys(states))el('state').add(new Option(title(s),s))
  for(const s of c.docs)el('language').add(new Option(s.replace('~',' '),s))
  if(c.docs.includes('python~3.12'))el('language').value='python~3.12'
  window.onhashchange=page
  page()
})
