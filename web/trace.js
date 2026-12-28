'use strict';
let trace=null, traceOptions={}, focusIndex=0, graphMode=false, traceLimit=50;
let conclusion='待核实', memo='', scopeFilter='all', searchTerm='', searchLimit=20;
function clearTrace(){
 trace=null;traceOptions={};focusIndex=0;traceLimit=50;conclusion='待核实';memo='';
 searchTerm='';scopeFilter='all';searchLimit=20;
}
function searchEvents(){
 const term=searchTerm.trim().toLowerCase();
 const matched=report.events.filter(e=>[e.account,e.ip,e.line,e.logon,e.terminal,e.sid].some(v=>v!=null&&String(v).toLowerCase().includes(term))).reverse();
 return table(['时间 UTC','账号','来源','记录 / 行','操作'],matched.slice(0,searchLimit).map(e=>`<tr><td>${showTime(e.time)}</td><td>${esc(e.account)}</td><td>${esc(e.ip)}</td><td>${e.line}</td><td>${btn('trace-open','调查','link',`data-id="${e.line}"`)}</td></tr>`).join(''))+
 `<footer>匹配 ${matched.length} 条 ${matched.length>searchLimit?btn('trace-more-search','更多记录'):''}</footer>`;
}
function tracePage(){
 if(!trace)return `<section class="panel stack"><div class="heading"><h2>选择调查起点</h2>${btn('trace-demo','体验虚构案例')}</div>
 <input id="traceSearch" aria-label="查找记录" value="${esc(searchTerm)}" placeholder="输入账号、IP、会话 ID 或记录编号">
 <div id="traceResults">${searchEvents()}</div></section>`;
 const anchor=trace.events.find(e=>e.relation==='起点');
 const selected=trace.events[focusIndex];
 const count=trace.events.filter(e=>e.relation==='同会话').length;
 const lines=trace.events.map((e,i)=>({e,i})).filter(({e})=>scopeFilter==='all'||e.relation==='起点'||e.relation===scopeFilter);
 const visible=lines.slice(0,traceLimit);
 if(!visible.some(x=>x.e===anchor))visible.unshift({e:anchor,i:trace.events.indexOf(anchor)});
 const item=({e,i})=>`<button data-act="trace-pick" data-id="${i}" aria-pressed="${i===focusIndex}" class="eventRow ${i===focusIndex?'chosen':''} ${e.relation==='同会话'?'certain':e.relation==='排除'?'excluded':e.relation==='起点'?'origin':'possible'}"><time>${e.time.slice(5,10)}　${e.time.slice(11,19)}</time><span>${esc(e.title)}<small>${e.code||'CSV'} · #${e.line}</small></span><b>${e.relation}</b></button>`;
 const who=selected.account||selected.creator;
 const fields=[['时间 UTC',selected.stamp||selected.time],['记录来源',selected.channel||'CSV'],['记录编号',selected.line],['主机',selected.host],['账号',who],['用户 SID',selected.sid],['来源地址',selected.ip],['工作站',selected.workstation],['登录类型',selected.kind],['状态码',selected.status],['登录标识',selected.logon],['终端会话',selected.terminal],['创建者会话',selected.subject],['目标会话',selected.target],['目标账号',selected.targetUser],['进程 ID',selected.pid]];
 return `<div class="stack"><section class="panel traceSummary"><div><small>${trace.source} · 快照 ${showTime(trace.created)} UTC</small><h2>${esc(anchor.account)}　·　${esc(anchor.ip)}</h2>
 <small>${trace.address.type} · ${esc(trace.address.attribution)}　｜　${trace.events.length} 条记录 · ${count} 条同会话</small></div>
 <div class="tools"><select id="traceWindow" aria-label="调查窗口">${options({30:'前 10 分 / 后 30 分',120:'前 10 分 / 后 2 小时',1440:'前 10 分 / 后 24 小时'},traceOptions.minutes||30)}</select>${btn('trace-reset','重新选择')}${btn('trace-export','导出调查','primary')}</div></section>
 ${trace.gaps.length?`<div class="warning">${trace.gaps.map(esc).join(' · ')}</div>`:''}
 <div class="traceGrid"><section class="panel"><div class="heading"><div class="row">${btn('trace-time','时间线',graphMode?'ghost':'primary')}${btn('trace-tree','关系图',graphMode?'primary':'ghost')}</div>
 <select id="traceFilter" aria-label="关联类型">${options({all:'全部关系',同会话:'同会话',线索:'线索',待核实:'待核实',排除:'排除'},scopeFilter)}</select></div>
 ${graphMode?`<div class="tools zoomTools">${btn('trace-minus','−') }${btn('trace-fit','居中')}${btn('trace-plus','＋')}<small>拖动平移 · 虚线为线索</small></div>`:''}
 <div class="traceRows">${graphMode?relationChart(visible):visible.map(item).join('')}</div>
 ${lines.length>traceLimit?btn('trace-more','再显示 50 条','link'):''}</section>
 <section id="traceEvidence" class="panel stack"><div><small>证据详情 · ${selected.relation}</small><h2>${esc(selected.title)}</h2></div>
 <dl>${fields.filter(f=>f[1]!=null).map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
 <div class="traceReason">${esc(selected.reason)}</div>
 <label class="field">调查结论<select id="judgment">${['待核实','本人操作','疑似异常','证据不足'].map(s=>`<option ${conclusion===s?'selected':''}>${s}</option>`).join('')}</select></label>
 <textarea id="memo" aria-label="调查备注" maxlength="1200" placeholder="仅本次快照保留，导出前请核对备注">${esc(memo)}</textarea>
 <small>结论独立于告警复核。重新选择或关闭页面会清空调查。</small></section></div></div>`;
}
async function openTrace(opts){
 busy=true;
 try{
  const res=await fetch('/api/trace',{method:'POST',headers:{'Content-Type':'application/json','X-LoginWatch':'1'},body:JSON.stringify({...opts,id:batch.id,session:batch.live?.session,revision:batch.live?.revision})});
  const data=await res.json();
  if(!res.ok)throw Error(data.error||'无法读取证据');
  modal.close();
  if(opts.line!==traceOptions.line||opts.example!==traceOptions.example)clearTrace();
  trace=data;traceOptions=opts;traceLimit=50;
  focusIndex=trace.events.findIndex(e=>e.relation==='起点');
  navigate('trace');
 }finally{busy=false;}
}
function exportTrace(raw){
 const aliases=new Map();
 function mask(k,v){
  if(raw||!v)return v;
  const key=k+'|'+v;
  if(!aliases.has(key))aliases.set(key,k+'-'+(aliases.size+1));
  return aliases.get(key);
 }
 const records=trace.events.map(e=>{
  if(raw)return e;
  return {line:e.line,code:e.code,time:e.time,relation:e.relation,reason:e.reason,
   title:e.code===4688?'创建进程':e.title,account:mask('账号',e.account||e.creator),ip:mask('地址',e.ip),host:mask('主机',e.host),
   logon:mask('会话',e.logon),subject:mask('会话',e.subject),target:mask('会话',e.target)};
 });
 return {...trace,events:records,address:raw?trace.address:{type:trace.address.type},conclusion,
  memo:raw?memo:'已省略',redacted:!raw,version:'1.2.0'};
}
function preview(){
 const data=exportTrace($('#rawTrace').checked);
 $('#tracePreview').textContent=JSON.stringify(data,null,2);
}
function downloadTrace(html){
 const raw=$('#rawTrace').checked, data=exportTrace(raw);
 const payload=html?`<!doctype html><meta charset="utf-8"><title>LoginWatch 调查报告</title><style>body{font:15px/1.6 sans-serif;margin:4%;overflow-wrap:anywhere}td,th{padding:8px;text-align:left;border-bottom:1px solid #ccc}table{border-collapse:collapse;width:100%}tr{break-inside:avoid}pre{white-space:pre-wrap}</style><h1>LoginWatch · ${data.conclusion}</h1><p>${data.source} · ${data.created} · ${raw?'含敏感字段':'脱敏'} · v1.2.0</p><p>${esc(data.gaps.join(' · '))}</p><p>备注　${esc(data.memo)}</p><table><thead><tr><th>时间 UTC</th><th>事件</th><th>关联</th><th>依据</th></tr></thead><tbody>${data.events.map(e=>`<tr><td>${e.time}</td><td>#${e.line} ${esc(e.title)}</td><td>${e.relation}</td><td>${esc(e.reason)}</td></tr>`).join('')}</tbody></table><h2>证据与查询参数</h2><pre>${esc(JSON.stringify(data,null,2))}</pre>`:JSON.stringify(data,null,2);
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([payload],{type:html?'text/html':'application/json'}));
 link.download='LoginWatch-trace-'+trace.anchor+(html?'.html':'.json');
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
}
async function traceAction(act,id){
 switch(act){
 case 'trace-alert':return openTrace({line:report.alerts[id-1].evidence.at(-1),alert:id});
 case 'trace-open':return openTrace({line:id});
 case 'trace-demo':return openTrace({example:true});
 case 'trace-reset':clearTrace();if(batch.live)await request('load',{id:-1});break;
 case 'trace-tree':graphMode=true;break;
 case 'trace-plus':case 'trace-minus':case 'trace-fit':return zoomGraph(act);
 case 'trace-time':graphMode=false;break;
 case 'trace-more':traceLimit+=50;break;
 case 'trace-more-search':searchLimit+=20;break;
 case 'trace-pick':focusIndex=id;break;
 case 'trace-export':
  dialog('导出调查报告',`<p>默认隐藏账号、主机、地址、进程名和备注。导出包含整个调查快照，不受视图筛选影响。</p><label class="row"><input type="checkbox" id="rawTrace">包含原始标识和备注</label><pre id="tracePreview"></pre><div class="tools">${btn('trace-json','保存 JSON','primary')}${btn('trace-html','可打印 HTML')}</div>`);preview();return;
 case 'trace-json':return downloadTrace(false);
 case 'trace-html':return downloadTrace(true);
 }
 const top=$('.traceRows')?.scrollTop||0;
 const view=$('#relations')?.getAttribute('viewBox');
 render();
 if($('.traceRows'))$('.traceRows').scrollTop=top;
 if(view && $('#relations') && act==='trace-pick')$('#relations').setAttribute('viewBox',view);
 if(act==='trace-pick'){
  $('.eventRow.chosen')?.focus({preventScroll:true});
  if(innerWidth<850)$('#traceEvidence').scrollIntoView();
 }
}
document.addEventListener('input',e=>{
 if(e.target.id==='traceSearch'){
  searchTerm=e.target.value;searchLimit=20;$('#traceResults').innerHTML=searchEvents();
 }
 if(e.target.id==='memo')memo=e.target.value;
});
document.addEventListener('change',e=>{
 if(e.target.id==='traceWindow')openTrace({...traceOptions,minutes:Number(e.target.value)}).catch(fail);
 if(e.target.id==='traceFilter'){scopeFilter=e.target.value;traceLimit=50;focusIndex=trace.events.findIndex(e=>e.relation==='起点');render();}
 if(e.target.id==='judgment')conclusion=e.target.value;
 if(e.target.id==='rawTrace')preview();
});

function relationChart(items){
 const root=items.find(x=>x.e.relation==='起点');
 const others=items.filter(x=>x!==root).sort((a,b)=>Number(a.e.relation==='排除')-Number(b.e.relation==='排除'));
 const height=Math.max(270,others.length*72+30);
 const mid=Math.min(height/2,250);
 const node=({e,i},x,y)=>{
  const state={'线索':'possible','待核实':'possible','排除':'excluded','同会话':'certain','起点':'origin'}[e.relation];
  return `<g data-act="trace-pick" data-id="${i}" tabindex="0" role="button" aria-label="${esc(e.title)} ${e.line}" class="eventRow graphNode ${state} ${focusIndex===i?'chosen':''}" transform="translate(${x},${y})">
   <rect x="0" y="-27" rx="10" width="204" height="54"/>
   <text x="12" y="-5">${esc(e.title.slice(0,20))}</text>
   <text x="12" y="15" class="sub">${e.relation} · #${e.line} · ${e.time.slice(11,19)}</text></g>`;
 };
 const paths=others.map(({e},i)=>{
  if(e.relation==='排除')return '';
  const y=42+i*72;
  return `<path d="M220 ${mid} C306 ${mid} 280 ${y} 382 ${y}" fill="none" stroke="${e.relation==='同会话'?'var(--accent)':'var(--mid)'}" stroke-width="1.8" stroke-dasharray="${e.relation==='同会话'?'none':'5 5'}"/>`;
 }).join('');
 return `<svg id="relations" viewBox="0 0 604 ${height}" data-height="${height}" height="${height}" width="604" aria-label="关联图">
 ${paths}${node(root,16,mid)}${others.map((x,i)=>node(x,382,42+i*72)).join('')}</svg>`;
}
function zoomGraph(action){
 const svg=$('#relations'),b=svg.viewBox.baseVal;
 if(action==='trace-fit'){
  svg.setAttribute('viewBox',`0 0 604 ${svg.dataset.height}`);
  $('.traceRows').scrollTo(0,0);return;
 }
 const factor=action==='trace-plus'?0.8:1.25;
 if(b.width*factor<190||b.width*factor>1600)return;
 b.x+=b.width*(1-factor)/2;b.y+=b.height*(1-factor)/2;
 b.width*=factor;b.height*=factor;
}
document.addEventListener('keydown',e=>{
 if(e.target.matches('.graphNode')&&['Enter',' '].includes(e.key)){
  e.preventDefault();traceAction('trace-pick',Number(e.target.dataset.id));
 }
});
document.addEventListener('pointerdown',e=>{
 const svg=e.target.closest('#relations');
 if(!svg||e.target.closest('.graphNode'))return;
 svg.setPointerCapture(e.pointerId);
 const b=svg.viewBox.baseVal,scale=b.width/svg.clientWidth;
 const ox=b.x,oy=b.y;
 svg.onpointermove=p=>{b.x=ox+(e.clientX-p.clientX)*scale;b.y=oy+(e.clientY-p.clientY)*scale;};
 svg.onlostpointercapture=()=>svg.onpointermove=null;
});
