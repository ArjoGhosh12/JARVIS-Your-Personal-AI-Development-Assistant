'use strict'
const $ = s => document.querySelector(s)
let key='', selected='', version='', polling=false, sending=false, refreshAgain=false
function selectSession(id){
  if(selected===id)return
  selected=id
  version=''
  $('#notice').textContent=''
  $('#manual').hidden=true
  $('#manual').open=false
  $('#patch').value=''
  for(const name of ['summary','actions','reports'])$('#'+name).replaceChildren()
}
function node(tag,text,cls=''){
  const el=document.createElement(tag)
  el.textContent=text
  el.className=cls
  return el
}
function button(label,fn,cls=''){
  const b=node('button',label,cls)
  b.onclick=fn
  return b
}
async function api(path,body){
  const r=await fetch('/api/engineering/'+path,{
    method:body?'POST':'GET',redirect:'error',cache:'no-store',
    headers:{'X-Memory-Key':key,'Content-Type':'application/json'},
    body:body?JSON.stringify(body):undefined
  })
  if(!r.ok) throw Error(r.status===401?'Invalid key':r.status===409?'Check scope, active session and iteration limit.':'Request unavailable. Check input and backend.')
  return r.json()
}
function error(e){$('#notice').textContent=e.message}
async function send(action,args={}){
  if(sending)return
  sending=true
  try{
    const r=await api('actions',{id:selected,...args,action})
    selectSession(r.id)
    version=''
    $('#notice').textContent=''
  }catch(e){error(e)}
  finally{sending=false;refresh()}
}
function panel(title,data,open=false,diff=false){
  const box=node('details','')
  box.open=open
  box.append(node('summary',title))
  const pre=node('pre','')
  if(diff){
    for(const line of data.split('\n'))pre.append(node('span',line+'\n',line.startsWith('+')?'add':line.startsWith('-')?'del':''))
  }else pre.textContent=typeof data==='string'?data:JSON.stringify(data,null,2)
  box.append(pre)
  $('#reports').append(box)
}
function render(t,state){
  const last=t.events.at(-1)
  $('#notice').textContent=''
  $('#summary').replaceChildren(node('h2',t.project+' / '+t.state),node('h1',t.objective),
    node('p',t.root),node('b',last.detail),node('p',state.model?'Groq requires disclosure approval':'Model generation unavailable · local planning and manual patches enabled'))
  const actions=$('#actions')
  actions.replaceChildren()
  $('#reports').replaceChildren()
  const idle=!state.active
  const editable=idle && t.scope.length && !t.checkpoint.length && t.plan
  $('#manual').hidden=!editable || !!t.approval
  if(t.approval){
    const a=t.approval
    const effects={apply:'Write the exact diff below',test:'Run project tests with user permissions. Files and network may be affected.',
      disclose:'Send the exact objective and sources below to Groq',rollback:'Restore applied originals and remove unchanged agent-created files'}
    panel('Approval requested · '+a.action,effects[a.action]+'\n'+t.root+'\nExpires '+new Date(a.expires*1000).toLocaleString()+
      '\n'+a.fingerprint+(a.action==='test'?'\n'+JSON.stringify(t.plan.commands):''),true)
    if(t.disclosure)panel('External disclosure · Groq',t.disclosure,true)
    if(idle)actions.append(button('Request voice or keyboard approval',()=>{
      if(confirm(effects[a.action]+'\n'+t.root+'\nStart a single voice response now? Say “approved” or “not approved” after the prompt. Ctrl+Shift+Y / N also works.'))send('approve',{token:a.id})
    },'warn'))
  }else if(idle){
    if(!t.checkpoint.length)actions.append(button('Resume analysis',()=>send('analyze')))
    if(editable && state.model)actions.append(button('Preview Groq disclosure',()=>send('generate')))
    if(t.plan?.commands.length)actions.append(button('Prepare test run',()=>send('test')))
    if(t.checkpoint.some(c=>c.status==='applied'))actions.append(button('Prepare rollback',()=>send('rollback'),'warn'))
  }
  if(state.active===t.id || t.approval)actions.append(button('Cancel task',()=>send('cancel'),'warn'))
  for(const p of t.patch)panel(p.path+' · '+(p.original||'new file'),p.diff,true,true)
  panel('Implementation plan',t.plan||'Pending',!t.approval)
  panel('Progress',t.events.map(e=>new Date(e.at*1000).toLocaleTimeString()+'  '+e.state+'  '+e.detail).join('\n'))
  panel('Test results · '+t.test.status,t.test,t.test.status!=='unexecuted')
  if(t.reports.length)panel('Test history',t.reports)
  panel('Review · heuristic checks only',t.review||[])
  panel('Debug evidence and hypotheses',t.debug||[])
  panel('Checkpoint history',t.checkpoint,!!t.checkpoint.length)
  panel('Repository sample and Git',t.evidence||{})
  for(const [file,diff] of Object.entries(t.evidence?.git?.diff||{}))panel('Working tree · '+file,diff,false,true)
}
async function refresh(){
  if(!key)return
  if(polling){refreshAgain=true;return}
  polling=true
  try{
    const s=await api('sessions')
    if($('main').hidden){
      $('#project').replaceChildren(...s.projects.map(p=>node('option',p)))
      $('#login').hidden=true
      $('main').hidden=false
      $('#notice').textContent=''
    }
    if(!s.sessions.some(row=>row.id===selected))selectSession(s.sessions[0]?.id || '')
    $('#create button').disabled=!!s.active
    $('nav').replaceChildren(...s.sessions.map(r=>button(r.project+' · '+r.state+'\n'+r.objective.slice(0,72),()=>{
      if(!sending){selectSession(r.id);refresh()}
    },r.id===selected?'selected':'')))
    const row=s.sessions.find(r=>r.id===selected)
    if(!row)return
    const stamp=row.id+row.updated+s.active
    if(version!==stamp){
      const t=await api('sessions/'+row.id)
      if(t.id===selected){render(t,s);version=stamp}
    }
  }catch(e){error(e);if($('#login').hidden===false)key=''}
  finally{polling=false;if(refreshAgain){refreshAgain=false;refresh()}}
}
$('#login').onsubmit=e=>{e.preventDefault();key=$('#key').value;$('#key').value='';refresh()}
$('#create').onsubmit=e=>{
  e.preventDefault()
  send('create',{project:$('#project').value,objective:$('#objective').value.trim(),
    scope:$('#paths').value.split('\n').map(s=>s.trim()).filter(Boolean)})
}
$('#preview').onclick=()=>{try{send('patch',{patch:JSON.parse($('#patch').value)})}catch{error(Error('Invalid patch JSON'))}}
setInterval(refresh,2000)
