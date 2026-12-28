'use strict'
const $=s=>document.querySelector(s)
let key='',token='',stamp=null,polling=false,revision=0
const show=(s,value)=>$(s).textContent=value
async function api(path,body){
  const r=await fetch('/api/vision/'+path,{method:body?'POST':'GET',cache:'no-store',redirect:'error',
    headers:{'X-Memory-Key':key,'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await r.json()
  if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Check scope and coordinates.')
  return data
}
function closeReview(){
  $('dialog').close()
  $('#exact').removeAttribute('src')
  show('#payload','')
  token=''
}
function reset(){
  show('#analysis','')
  revision++
  closeReview()
  stamp=null
  $('#image').hidden=true
  $('#image').removeAttribute('src')
  for(const name of ['meta','answer','text','controls','confidence'])show('#'+name,'')
}
function render(c){
  reset()
  if(!c.timestamp)return
  stamp=c.timestamp
  const w=c.window
  show('#meta',[new Date(stamp*1000).toLocaleTimeString(),w.exe,w.category,w.project,c.scope.mode,
    w.monitor,c.latency_ms+' ms',c.warnings,...w.monitors.map((m,i)=>i+' '+m.device+' ['+m.bounds+']')].filter(Boolean).join(' · '))
  if(c.preview){
    $('#image').src='data:image/jpeg;base64,'+c.preview
    $('#image').hidden=false
  }
  show('#answer',c.result)
  const a=c.analysis||{}
  const fields={mode:a.analysis_mode,application:a.application,window:a.window,summary:a.summary,
    ...a.visible_items,errors:a.detected_errors,findings:a.findings,evidence:a.source,
    limitations:a.limitations,next:a.recommended_action}
  show('#analysis',Object.entries(fields).filter(([,v])=>Array.isArray(v)?v.length:v)
    .map(([k,v])=>k.replaceAll('_',' ')+': '+(Array.isArray(v)?v.join(' · '):v)).join('\n'))
  show('#confidence','Mean confidence '+(c.ocr.confidence??'unavailable')+' · '+c.ocr.uncertain+' words below 70')
  show('#text',c.ocr.text)
  show('#controls',c.controls.map(i=>'  '.repeat(i.depth)+i.type+' '+i.name+(i.enabled?'':' (disabled)')).join('\n'))
}
async function info(){
  const d=await api('diagnostics')
  show('#model',d.local+' · Tesseract '+(d.tesseract?'detected':'missing')+' · '+(d.verified||'No verified external provider'))
  $('#verify').hidden=!d.configured
  $('#preview').hidden=!d.verified
  show('#settings',JSON.stringify({...await api('settings'),diagnostics:d},null,2))
}
async function poll(){
  if(!key||polling)return
  polling=true
  const version=revision
  try{
    const s=await api('status')
    if(version!==revision)return
    show('#state',s.state+(s.detail&&s.state!=='ANALYSIS COMPLETE'?' · '+s.detail:''))
    if(s.state!=='AWAITING DISCLOSURE APPROVAL'&&token)closeReview()
    if(!s.timestamp&&stamp)reset()
    if(!s.busy&&s.timestamp&&stamp!==s.timestamp){
      const c=await api('context')
      if(version===revision)render(c)
    }
    if(!s.busy)await infoOnce()
  }catch(e){reset();show('#notice',e.message)}
  finally{polling=false}
}
let pending=false
async function infoOnce(){if(pending){pending=false;await info()}}
$('#login').onsubmit=async e=>{
  e.preventDefault()
  key=$('#key').value
  $('#key').value=''
  try{
    await info()
    $('#login').hidden=true
    $('main').hidden=false
    show('#notice','')
    await poll()
    setInterval(poll,1200)
  }catch(err){key='';show('#notice',err.message)}
}
$('#mode').onchange=()=>{
  $('#region').hidden=$('#mode').value!=='region'
  $('#index').hidden=$('#mode').value!=='monitor'
}
for(const b of document.querySelectorAll('[data-op]'))b.onclick=async()=>{
  const op=b.dataset.op
  let body={}
  show('#notice','')
  if(op==='capture'){
    body.mode=$('#mode').value
    body.index=Number($('#index').value)
    if(body.mode==='region')body.region=$('#region').value.split(',').map(Number)
  }
  if(['capture','refresh'].includes(op))body.delay=4
  if(['capture','refresh','analyze'].includes(op))body.question=$('#question').value
  if(op==='approve')body.token=token
  if(b.hasAttribute('data-task'))body={mode:'active_window',question:b.dataset.task,delay:4}
  if(op==='clear')reset()
  closeReview()
  try{
    const r=await api(op,body)
    if(op==='preview'){
      token=r.token
      $('#exact').src='data:image/jpeg;base64,'+r.image
      show('#payload',r.destination+'\n'+r.prompt)
      $('dialog').showModal()
    }else{
      if(op==='verify')pending=true
      if(r.accepted){revision++;stamp=-1}
      await poll()
    }
  }catch(e){show('#notice',e.message)}
}
$('dialog').oncancel=()=>document.querySelector('[data-op=cancel]').click()
window.addEventListener('pagehide',reset)
