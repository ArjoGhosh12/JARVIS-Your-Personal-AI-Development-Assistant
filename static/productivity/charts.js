export function element(tag, text, style) {
  const node = document.createElement(tag)
  if (text != null) node.textContent = text
  if (style) node.className = style
  return node
}
export function panel(title,...children) {
  const node = element('section')
  node.append(element('h2',title),...children)
  return node
}
export function group(style,...children) {
  const node = element('div',null,style)
  node.append(...children)
  return node
}

export function chart(title, data, dual=false, scale=null) {
  const card = panel(title)
  const entries = Object.entries(data)
  const series = entries.map(([,v])=>dual ? [v.created,v.completed] : [v])
  const max = Math.max(0,...series.flat())
  if (!max && (dual || !series.some(values=>values.includes(0)))) {
    card.append(element('p','No activity recorded.'))
    return card
  }
  if (dual) card.append(element('small','BLUE   Created    /    CYAN   Completed'))
  const rows = group('rows')
  entries.forEach(([label],i)=>{
    const svg = document.createElementNS('http://www.w3.org/2000/svg','svg')
    svg.setAttribute('viewBox','0 0 100 12')
    svg.setAttribute('preserveAspectRatio','none')
    svg.setAttribute('aria-hidden','true')
    series[i].forEach((value,j)=>{
      const bar = document.createElementNS(svg.namespaceURI,'rect')
      bar.setAttribute('width',100*value/(scale||max||1))
      bar.setAttribute('y',dual ? j*7 : 2)
      bar.setAttribute('height',dual ? 5 : 8)
      bar.setAttribute('fill',dual && !j ? '#488fff' : '#5fe1f2')
      svg.append(bar)
    })
    rows.append(group('plot', element('span',label),svg,element('b',series[i].join(' / '))))
  })
  rows.tabIndex = 0
  card.append(rows)
  return card
}

export function analytics(data) {
  return group('grid',
    chart('Daily activity',data.daily,true), chart('Completions by ISO week',data.weekly),
    panel('Completion rate · created in period',element('b',data.rate == null?'Unavailable':data.rate+'%','number'),
      element('p','Excludes cancelled tasks.'),chart('Percent complete',{Completed:data.rate},false,100)),
    panel('Mean elapsed time to completion',element('b',data.hours == null?'Unavailable':data.hours+' h','number'),
      element('p','Creation to completion, including idle time.'),chart('Hours',{Mean:data.hours})),
    chart('Completed by project',data.projects),chart('Active now by priority',data.priorities),
    chart('Overdue now by project',data.overdue))
}
