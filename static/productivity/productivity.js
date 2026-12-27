import {api,authenticate} from './api.js'
import {element as el,group,panel,chart,analytics} from './charts.js'
import {calendar,range,shift} from './calendar.js'

const $ = selector=>document.querySelector(selector)
const pages = {overview:'Overview',tasks:'Tasks',reminders:'Reminders',calendar:'Calendar',
  notifications:'Notifications',briefing:'Daily briefing',analytics:'Analytics',settings:'Settings',intelligence:'Intelligence'}
const statuses = {tasks:['active','pending','in_progress','completed','cancelled','overdue'],
  reminders:['pending','processing','completed','delivered','cancelled','failed'],
  notifications:['pending','acknowledged']}
const priorities = ['low','normal','high','urgent']
const view = $('#view'), tools = $('#tools'), dialog = $('dialog'), editor = $('#editor')
const dash = 'dashboard/'
let cfg, zone, page, filters, day, mode, days, timer, previous, revision=0, busy=false, saving=false, session=0
let historyId='', searchTimer
const label = key=>key.replaceAll('_',' ').replace(/^./,s=>s.toUpperCase())
function local(stamp=new Date()) {
  return new Date(stamp).toLocaleString('sv-SE',{timeZone:zone}).replace(' ','T')
}
const today = ()=>local().slice(0,10)
const when = stamp=>stamp?local(stamp).replace('T',' '):'Unscheduled'
const notice = text=>$('#notice').textContent=text
function button(text,click,style) {
  const node = el('button',text,style)
  node.type='button'
  node.onclick=click
  return node
}
function field(name,value='',type='text',change,caption=label(name)) {
  const options = Array.isArray(type)
  const input = el(options?'select':type==='textarea'?'textarea':'input')
  input.name=name
  if (options) for (const option of type) input.add(new Option(label(String(option)),option))
  else if(type!=='textarea') input.type=type
  if (type==='checkbox') input.checked=value
  else input.value=value??''
  if(type==='datetime-local') input.step=1
  if(change) input.onchange=()=>change(input.value)
  const wrapper=el('label',caption)
  wrapper.append(input)
  return wrapper
}
function lock(message='') {
  session++
  revision++
  authenticate('')
  clearTimeout(timer)
  clearTimeout(searchTimer)
  cfg=filters=previous=page=null
  notice('')
  $('#title').textContent=''
  $('#zone').textContent='LOCAL PRODUCTIVITY'
  historyId=''
  dialog.close()
  for(const node of [view,tools,editor,$('nav')]) node.replaceChildren()
  $('#shell').hidden=$('#lock').hidden=$('#menu').hidden=true
  $('#gate').hidden=false
  $('#error').textContent=message
  $('#key').value=''
  $('#key').focus()
}
window.addEventListener('unauthorized',()=>lock('Invalid access key.'))
window.addEventListener('pagehide',()=>lock())
$('#lock').onclick=()=>lock()
$('#menu').onclick=()=>$('#shell').classList.toggle('collapsed')
$('#refresh').onclick=()=>reload()
$('#gate').onsubmit=async event=>{
  event.preventDefault()
  const id=++session
  authenticate($('#key').value)
  $('#key').value=''
  $('#error').textContent='Connecting…'
  try {
    const data=await api(dash+'settings')
    if(id!==session) return
    cfg=data.dashboard
    zone=data.timezone
    $('#zone').textContent=zone
    day=today()
    mode=cfg.default_calendar_view
    days=cfg.default_analytics_period_days
    filters=Object.fromEntries(Object.keys(statuses).map(k=>[k,{q:'',priority:'all',sort:'date',offset:0,
      status:k==='tasks'?cfg.default_task_filter:k==='reminders'?'pending':'all'}]))
    $('#gate').hidden=true
    $('#shell').hidden=$('#lock').hidden=$('#menu').hidden=false
    document.body.classList.toggle('still',!cfg.animations_enabled)
    navigate()
  } catch(e) { if(session===id) lock(e.message) }
}
window.onhashchange=()=>cfg&&navigate()
window.onkeydown=e=>{
  if(!cfg?.enable_keyboard_shortcuts || !e.altKey || dialog.open) return
  const target=Object.keys(pages)[Number(e.key)-1]
  if(target){e.preventDefault();location.hash=target}
}
function navigate() {
  clearTimeout(searchTimer)
  page=Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):cfg.default_page
  dialog.close()
  $('nav').replaceChildren(...Object.entries(pages).map(([key,name],i)=>{
    const a=el('a',name)
    a.href='#'+key
    a.title='Alt + '+(i+1)
    if(key===page) a.setAttribute('aria-current','page')
    return a
  }))
  $('#title').textContent=pages[page]
  tools.replaceChildren()
  const f=filters[page]
  if(f) {
    const update=(key,value)=>{f[key]=value;f.offset=0;reload()}
    const search=field('search',f.q,'search')
    search.firstElementChild.maxLength=200
    search.oninput=e=>{
      const q=e.target.value
      clearTimeout(searchTimer)
      searchTimer=setTimeout(()=>update('q',q),300)
    }
    tools.append(search,field('status',f.status,['all',...statuses[page]],v=>update('status',v)),
      field('priority',f.priority,['all',...priorities],v=>update('priority',v)),
      field('sort',f.sort,['date','priority','created'],v=>update('sort',v),page==='tasks'?'Sort · date = deadline':'Sort'))
    if(page!=='notifications') tools.append(button('New '+page.slice(0,-1),()=>edit(page,{}),'primary'))
  }
  if(page==='analytics') tools.append(field('days',days,[7,30,90],v=>{days=Number(v);reload()}))
  if(page==='calendar') {
    const move=n=>{day=n?shift(day,n,mode):today();reload()}
    tools.append(button('Previous',()=>move(-1)),button('Today',()=>move(0)),button('Next',()=>move(1)),
      field('view',mode,['month','week'],v=>{mode=v;reload()}))
  }
  if(page==='briefing') tools.append(button('Generate briefing',()=>mutate('briefings/generate'),'primary'),
    button('Schedule & sections',()=>configuration(true)))
  previous=null
  view.replaceChildren()
  reload()
}
function reload(message='Loading…') {
  revision++
  previous=null
  notice(message)
  refresh(message==='Loading…'?'':message)
}
function schedule() {
  clearTimeout(timer)
  if(cfg?.enable_live_updates && !document.hidden && page!=='settings')
    timer=setTimeout(refresh,cfg.refresh_interval_seconds*1000)
}
document.onvisibilitychange=()=>document.hidden?clearTimeout(timer):refresh()
async function refresh(message='') {
  if(!cfg || busy || saving || dialog.open) return
  clearTimeout(timer)
  busy=true
  const token=revision
  try {
    const f=filters[page]
    let data
    if(f) {
      const params=new URLSearchParams(f)
      if(f.priority==='all') params.delete('priority')
      data=await api(dash+'records/'+page+'?'+params)
      if(token===revision && !data.items.length && f.offset){f.offset=0;revision++;return}
    } else if(page==='settings') data=cfg
    else if(page==='intelligence') data=await api('proactive')
    else if(page==='briefing') data=await api('briefings/history?limit=30')
    else data=await api(dash+page+(page==='analytics'?'?days='+days:
      page==='calendar'?'?'+new URLSearchParams(range(day,mode)):''))
    if(token!==revision || dialog.open) return
    const fingerprint=JSON.stringify(data)
    if(previous!==fingerprint) {
      const node=f?records(data):page==='overview'?overview(data):page==='analytics'?analytics(data):
        page==='calendar'?calendar(data,day,mode,today(),v=>{day=v;reload()},activity):
        page==='briefing'?briefings(data):page==='intelligence'?intelligence(data):preferences()
      view.replaceChildren(node)
      previous=fingerprint
    }
    notice((message||'Updated '+local().slice(11))+' · '+zone)
  } catch(e) {
    if(token===revision) notice('Refresh failed · '+e.message+(cfg.enable_live_updates?' · Retrying automatically':''))
  } finally {
    busy=false
    if(token!==revision && cfg) refresh()
    else schedule()
  }
}
dialog.onclose=()=>{editor.replaceChildren();schedule()}
function modal(title,fields,submit,save='Save') {
  editor.replaceChildren(el('h2',title),...fields)
  const actions=group('bar',button('Close',()=>dialog.close()))
  if(submit) actions.append(el('button',save,'primary'))
  editor.append(el('p','','error'),actions)
  editor.onsubmit=e=>{e.preventDefault();if(submit) submit(new FormData(editor))}
  if(!dialog.open) dialog.showModal()
}
async function mutate(path,method='POST',body) {
  if(saving) return
  const id=session
  saving=true
  revision++
  notice('Saving…')
  try {
    const result=await api(path,method,body)
    if(id!==session) return
    if(path===dash+'settings'){
      cfg=result
      document.body.classList.toggle('still',!cfg.animations_enabled)
    }
    if(path.endsWith('generate')) historyId=''
    dialog.close()
    saving=false
    reload(path.endsWith('/approve')?'Diagnostic recheck completed':'Saved successfully')
  } catch(e) {
    if(id!==session) return
    notice('Update failed · '+e.message)
    if(dialog.open) $('.error').textContent=e.message
  } finally {
    saving=false
    if(id!==session && cfg) refresh()
    else schedule()
  }
}
function edit(kind,row) {
  const task=kind==='tasks', key=task?'due_at':'scheduled_at'
  const original=row[key]?local(row[key]):''
  const fields=[field('title',row.title),field('description',row.description,'textarea'),
    field('priority',row.priority||'normal',priorities)]
  fields[0].firstElementChild.required=true
  if(task) fields.push(field('project',row.project))
  fields.push(field(key,original,'datetime-local',null,(task?'Deadline':'Next occurrence')+' · '+zone))
  if(!task && row.id) fields.at(-1).firstElementChild.required=true
  if(!task && !row.id) fields.push(field('expression','','text',null,'Or repeat · every day at 7 am'))
  if(row.recurrence) fields.push(el('p','Only the next occurrence moves. The repeat rule stays unchanged.'))
  modal((row.id?'Edit ':'New ')+kind.slice(0,-1),fields,form=>{
    const data=Object.fromEntries(form)
    if(!data.expression) delete data.expression
    if(!data[key]) data[key]=null
    else if(data[key]===original || data[key]+':00'===original) delete data[key]
    if(task && original && data[key]===null && !confirm('Clear deadline and cancel linked reminders?')) return
    mutate(dash+kind+(row.id?'/'+row.id:''),row.id?'PUT':'POST',data)
  })
}
function record(kind,r) {
  const task=kind==='tasks', alert=kind==='notifications'
  const state=r.notification_status||r.status
  const card=panel(r.title,el('small',r.priority+' · '+label(state)+' · '+when(r.due_at||r.scheduled_at),r.priority))
  if(r.project) card.append(el('p',r.project))
  if(r.description||r.message) card.append(el('p',r.description||r.message))
  const actions=group('bar')
  const path=dash+kind+'/'+r.id+'/'
  if(alert) {
    if(r.occurrence_at!==r.scheduled_at) card.append(el('p','Original occurrence · '+when(r.occurrence_at)))
    for(const [key,c] of Object.entries(r.channels))
      card.append(el('p',label(key)+' · '+c.state+(c.delivered_at?' · '+when(c.delivered_at):'')))
    if(r.acknowledged_at) card.append(el('p','Acknowledged '+when(r.acknowledged_at)))
    else {
      const base='notifications/'+r.notification_id+'/'
      actions.append(button('Acknowledge',()=>mutate(base+'acknowledge')))
      if(r.snooze_available) actions.append(button('Snooze',()=>minutes(base+'snooze',r.snooze_minutes,1)))
    }
  } else {
    if(r.recurrence) card.append(el('p','Repeats · '+r.repeat_description))
    if(r.delivered_at) card.append(el('p','Last queued · '+when(r.delivered_at)))
    if(r.last_notification) actions.append(button('Latest delivery',()=>details('notifications',r.last_notification)))
    if(r.task_id) actions.append(button('Linked task',()=>details('tasks',r.task_id)))
    if(['pending','in_progress'].includes(state)){
      if(!r.task_id) actions.append(button('Edit',()=>edit(kind,r)))
      if(task) {
        const action=state==='pending'?'start':'pause'
        actions.append(button(label(action),()=>mutate(path+action)),
          button('Complete',()=>{if(confirm('Complete task and cancel pending linked reminders?')) mutate(path+'complete')}))
        if(r.due_at) actions.append(button('Deadline reminder',()=>minutes(path+'deadline',30,0)))
      }
      actions.append(button('Cancel',()=>{if(confirm('Cancel '+r.title+' and any pending linked reminders?')) mutate(path+'cancel')},'danger'))
    }
  }
  card.append(actions)
  return card
}
function minutes(path,value,min) {
  const input=field('minutes',value,'number')
  Object.assign(input.firstElementChild,{min,max:min?1440:10080,required:true})
  modal(min?'Snooze this notification':'Lead time before deadline',[input],data=>mutate(path+'?minutes='+data.get('minutes')))
}
function records(data) {
  const f=filters[page]
  const list=group('stack',...data.items.map(r=>record(page,r)))
  if(!data.total) list.append(panel('No matching records',el('p','Try another search or status.')))
  const pager=group('bar',el('small',data.total+' total · Page '+(1+Math.floor(f.offset/data.limit))))
  for(const n of [-1,1]) if(n<0?f.offset:f.offset+data.limit<data.total)
    pager.append(button(n<0?'Previous':'Next',()=>{f.offset+=data.limit*n;reload();window.scrollTo(0,0)}))
  list.append(pager)
  return list
}
async function details(kind,id) {
  const token=revision
  try {
    const data=await api(dash+'records/'+kind+'?item_id='+encodeURIComponent(id))
    if(token===revision) modal(pages[kind],[data.items.length?record(kind,data.items[0]):el('p','Unavailable')])
  } catch(e){notice(e.message)}
}
function activity(e) {
  return button(when(e.stamp)+' · '+pages[e.kind]+' · '+e.title+' · '+e.priority,
    ()=>e.kind==='briefing'?location.hash='briefing':details(e.kind,e.id),'activity '+e.priority)
}
function overview(d) {
  const t=d.tasks, b=d.briefing
  const metrics={'Active tasks':t.active,Completed:t.completed,Overdue:t.overdue,
    'High + urgent':(t.active_priorities.high||0)+(t.active_priorities.urgent||0),
    'Pending reminders':d.counts.reminders,'Deadlines · 7 days':d.counts.deadlines,
    Unacknowledged:d.counts.notifications,'Reminder scheduler':d.scheduler?'Running':'Stopped'}
  return group('stack',group('metrics',...Object.entries(metrics).map(([k,v])=>panel(k,el('b',v,'number')))),
    group('grid',chart('Last seven days',d.week,true),
      chart('Active tasks by project',Object.fromEntries(d.projects.map(p=>[p.project,p.active])))),
    panel('Daily briefing',el('p',(b.enabled?b.time+' '+b.timezone:'Disabled')+' · '+(b.today?.state||'No automatic briefing today')+' · Scheduler '+(b.running?'running':'stopped'))),
    panel('Up next',...(d.upcoming.length?d.upcoming.map(activity):[el('p','Nothing scheduled.')])))
}

function intelligence(data) {
  const {status,config,observations,recommendations,events,usage}=data
  const tracking=config.behaviour_intelligence
  function request(path,method='POST',body) {
    if(saving) return
    mutate('proactive/'+path,method,body)
    notice('Press Ctrl + Shift + Y to approve or Ctrl + Shift + N to reject within 30 seconds.')
  }
  function change(key,value) { request('config','POST',{[key]:value}) }
  function number(key,current,title) {
    return button(title+' ('+current+')',()=>{
      const value=prompt(title,current)
      if(value) change(key,Number(value))
    })
  }
  const controls=group('bar',
    button(status.enabled?'Disable monitoring':'Enable monitoring',()=>change('enabled',!status.enabled)),
    button(tracking.enabled?'Disable usage tracking':'Enable usage tracking',()=>change('tracking',!tracking.enabled)),
    number('monitor_interval_seconds',config.monitor_interval_seconds,'Poll seconds'),
    number('event_retention_days',config.event_retention_days,'Event days'),
    number('retention_days',tracking.retention_days,'Usage days'),
    button('Delete usage',()=>request('usage','DELETE')))
  const root=group('stack',panel('Monitoring',controls,renderValue(status)),
    panel('Latest sample',renderValue({...observations.system,
      timestamp:when(observations.system.timestamp*1000),...observations.context})))
  if(!recommendations.length) root.append(panel('No active recommendations'))
  for(const r of recommendations) {
    const actions=group('bar')
    for(const [key,title] of Object.entries({approve:'Approve diagnostic recheck',reject:'Reject',dismiss:'Dismiss',snooze:'Snooze 15 min'}))
      actions.append(button(title,()=>request('recommendations/'+r.id+'/'+key)))
    root.append(panel(r.explanation,el('small',r.severity+' / '+r.decision+' / '+when(r.timestamp*1000)+' / expires '+when(r.expires*1000)),
      renderValue(r.evidence),el('p',r.suggested_action),actions))
  }
  root.append(panel('Recent events',...events.map(r=>el('p',when(r.timestamp*1000)+' / '+r.explanation+' / '+r.severity+' / '+r.status+' / '+(r.snooze>Date.now()/1000?'snoozed':r.decision)))),
    panel('Daily usage samples',renderValue(usage)),panel('Local settings',renderValue(config)))
  return root
}

function renderValue(value,key='') {
  if(value==null || value==='') return el('span','Unavailable')
  if(typeof value==='object') {
    const block=group('values')
    for(const [name,item] of Object.entries(value)) {
      if(name==='id') continue
      const line=group('line')
      if(!Array.isArray(value)) line.append(el('small',label(name)+' '))
      line.append(renderValue(item,name))
      block.append(line)
    }
    if(!block.children.length) block.append(el('p','None recorded.'))
    return block
  }
  if(key==='url'){
    try {
      const url=new URL(value)
      if(['https:','http:'].includes(url.protocol)){
        const a=el('a','Read source ↗')
        a.href=url.href
        a.target='_blank'
        a.rel='noopener noreferrer'
        return a
      }
    } catch {}
    return el('span','Link unavailable')
  }
  return el('span',typeof value==='string' && /^\d{4}-\d\d-\d\dT/.test(value) && Number.isFinite(Date.parse(value))?when(value):String(value))
}
function briefings(data) {
  if(!data.length) return panel('No briefings yet',el('p','Generate a briefing or configure the automatic schedule.'))
  const r=data.find(x=>x.id===historyId)||data[0]
  const picker=field('history',r.id,[],v=>{historyId=v;view.replaceChildren(briefings(data))})
  data.forEach((x,i)=>picker.firstElementChild.add(new Option((i?'':'Latest · ')+when(x.content.generated_at),x.id,false,x===r)))
  const cards=[panel('Delivery',r.delivery.length?renderValue(r.delivery):el('p','No delivery recorded.'))]
  for(const [k,name] of Object.entries({weather:'Weather',forecast:'Forecast',tasks:'Agenda & priority objectives',reminders:'Reminders',
    news:'Technology news',system:'System health',projects:'Development services'})) {
    const source=r.content.sources[k]
    cards.push(panel(name,source?.status==='available'?renderValue(source.data):el('p',source?'Unavailable':'Section not included')))
  }
  return group('stack',picker,group('grid',...cards))
}
async function configuration(brief) {
  const token=revision
  try {
    const data=brief?await api('briefings/settings'):cfg
    if(token!==revision) return
    const types={default_page:Object.keys(pages).filter(k=>k!=='intelligence'),default_task_filter:['all',...statuses.tasks],
      default_calendar_view:['month','week'],default_analytics_period_days:[7,30,90],time:'time'}
    const fields=Object.keys(data).filter(k=>!brief||k==='enabled'||k==='time'||k.startsWith('include_'))
    modal(brief?'Automatic briefing · '+data.timezone:'Dashboard settings',
      [...fields.map(k=>field(k,data[k],types[k]||(typeof data[k]==='boolean'?'checkbox':'number'),null,
        k==='refresh_interval_seconds'?'Refresh interval · 5–300 seconds':k==='maximum_page_size'?'Maximum page size · 1–100':label(k))),
        el('p',brief?'Applied on the next scheduler check.':'Defaults apply at next unlock. Other changes apply immediately.')],
      form=>{
        const changes={}
        for(const k of fields) changes[k]=typeof data[k]==='boolean'?form.has(k):
          typeof data[k]==='number'?Number(form.get(k)):form.get(k)
        mutate(brief?'briefings/settings':dash+'settings',brief?'PATCH':'PUT',changes)
      })
  } catch(e){notice(e.message)}
}
function preferences(){
  return panel('Workspace preferences',button('Configure',()=>configuration(false),'primary'),
    el('p','Alt + 1–8 opens pages in navigation order. Destructive actions require confirmation.'),
    renderValue(cfg))
}
