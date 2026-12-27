import {element, group, panel} from './charts.js'
const iso = d=>d.toISOString().slice(0,10)
export function shift(day,n,unit='day') {
  const d = new Date(day+'T00:00:00Z')
  if (unit==='month') d.setUTCMonth(d.getUTCMonth()+n,1)
  else d.setUTCDate(d.getUTCDate()+n*(unit==='week'?7:1))
  return iso(d)
}
export function range(day,mode) {
  const base = mode==='month'?day.slice(0,8)+'01':day
  const start = shift(base,-((new Date(base).getUTCDay()+6)%7))
  return {start,end:shift(start,mode==='month'?42:7)}
}
export function calendar(events,day,mode,today,select,activity) {
  const {start,end} = range(day,mode)
  const grid = group('calendar')
  for (const name of ['Mo','Tu','We','Th','Fr','Sa','Su']) grid.append(element('small',name))
  for (let date=start;date<end;date=shift(date,1)) {
    const list = events.filter(e=>e.stamp.startsWith(date))
    const cell = element('button', Number(date.slice(-2)))
    cell.setAttribute('aria-label',date+', '+list.length+' activities')
    cell.setAttribute('aria-pressed',date===day)
    if (date===today) cell.classList.add('today')
    if (mode==='month' && date.slice(0,7)!==day.slice(0,7)) cell.classList.add('outside')
    cell.onclick = ()=>select(date)
    for (const event of list.slice(0,3)) {
      const tag = element('span',event.title,'event '+event.priority)
      tag.title = event.priority+' · '+event.title
      cell.append(tag)
    }
    if (list.length>3) cell.append(element('small','+'+(list.length-3)))
    grid.append(cell)
  }
  const agenda = events.filter(e=>e.stamp.startsWith(day))
  return group('stack',panel(mode==='month'?day.slice(0,7):start+' – '+shift(end,-1),grid),
    panel('Agenda · '+day,...(agenda.length?agenda.map(activity):[element('p','No scheduled activities.')])))
}
