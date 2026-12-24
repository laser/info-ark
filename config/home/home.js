'use strict'
const el=id=>document.getElementById(id)
const icons={
  ai:'M4 4h16v12H9l-5 4z M8 9h8M8 12h5',
  maps:'M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3z M9 2v17M15 5v17',
  wiki:'M2 4q6-2 10 1 4-3 10-1v16q-6-2-10 1-4-3-10-1z M12 5v16',
  docs:'m7 6-6 6 6 6m10-12 6 6-6 6M14 3l-4 18',
  pdf:'M3 5h7l2 3h9v12H3z M3 11h18'
}
const resources=[
  ['ai','Local chat','Ask your AI a question'],
  ['maps','Maps','California, Arizona, Nevada & Oregon'],
  ['wiki','Wikipedia','English encyclopedia'],
  ['docs','Programming','Search developer references'],
  ['pdf','My documents','Personal PDFs']
]
const titles={ai:'AI server',library:'Field library',wiki:'Wikipedia reader'}
let state, busy=false, messages=[], previous=''
function route(){
  const page=['#downloads','#chat'].includes(location.hash)?location.hash.slice(1):'home'
  for(const section of document.querySelectorAll('section'))section.hidden=section.id!==page
  for(const a of document.querySelectorAll('nav a'))a.toggleAttribute('aria-current',a.hash==='#'+page)
}
window.onhashchange=route
route()
function error(message){
  el('error').hidden=!message
  el('error').textContent=message
}
async function request(path,data){
  const options=data?{method:'POST',headers:{'Content-Type':'application/json','X-Home-Token':state.token},body:JSON.stringify(data)}:{}
  const response=await fetch(path,options)
  const result=await response.json()
  if(!response.ok)throw Error(result.error||'Reconnect by reloading this page.')
  return result
}
function row(title,detail,label,handler,active=false){
  const div=document.createElement('div')
  div.className='row'
  div.innerHTML='<div><b></b><small></small></div>'
  div.querySelector('b').textContent=title
  div.querySelector('small').textContent=detail
  if(active)div.querySelector('small').className='live'
  if(label){
    const button=document.createElement('button')
    button.textContent=label
    button.disabled=!handler||busy
    if(label==='Start')button.className='start'
    button.onclick=handler
    div.append(button)
  }
  return div
}
function render(){
  const {services,packs,free,downloads,job,backend,pdfs}=state
  const models=Object.keys(packs).filter(k=>packs[k].model&&packs[k].installed)
  const piReady=packs.pi.installed && models.length>0
  el('pi-status').textContent=piReady?'Ready · Run in a terminal':packs.pi.installed?'Install a model to use Pi.':'Pi is not installed.'
  el('pi-actions').hidden=!piReady
  el('pi-install').hidden=piReady
  const count=Object.values(services).filter(s=>s==='running').length
  el('overview').textContent=count+' of 3 services running  ·  '+models.length+' local model'+(models.length===1?'':'s')
  el('mode').textContent=downloads?'Downloads enabled':'Offline mode'
  el('disk').textContent=free.toLocaleString()+' GiB available'
  el('storage').textContent=el('disk').textContent+' on this computer. Sizes are estimates before temporary files.'
  el('notice').textContent=downloads?'Downloads require an internet connection. Installed resources work offline.':'Downloads are off. Stop this session with Ctrl+C and run info-ark up --downloads to add resources.'
  el('result').textContent=job?'Installing '+packs[job].name+'… Progress in logs/install-'+job+'.log':state.message
  const model=el('model')
  if([...model.options].map(o=>o.value).join()!==models.join()){
    model.replaceChildren(...models.map(k=>new Option(packs[k].name,k)))
  }
  el('services').replaceChildren()
  for(const [key,title] of Object.entries(titles)){
    const running=services[key]==='running'
    const available=key==='ai'?models.length:key==='wiki'?packs.wiki.installed:true
    const detail=services[key]==='occupied'?'Port in use':!available?'Download required':running?'Running':'Stopped'
    const label=running?'Stop':available?'Start':'View'
    const handler=()=>available?action(running?'stop':'start',key):location.hash='downloads'
    el('services').append(row(title,detail+(key==='ai'?' · '+backend:''),label,services[key]==='occupied'?null:handler,running))
  }
  el('links').replaceChildren()
  for(const [key,name,detail] of resources){
    const card=document.createElement('button')
    card.className='card'
    const ready=key==='ai'?models.length:key==='pdf'||packs[key].installed
    const subtitle=key==='pdf'?pdfs+' personal PDFs':ready?detail:'View downloads'
    card.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="'+icons[key]+'"/></svg><span>↗</span>'+name+'<small>'+subtitle+'</small>'
    card.disabled=busy
    card.onclick=async()=>{
      if(!ready){location.hash='downloads';return}
      const service=key==='wiki'||key==='ai'?key:'library'
      if(services[service]!=='running' && !await action('start',service))return
      if(key==='ai')location.hash='chat'
      else location.href=key==='wiki'?'http://127.0.0.1:18743/':'http://127.0.0.1:18742/#'+({maps:'map',docs:'docs',pdf:'shelf'}[key])
    }
    el('links').append(card)
  }
  el('packages').replaceChildren()
  for(const [key,p] of Object.entries(packs)){
    const needsMaps=key==='addresses'&&!packs.maps.installed
    const label=p.installed?'':needsMaps?'Install maps first':job===key?'Installing…':'Download'
    const handler=()=>{if(confirm('Download '+p.name+' from the internet? About '+p.size+' GiB plus temporary storage.'))action('install',key)}
    el('packages').append(row(p.name,(p.installed?'Installed':'Available')+' · ~'+p.size+' GiB',label,downloads&&!job&&!needsMaps?handler:null,p.installed))
  }
}
async function action(action,key){
  if(busy)return false
  busy=true
  render()
  error('')
  el('mode').textContent=action==='start'?'Starting…':action==='stop'?'Stopping…':'Preparing…'
  try{
    state=await request('/action',{action,key})
    return true
  }catch(e){error(e.message);return false}
  finally{busy=false;render()}
}
function clearChat(){messages=[];el('history').replaceChildren()}
el('clear').onclick=el('model').onchange=clearChat
function message(role,content){
  messages.push({role,content})
  const p=document.createElement('p')
  p.textContent=(role==='user'?'You':'AI')+'\n'+content
  el('history').append(p)
  el('history').scrollTop=el('history').scrollHeight
}
document.querySelector('form').onsubmit=async e=>{
  e.preventDefault()
  const input=document.querySelector('textarea'), text=input.value.trim()
  if(!text||!state)return
  error('')
  const button=e.target.querySelector('button')
  button.disabled=el('model').disabled=el('clear').disabled=true
  button.textContent='Thinking…'
  input.value=''
  message('user',text)
  try{
    const result=await request('/chat',{model:el('model').value,messages:messages.slice(-23)})
    message('assistant',result.answer)
  }catch(e){
    error(e.message)
    messages.pop()
    el('history').lastChild.remove()
    input.value=text
  }finally{
    button.disabled=el('model').disabled=el('clear').disabled=false
    button.textContent='Send'
  }
}
async function refresh(){
  try{
    if(busy)return
    const next=await request('/status')
    if(busy)return
    if(JSON.stringify(next)!==previous){
      previous=JSON.stringify(next)
      state=next
      render()
    }
    if(el('error').textContent.startsWith('Disconnected'))error('')
  }catch{
    previous=''
    error('Disconnected. Run info-ark up and reload this page.')
  }finally{setTimeout(refresh,3000)}
}
refresh()
