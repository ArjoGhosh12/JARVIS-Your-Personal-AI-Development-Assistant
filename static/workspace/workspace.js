"use strict";
const $ = id => document.getElementById(id);
let key="", data;
function add(parent, tag, text, click) {
  const el=document.createElement(tag);
  el.textContent=text;
  if(click) el.onclick=click;
  parent.append(el);
  return el;
}
function reset(id, items) {
  const el=$(id);
  el.replaceChildren();
  if(items && !items.length) add(el,"p","No records yet.");
  return el;
}
function row(parent,text) {
  const el=add(parent,"div","");
  el.className="row";
  if(text) add(el,"span",text);
  return el;
}
async function request(body) {
  const response=await fetch("/api/workspace",{method:body?"POST":"GET",cache:"no-store",redirect:"error",
    headers:{"X-Memory-Key":key,"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(!response.ok) throw Error(response.status===401?"Check your local memory key.":"Request failed ("+response.status+"). Check the input and monitoring service.");
  return response.json();
}
async function conversationInfo() {
  const res = await fetch("/api/workspace/conversation",{headers:{"X-Memory-Key":key},cache:"no-store"});
  if (res.ok) $("sessionInfo").textContent = Object.entries(await res.json())
    .map(([label,value])=>label.replaceAll("_"," ")+" / "+(value || "none")).join("\n");
}
async function refresh(body) {
  try {
    $("message").textContent=body?await request(body):"";
    data=await request();
    $("login").hidden=true;
    $("content").hidden=false;
    render();
  } catch(e) { $("message").textContent=e.message; }
}
function change(action,value="",extra={}) {return refresh({action,value,...extra});}
function projects() {
  const term=$("search").value.toLowerCase();
  const list=data.projects.filter(p=>[p.name,p.path,...p.languages,...p.frameworks,...p.tools].join(" ").toLowerCase().includes(term));
  const box=reset("projects",list);
  for(const p of list) {
    const r=row(box);
    const col=add(r,"span","");
    add(col,"strong",p.name+"  ");
    add(col,"small",(p.automatic?"Discovered":"Configured")+" / "+Math.round(p.confidence*100)+"% / "+p.seconds+"s"+(p.missing?" / Missing":"")+(p.stale?" / RAG stale":""));
    add(col,"div",p.path);
    add(col,"small","Evidence / "+(p.markers.join(", ")||"Source structure"));
    add(col,"small",[...p.languages,...p.frameworks,...p.tools].join(" / "));
    add(r,"button","Rename label",()=>{const v=prompt("Local project label",p.name);if(v) change("rename",v,{project:p.id});});
  }
}
function graph() {
  const selected=$("node").value;
  const edges=data.graph.filter(e=>[e.source,e.target].includes(selected));
  const box=reset("edges",edges);
  for(const e of edges) {
    const r=row(box);
    const go=name=>()=>{$("node").value=name;graph();};
    add(r,"button",e.source,go(e.source));
    add(r,"small",e.relation+" -> "+e.evidence+" / "+Math.round(100*e.confidence)+"%");
    add(r,"button",e.target,go(e.target));
  }
}
const date=t=>new Date(t*1000).toLocaleString();
function render() {
  $("state").textContent=data.diagnostics.status.toUpperCase();
  $("pause").textContent=data.paused?"Resume":"Pause";
  $("learning").textContent=data.learning?"Disable learning":"Enable learning";
  $("days").value=data.days;
  const top=reset("overview");
  for(const [title,v] of [["Projects",data.projects.length],["Active editor project",data.active||"None"],["Active minutes",Math.floor(data.projects.reduce((s,p)=>s+p.seconds,0)/60)]])
    add(add(top,"article",title),"strong",v);
  projects();
  filesystem();
  const dist=reset("distribution");
  for(const [k,counts] of Object.entries(data.distribution)){
    add(dist,"small",k.toUpperCase()+" / PROJECTS");
    for(const [name,n] of Object.entries(counts).sort((a,b)=>b[1]-a[1])){
      const m=add(row(dist,name+" / "+n),"meter","");
      m.max=data.projects.length;m.value=n;
    }
  }
  for(const [k,counts] of Object.entries(data.usage)){
    add(dist,"small",k.toUpperCase()+" / ACTIVE SECONDS");
    for(const [name,n] of Object.entries(counts).sort((a,b)=>b[1]-a[1]))row(dist,name+" / "+n);
  }
  const patterns=reset("patterns",data.patterns);
  for(const p of data.patterns){
    const r=row(patterns,p.kind+" / "+p.value+" ? "+p.origin+" ? "+p.count+" observations ? "+Math.round(p.confidence*100)+"%");
    if(p.origin==="memory")continue;
    const opts={kind:p.kind,confirm:true};
    add(r,"button","Correct",()=>{const replacement=prompt("Set explicit preference for "+p.kind,p.value);
      if(replacement)change("correct",p.value,{...opts,replacement});});
    add(r,"button","Forget",()=>{if(confirm("Forget and suppress this pattern?"))change("forget",p.value,opts);});
  }
  const node=reset("node");
  for(const n of new Set(data.graph.flatMap(e=>[e.source,e.target]))) add(node,"option",n);
  graph();
  const list=(id,items)=>{const box=reset(id,items);items.forEach(x=>row(box,x));};
  list("events",data.events.map(e=>date(e.at)+" / "+e.project+" / "+e.kind));
  list("timeline",data.timeline.map(s=>date(s.start)+" / "+s.project+" / "+s.editor+" / "+s.seconds+"s"));
  list("diagnostics",Object.entries(data.diagnostics).map(([k,v])=>k+" / "+(v??"unavailable")));
  for(const id of ["recommendations","excluded"])list(id,data[id]);
  const project=reset("project"),category=reset("category");
  for(const p of data.projects)add(project,"option",p.name).value=p.id;
  for(const c of data.categories)add(category,"option",c);
}
$("login").onsubmit=e=>{e.preventDefault();key=$("key").value;$("key").value="";refresh();};
$("lock").onclick=()=>location.reload();
$("refresh").onclick=()=>refresh();
$("scan").onclick=()=>change("scan");
$("pause").onclick=()=>change(data.paused?"resume":"pause");
$("learning").onclick=()=>change("learning",data.learning?"0":"1");
$("clear").onclick=()=>{if(confirm("Erase all development sessions, event history and solution links?"))change("clear","",{confirm:true});};
$("retention").onsubmit=e=>{e.preventDefault();if(confirm("Apply retention and remove older records?"))change("retention",$("days").value,{confirm:true});};
$("exclude").onsubmit=e=>{e.preventDefault();change("exclude",$("path").value);};
$("solution").onsubmit=e=>{e.preventDefault();change("link",$("memory").value,{project:$("project").value,kind:$("category").value});};
$("node").onchange=graph;
$("search").oninput=projects;
function filesystem(){
  const f=data.filesystem, box=reset("fsStats");
  const stats=[
    ["Files",f.files],["Folders",f.directories],["Automatic projects",data.projects.filter(p=>p.automatic).length],
    ["Scan",f.running?"Running":"Idle"],["Last completed",f.last?date(f.last):"Pending"],
    ["Next reconciliation",f.next?date(f.next):"Due"],["Duration",f.duration?f.duration.toFixed(1)+" seconds":"Pending"],
    ["SQLite",(f.bytes/1048576).toFixed(1)+" MB"],["Search",f.fts?"FTS5":"SQLite"],
    ["Watch errors",f.watch_errors],["Directories visited",data.diagnostics.visited],["Queued",data.diagnostics.queued]
  ];
  for(const [name,value] of stats)add(add(box,"div",name),"strong",value);
  const drives=reset("fsDrives",f.drives);
  for(const d of f.drives)add(drives,"button",d.root+(d.online?" Online":" Offline"),()=>browse("",d.root));
  const events=reset("fsEvents");
  for(const [path,reason] of f.inaccessible)row(events,reason+" / "+path);
  for(const [at,kind,path] of f.events)row(events,date(at)+" / "+kind+" / "+path);
}
let requestId=0;
async function browse(q="",parent="",offset=0){
  const id=++requestId;
  const params=new URLSearchParams({q,offset});
  if(parent!==null)params.set("parent",parent);
  const box=reset("fsResults");
  try {
    const res=await fetch("/api/workspace/files?"+params,{headers:{"X-Memory-Key":key},cache:"no-store",redirect:"error"});
    if(!res.ok)throw Error("Search unavailable");
    const items=await res.json();
    if(id!==requestId)return;
    if(parent)add(box,"button","Up",()=>browse("",parent.replace(/[\\/]$/,"").replace(/[^\\/]+$/,"").replace(/([^:])[\\/]$/,"$1")));
    if(!items.length)add(box,"p","No matching entries.");
    for(const item of items){
      const r=row(box);
      if(item.directory)add(r,"button",item.name,()=>browse("",item.path));
      add(r,"span",item.path);
      if(!item.directory && ["txt","md","tex"].includes(item.ext)){
        add(r,"button","Check text",async()=>{
          const phrase=prompt("Search only "+item.path+" for this phrase (UTF-8, up to 1 MiB)");
          if(!phrase || !confirm("Allow ORION to read "+item.path+" once?"))return;
          try{
            const res=await fetch("/api/workspace/contains",{method:"POST",redirect:"error",cache:"no-store",
              headers:{"X-Memory-Key":key,"Content-Type":"application/json"},
              body:JSON.stringify({entry_id:item.id,path:item.path,phrase,confirm:true})});
            if(!res.ok)throw Error("File unavailable, changed or unsupported");
            $("message").textContent=(await res.json()).matched?"Phrase found.":"Phrase absent.";
          }catch(e){$("message").textContent=e.message;}
        });
      }
      add(r,"small",item.category+" / "+Math.round(item.confidence*100)+"% / "+date(item.modified));
    }
    if(offset)add(box,"button","Previous",()=>browse(q,parent,offset-50));
    if(items.length===50)add(box,"button","Next",()=>browse(q,parent,offset+50));
  }catch(e){$("message").textContent=e.message;}
}
$("fsSearch").onsubmit=e=>{e.preventDefault();browse($("fsQuery").value,null);};
$("roots").onclick=()=>browse();
$("target").onsubmit=e=>{e.preventDefault();change("target",$("folder").value);};
for(const id of ["rebuild","delete_index"])$(id).onclick=()=>{
  if(confirm("Clear indexed metadata? Files and project history are preserved.")){
    reset("fsResults");change(id,"",{confirm:true});
  }
};

async function askOrion(text) {
  if (!text || $("ask").disabled) return;
  $("fresh").disabled = $("ask").disabled = true;
  const turns = $("turns");
  const post = async (path, body) => {
    const res = await fetch(path, {method:"POST",cache:"no-store",redirect:"error",
      headers:{"X-Memory-Key":key,"Content-Type":"application/json"},body:JSON.stringify(body)});
    if (!res.ok) throw Error("Request failed ("+res.status+").");
    return res.json();
  };
  try {
    row(turns,"You / "+text);
    let response = await post("/chat",{text,session_id:"desktop"});
    if (response.confirm) {
      const approved = confirm("Allow this operation once?\n"+response.confirm.what);
      response = await post(approved?"/confirm":"/reject",{id:response.confirm.id});
    }
    if (text==="new conversation") turns.replaceChildren();
    row(turns,"ORION / "+response.reply);
    await conversationInfo();
    while (turns.children.length>20) turns.firstChild.remove();
  } catch (error) {
    row(turns,error.message);
  } finally {
    $("fresh").disabled = $("ask").disabled = false;
  }
}
$("conversation").onsubmit = event => {
  event.preventDefault();
  const text = $("utterance").value.trim();
  $("utterance").value="";
  askOrion(text);
};
$("fresh").onclick=()=>askOrion("new conversation");
