"use strict";
const data = JSON.parse(document.getElementById("graph-data").textContent);
const routes = data.routes;
const $ = id => document.getElementById(id);
const svgNS = "http://www.w3.org/2000/svg";
const occurrenceMap = new Map();
const routeInfo = routes.map((route, i) => {
  let count=0, depth=0, uncached=0;
  const searchable=[route.path,route.name,route.kind,...route.methods];
  const visit=(nodes,d)=>nodes.forEach(node=>{
    count++;depth=Math.max(depth,d);if(!node.use_cache)uncached++;
    searchable.push(node.name,node.module,node.parameter);
    if(node.callable_id!==null){
      if(!occurrenceMap.has(node.callable_id))occurrenceMap.set(node.callable_id,{node,routes:new Set(),count:0});
      const entry=occurrenceMap.get(node.callable_id);entry.routes.add(i);entry.count++;
    }
    visit(node.dependencies,d+1);
  });
  visit(route.dependencies,1);
  const methods=route.kind==="websocket"?["WS"]:route.methods;
  return {route,i,count,depth,uncached,methods,search:[...methods,...searchable].filter(Boolean).join(" ").toLowerCase()};
});
const shared = [...occurrenceMap.values()].filter(e=>e.routes.size>1);
$("metric-routes").textContent=routes.length;
$("metric-deps").textContent=occurrenceMap.size;
$("metric-shared").textContent=shared.length;
$("metric-uncached").textContent=routeInfo.reduce((a,r)=>a+r.uncached,0);
let filter="ALL", selected=-1, mode="graph", zoom=1, baseW=0, baseH=0;
const make=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;};
const svg=(tag,attrs={})=>{const e=document.createElementNS(svgNS,tag);for(const [k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;};
const short=(s,n=25)=>String(s??"").length>n?String(s).slice(0,n-1)+"…":String(s??"");
const label=n=>n.name?.split(".").at(-1)||"Unknown dependency";
const isShared=n=>n.callable_id!==null && occurrenceMap.get(n.callable_id)?.routes.size>1;
const routeLabel=r=>r.methods.join("/")+" "+r.route.path;
const search=$("search");
for(const method of ["ALL",...new Set(routeInfo.flatMap(r=>r.methods))]){
  const b=make("button",method==="ALL"?"active":"",method);
  b.type="button";b.addEventListener("click",()=>{
    filter=method;for(const child of $("filters").children)child.classList.toggle("active",child===b);
    renderRoutes();
  });$("filters").append(b);
}
function renderRoutes(){
  const q=search.value.trim().toLowerCase();
  const shown=routeInfo.filter(r=>(filter==="ALL"||r.methods.includes(filter))&&r.search.includes(q));
  $("route-count").textContent=shown.length;
  $("routes").replaceChildren();
  shown.forEach(r=>{
    const button=make("button","route-btn"+(r.i===selected?" selected":""));button.dataset.routeIndex=r.i;
    button.setAttribute("aria-label",routeLabel(r));button.setAttribute("aria-pressed",r.i===selected);
    const line=make("span","route-line");
    r.methods.forEach(m=>line.append(make("span","method "+m,m)));
    const p=make("span","route-path",r.route.path);p.title=r.route.path;line.append(p);button.append(line);
    button.append(make("span","route-note",r.count+" dependencies · depth "+r.depth));
    button.addEventListener("click",()=>selectRoute(r.i));$("routes").append(button);
  });
  if(!shown.length){
    $("routes").append(make("div","empty","No matching endpoints"));
    selected=-1;renderGraph();
  }else if(!shown.some(r=>r.i===selected)){selectRoute(shown[0].i);}
}
function selectRoute(i){
  selected=i; mode="graph"; setMode();
  for(const button of $("routes").querySelectorAll("button")){const yes=+button.dataset.routeIndex===i;button.classList.toggle("selected",yes);button.setAttribute("aria-pressed",yes);}
  renderGraph();
}
function inspect(node,group){
  $("graph").querySelectorAll(".graph-node").forEach(e=>e.classList.toggle("selected",e===group));
  const panel=$("details");panel.replaceChildren();const r=routeInfo[selected];
  if(!r){panel.append(make("div","empty","Choose a route to inspect its dependencies."));return;}
  const root=node===null;
  const add=(cls,txt)=>panel.append(make("div",cls,txt));
  add("detail-type",root?"ENDPOINT":"DEPENDENCY");
  add("detail-name",root?r.route.name:node.name||"Unknown");
  add("detail-module",root?r.route.path:node.module||"Unknown module");
  const grid=make("div","detail-grid");panel.append(grid);
  const row=(k,v,cls="")=>{const el=make("div","detail-row");el.append(make("span","",k),make("strong",cls,String(v)));grid.append(el);};
  if(root){row("Methods",r.methods.join(", "));row("Dependency occurrences",r.count);row("Max depth",r.depth);row("Uncached occurrences",r.uncached);}
  else{
    row("Callable ID",node.callable_id===null?"—":"#"+node.callable_id);
    row("Injected parameter",node.parameter??"Route/router-level");
    row("Execution",node.execution);row("Use cache",node.use_cache?"Enabled":"Disabled",node.use_cache?"yes":"no");
    row("Declared scope",node.scope??"Default / unspecified");
    row("Child dependencies",node.dependencies.length);
    const entry=occurrenceMap.get(node.callable_id);
    add("detail-section","USED BY "+(entry?.routes.size??0)+" ROUTES");
    const related=make("div","related");panel.append(related);
    for(const i of entry?.routes??[]){
      const b=make("button","",routeLabel(routeInfo[i]));
      b.addEventListener("click",()=>{search.value="";filter="ALL";[...$("filters").children].forEach(c=>c.classList.toggle("active",c.textContent==="ALL"));selectRoute(i);renderRoutes();});related.append(b);
    }
  }
  add("callout","Static introspection only. Cache and scope describe declarations, not measured runtime behavior.");
}
function renderGraph(){
  const graph=$("graph");graph.replaceChildren();
  if(selected<0){$("selected-route").textContent="No matching endpoint";$("selected-subtitle").textContent="";$("graph-summary").textContent="";$("empty").hidden=false;graph.style.width="0";graph.style.height="0";inspect(null,null);return;}
  const r=routeInfo[selected];$("empty").hidden=true;
  $("selected-route").textContent=routeLabel(r);
  $("selected-subtitle").textContent=r.route.name+" · "+r.count+" declared dependency occurrences";
  $("graph-summary").textContent="Depth "+r.depth+" · "+r.uncached+" uncached";
  const w=196,h=77,gapX=55,gapY=26,pad=36,nodes=[],edges=[];
  let leaf=0;
  function visit(node,d,parent){
    const item={node,d,x:pad+d*(w+gapX),y:0};nodes.push(item);
    const kids=node===null?r.route.dependencies:node.dependencies;
    if(!kids.length){item.y=pad+leaf++*(h+gapY);}
    else{const cs=kids.map(c=>visit(c,d+1,item));item.y=(cs[0].y+cs.at(-1).y)/2;}
    if(parent)edges.push([parent,item]);return item;
  }
  visit(null,0,null);
  baseW=Math.max(...nodes.map(n=>n.x+w))+pad;
  baseH=Math.max(...nodes.map(n=>n.y+h))+pad;
  const width=Math.max(baseW,$("canvas").clientWidth);
  const height=Math.max(baseH,$("canvas").clientHeight);
  const yOffset=Math.max(0,(height-baseH)/2);
  baseW=width;baseH=height;
  graph.setAttribute("viewBox","0 0 "+baseW+" "+baseH);
  for(const [a,b] of edges){
    const ax=a.x+w,ay=a.y+h/2+yOffset,bx=b.x,by=b.y+h/2+yOffset,mid=(ax+bx)/2;
    graph.append(svg("path",{d:"M"+ax+" "+ay+" C"+mid+" "+ay+" "+mid+" "+by+" "+bx+" "+by,class:"graph-edge"}));
    graph.append(svg("path",{d:"M"+(bx-5)+" "+(by-3)+" L"+bx+" "+by+" L"+(bx-5)+" "+(by+3),class:"graph-edge"}));
  }
  let initial=null;
  for(const item of nodes){
    const n=item.node,root=n===null,sharedNode=!root&&isShared(n),y=item.y+yOffset;
    const group=svg("g",{class:"graph-node"+(root?" root":sharedNode?" shared":""),transform:"translate("+item.x+","+y+")",role:"button",tabindex:"0","aria-label":root?routeLabel(r):n.name||"Unknown dependency"});
    const tooltip=svg("title");tooltip.textContent=root?routeLabel(r):[n.module,n.name].filter(Boolean).join(".");group.append(tooltip);if(!root)group.dataset.callableId=String(n.callable_id);
    group.append(svg("rect",{width:w,height:h,rx:10,class:"node-card"}),svg("rect",{x:12,y:12,width:7,height:7,rx:2,class:"node-mark"}));
    const kind=svg("text",{x:25,y:19,class:"node-kind"});kind.textContent=root?"ENDPOINT":sharedNode?"SHARED DEPENDENCY":"DEPENDENCY";group.append(kind);
    const title=svg("text",{x:12,y:40,class:"node-title"});title.textContent=short(root?r.route.path:label(n),24);group.append(title);
    const sub=svg("text",{x:12,y:59,class:"node-subtitle"});sub.textContent=short(root?r.methods.join(" · ")+"  /  "+r.count+" deps":(n.parameter??"route-level")+" · "+(n.use_cache?"cached":"uncached"),32);group.append(sub);
    const activate=()=>inspect(n,group);group.addEventListener("click",activate);group.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();activate();}});
    graph.append(group);if(root)initial=group;
  }
  // Select the first shared dependency when possible, otherwise the root.
  const sharedItem=nodes.findIndex(n=>n.node&&isShared(n.node));
  if(sharedItem>=0)inspect(nodes[sharedItem].node,graph.querySelectorAll(".graph-node")[sharedItem]);else inspect(null,initial);
  fit();$("canvas").scrollLeft=0;$("canvas").scrollTop=0;
}
function applyZoom(){if(!baseW)return;$("graph").style.width=baseW*zoom+"px";$("graph").style.height=baseH*zoom+"px";$("zoom-label").textContent=Math.round(zoom*100)+"%";}
function fit(){if(!baseW)return;zoom=Math.max(.45,Math.min(1,($("canvas").clientWidth-3)/baseW,($("canvas").clientHeight-3)/baseH));applyZoom();}
$("plus").addEventListener("click",()=>{zoom=Math.min(2.5,zoom+.12);applyZoom();});
$("minus").addEventListener("click",()=>{zoom=Math.max(.3,zoom-.12);applyZoom();});
$("fit").addEventListener("click",fit);
search.addEventListener("input",renderRoutes);
function setMode(){
  $("graph-tab").classList.toggle("active",mode==="graph");$("index-tab").classList.toggle("active",mode==="index");
  $("canvas").hidden=mode!=="graph";$("canvas-toolbar").hidden=mode!=="graph";$("shared-index").hidden=mode!=="index";
}
$("graph-tab").addEventListener("click",()=>{mode="graph";setMode();renderGraph();});
$("index-tab").addEventListener("click",()=>{
  mode="index";setMode();const list=$("shared-index");list.replaceChildren();
  if(!shared.length)list.append(make("div","empty","No callables are shared across routes."));
  [...shared].sort((a,b)=>b.routes.size-a.routes.size).forEach(entry=>{
    const row=make("div","shared-row"),title=make("div");title.append(make("strong","",label(entry.node)),make("small","",entry.node.module+" · "+entry.routes.size+" routes · "+entry.count+" occurrences"));row.append(title);
    const b=make("button","","Explore →");b.addEventListener("click",()=>{search.value="";filter="ALL";[...$("filters").children].forEach(c=>c.classList.toggle("active",c.textContent==="ALL"));selectRoute([...entry.routes][0]);renderRoutes();const el=[...$("graph").querySelectorAll(".graph-node")].find(e=>e.dataset.callableId===String(entry.node.callable_id));el?.dispatchEvent(new Event("click"));});row.append(b);list.append(row);
  });
});
$("theme").addEventListener("click",()=>{const root=document.documentElement;root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";$("theme").textContent=root.dataset.theme==="dark"?"☀":"☾";});
$("export").addEventListener("click",()=>{const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const link=make("a");link.href=url;link.download="routelens-graph.json";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);});
renderRoutes();
if(!routes.length)inspect(null,null);
