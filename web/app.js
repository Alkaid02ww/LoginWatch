'use strict';
const $ = s => document.querySelector(s);
const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const fmt = n => n==null?'未覆盖':n.toLocaleString('en-US');
const icons = {
 trace:'M10 10a4 4 0 1 0 0-8 4 4 0 1 0 0 8 M10 10v4H4v4m6-4h9v4M2 18h4v4H2zM17 18h4v4h-4z',
 home:'M3 10 12 3l9 7v11h-6v-7H9v7H3Z',
 logs:'M5 2h10l4 4v16H5z M14 2v5h5 M8 11h8m-8 4h8m-8 4h5',
 alerts:'M5 10a7 7 0 0 1 14 0q0 6 3 7H2q3-1 3-7 M10 21h4',
 rules:'M12 2 3 6v6q0 6 9 10 9-4 9-10V6z M8 12l3 3 5-6',
 reports:'M4 20v-7m8 7V4m8 16V9',
 settings:'M9 3h6l1 3 3 1 2 5-2 2v3l-4 4-3-1-3 1-4-4v-3l-2-2 2-5 3-1z M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0 M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 moon:'M20 15A9 9 0 0 1 9 3a9.5 9.5 0 1 0 11 12Z',
 upload:'M12 16V3M6 9l6-6 6 6M3 14v7h18v-7',
 next:'m9 6 6 6-6 6',close:'M5 5l14 14M19 5 5 19',arrow:'M6 18 18 6M7 6h11v11'
};
const icon = key => `<svg class="ico" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[key]}"/></svg>`;
const btn = (act,label,cls='',extra='') => `<button type="button" data-act="${act}" class="${cls}" ${extra}>${label}</button>`;
const options = (obj,current) => Object.entries(obj).map(([key,label])=>`<option value="${esc(key)}" ${key==current?'selected':''}>${esc(label)}</option>`).join('');
const pages = {home:'安全概览',logs:'登录日志',alerts:'告警中心',trace:'事件溯源',rules:'检测规则',reports:'分析报告',settings:'系统设置'};
const levels = {'高':'high','中':'mid','低':'low'};
const pill = a => `<span class="pill ${levels[a.level]}">${a.level}危</span>`;
const date = ts => ts.slice(0,10);
const showTime = ts => ts.slice(0,19).replace('T',' ');
const modal = $('#modal');
let batch, report, rows, alerts, byLine, start, end, busy=false, timer;
let page='home', range=7, offset=0, query='', filter='', statusFilter='';
let theme=localStorage.theme || (matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');
document.documentElement.classList.toggle('dark',theme==='dark');

async function request(action, payload={}) {
 if (busy) return;
 busy=true;
 try {
  const response=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-LoginWatch':'1'},body:JSON.stringify({id:batch?.id,revision:batch?.live?.revision,session:batch?.live?.session,...payload})});
  const data=await response.json();
  if(!response.ok) throw Error(data.error||'请求未成功');
  if(data.deleted) return true;
  if(batch && (data.id!==batch.id || data.live?.session!==batch.live?.session)) clearTrace();
  batch=data;
  report=batch.report;
  byLine=new Map(report.events.map(e=>[e.line,e]));
  localStorage.batch=batch.id;
  if(!['review','notifications','test-notice'].includes(action)&&!payload.refresh){range=action==='import'||batch.id!==1?0:7; reset();}
  modal.close();
  render();
  return true;
 } finally {busy=false;}
}
function notify(message){
 clearTimeout(timer);
 $('#toast').textContent=message;
 $('#toast').hidden=false;
 timer=setTimeout(()=>$('#toast').hidden=true,3500);
}
function fail(err){
 const el=$('#problem');
 if(el) el.textContent=err.message;
 else notify(err.message);
}
function reset(){offset=0;query=filter=statusFilter='';}
function navigate(key){
 page=key;reset();render();window.scrollTo(0,0);
}
function render(){
 const events=report.events;
 const finalDay=date(events.at(-1)?.time||new Date().toISOString());
 end=Date.parse(finalDay);
 start=range?end-(range-1)*86400000:Date.parse(date(events[0]?.time||finalDay));
 rows=events.filter(e=>Date.parse(e.time)>=start);
 alerts=report.alerts.filter(a=>Date.parse(a.time)>=start).reverse();
 const pending=alerts.filter(a=>!a.reviewed).length;
 const nav=k=>btn('nav',icon(k)+pages[k]+(k==='alerts'&&pending?`<span class="badge" title="待复核">${pending}</span>`:''),k===page?'active':'',`data-key="${k}" ${k===page?'aria-current="page"':''}`);
 $('#side').innerHTML=`<div class="brand"><svg viewBox="0 0 36 36" aria-hidden="true"><path fill="currentColor" d="M2 33 14 4q1-2 3-2h10L15 33Z"/><path fill="currentColor" opacity=".7" d="m2 33 13-12h20l-5 12Z"/></svg>LoginWatch</div>
 <nav>${Object.keys(pages).filter(k=>k!=='settings').map(nav).join('')}</nav><nav class="bottom">${nav('settings')}<div class="profile row"><span class="avatar">A</span>Alkaid</div></nav>`;
 const select=`<select id="range" aria-label="时间范围">${options({0:'全部时间',1:'最近一天',7:'近 7 天',30:'近 30 天'},range)}</select>`;
 document.title=pages[page]+' · LoginWatch';
 $('#heading').innerHTML=`<div><h1>${pages[page]}</h1>${btn('history','<span class="ellipsis">'+esc(batch.name)+'</span>'+icon('next'),'source ghost','title="切换批次"')}</div><div class="tools">${btn('theme',icon(theme==='dark'?'sun':'moon'),'','aria-label="切换主题" title="切换主题"')}${['home','logs','alerts'].includes(page)?select:''}${btn('import',icon('upload')+'导入日志','primary')}</div>`;
 const warning=report.errors.length?btn('errors',`已跳过 ${report.errors.length} 条无效记录 · 查看行号和原因`,'warning'):'';
 const scope=`<footer><span class="wrap">#${batch.id} · ${esc(batch.name)}　${['home','logs','alerts'].includes(page)?new Date(start).toISOString().slice(0,10)+' — '+finalDay:'完整批次'} UTC</span>${btn('history','切换批次','link')}</footer>`;
 const banner=batch.monitorEnabled?`<section class="livebar">
 <div class="grow"><strong>${batch.live?'Windows 实时监控':'离线分析'}</strong>
 <div id="health" class="muted">${batch.live?health(batch.live):'当前展示独立批次，后台监控继续运行'}</div></div>
 ${btn('mode',batch.live?'查看模拟数据':'返回实时监控')}</section>`:'';
 $('#content').innerHTML=banner+warning+({home:overview,logs:list,alerts:list,trace:tracePage,rules:rulesForm,reports:reportsPage,settings:settingsPage}[page]())+scope;
 if($('#plot')) draw();
 if($('#results')) updateList();
}

function overview(){
 const n=rows.length;
 const prev=report.events.filter(e=>Date.parse(e.time)<start && Date.parse(e.time)>=start-range*86400000).length;
 const change=prev&&range&&Date.parse(date(report.events[0].time))<=start-range*86400000?(n-prev)/prev*100:null;
 const stats=Object.keys(levels).map(level=>[level,alerts.filter(a=>a.level===level).length]);
 let pos=0;
 const ring=stats.map(([level,count],i)=>{
  if(!count) return '';
  const pct=count*100/alerts.length;
  const arc=`<circle cx="110" cy="110" r="91" fill="none" stroke="${['#fa7978','#ffbc4d','#898afa'][i]}" stroke-width="22" pathLength="100" stroke-dasharray="${pct===100?100:Math.max(pct*.9,pct-.65)} 100" stroke-dashoffset="${-pos}" transform="rotate(-90 110 110)"/>`;
  pos+=pct;return arc;
 }).join('');
 return `<div class="grid"><section class="panel"><h2>登录活动</h2>
 <div class="metric"><strong>${fmt(n)}</strong>${change===null?`<small>成功 ${fmt(n-rows.filter(e=>e.result==='failure').length)} 次</small>`:`<span title="与上一等长周期相比" class="${change>=0?'up':'high'}">${change>=0?'↑':'↓'} ${Math.abs(change).toFixed(1)}%</span>`}</div>
 <div class="plot" id="plot"></div></section>
 <section class="panel risk"><h2>告警分布</h2><svg class="ring" viewBox="0 0 220 220" role="img" aria-label="共 ${alerts.length} 条告警">
 <circle cx="110" cy="110" r="91" fill="none" stroke="var(--line)" stroke-width="22"/>${ring}
 <text x="110" y="116" fill="var(--ink)" font-size="40" font-weight="700" text-anchor="middle">${fmt(alerts.length)}</text>
 <text x="110" y="143" fill="var(--sub)" font-size="15" text-anchor="middle">告警</text></svg>
 <div class="legend">${stats.map(([l,v])=>btn('level',`<i class="dot ${levels[l]}"></i>${l}危 ${v}`,'',`data-key="${l}"`)).join('')}</div></section></div>
 <section class="panel"><div class="heading"><h2>最近告警</h2>${btn('nav','查看全部 '+icon('arrow'),'link','data-key="alerts"')}</div>${alertTable(alerts.slice(0,4),true)}</section>`;
}

function draw(){
 const box=$('#plot');
 if(!box)return;
 const w=box.clientWidth,h=box.clientHeight;
 const left=44,right=w-18,bottom=h-28;
 const days=Math.round((end-start)/86400000)+1;
 const hourly=days===1;
 const step=hourly?3600000:86400000*Math.ceil(days/31);
 box.title=days>31?'各点为从标注日期起每 '+Math.ceil(days/31)+' 天汇总，最后一段截至批次末日':'按 UTC 统计';
 const counts=Array(Math.ceil(days*86400000/step)).fill(0);
 rows.forEach(e=>counts[Math.floor((Date.parse(e.time)-start)/step)]++);
 const peak=Math.max(...counts), max=Math.max(4,Math.ceil(peak/4)*4);
 const x=i=>left+i*(right-left)/(counts.length-1);
 const y=v=>bottom-(bottom-26)*v/max;
 const label=i=>{
  const dt=new Date(start+step*i);
  if(hourly)return String(i).padStart(2,'0')+':00';
  if(days===7)return '周'+'日一二三四五六'[dt.getUTCDay()];
  return dt.toISOString().slice(5,10);
 };
 let path=`M${left},${y(counts[0])}`;
 counts.slice(1).forEach((v,i)=>{
  const mid=(x(i)+x(i+1))/2;
  path+=` C${mid} ${y(counts[i])},${mid} ${y(v)},${x(i+1)} ${y(v)}`;
 });
 const every=Math.ceil(counts.length/Math.max(2,Math.floor((right-left)/44)));
 box.innerHTML=`<svg viewBox="0 0 ${w} ${h}" tabindex="0" role="img" aria-label="登录次数，左右方向键查看各时段">
 <defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop stop-color="var(--accent)" stop-opacity=".42"/><stop offset="100%" stop-color="var(--accent)" stop-opacity=".02"/></linearGradient></defs>
 ${[0,1,2,3,4].map(i=>`<path d="M${left} ${y(i*max/4)}H${right}" stroke="var(--line)" stroke-dasharray="4 4"/><text x="${left-7}" y="${y(i*max/4)+4}" text-anchor="end">${fmt(i*max/4)}</text>`).join('')}
 ${counts.map((v,i)=>i%every?'':`<text x="${x(i)}" y="${h-5}" text-anchor="middle">${label(i)}</text>`).join('')}
 <path d="${path} L${right} ${bottom}H${left}Z" fill="url(#area)"/><path d="${path}" fill="none" stroke="var(--accent)" stroke-width="3"/><g id="hover"></g></svg>`;
 let idx=counts.indexOf(peak);
 function highlight(i){
  idx=Math.max(0,Math.min(counts.length-1,i));
  const a=x(idx),b=y(counts[idx]),tx=Math.min(w-55,Math.max(52,a)),ty=b-32;
  $('#hover').innerHTML=`<path d="M${a} ${b}V${bottom}" stroke="var(--accent)" stroke-dasharray="4 4"/><circle cx="${a}" cy="${b}" r="6" fill="var(--panel)" stroke="var(--accent)" stroke-width="3"/><rect x="${tx-49}" y="${ty}" rx="7" width="98" height="24" fill="var(--accent)"/><text text-anchor="middle" x="${tx}" y="${ty+17}" class="tooltip">${label(idx)} · ${fmt(counts[idx])}</text>`;
 }
 highlight(idx);
 box.onpointermove=e=>highlight(Math.round((e.clientX-box.getBoundingClientRect().left-left)/(right-left)*(counts.length-1)));
 box.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();highlight(idx+(e.key==='ArrowRight'?1:-1));}};
}
window.addEventListener('resize',draw);
function table(head,body,cls=''){
 return body?`<div class="scroll"><table class="${cls}"><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`:'<p class="empty">没有符合条件的记录</p>';
}
function alertTable(data,compact=false){
 return table(['事件类型','风险等级','账号','来源 IP','时间',compact?'':'复核状态'],data.map(a=>`<tr data-act="detail" data-id="${a.id}">
 <td>${btn('detail',a.title,'ghost',`data-id="${a.id}"`)}</td><td>${pill(a)}</td><td>${esc(a.account)}</td><td>${esc(a.ip)}</td><td>${showTime(a.time).slice(compact?5:0,-3)}</td>
 <td>${compact?icon('next'):a.reviewed?'已复核':'待复核'}</td></tr>`).join(''),compact?'compact':'');
}
function list(){
 const logs=page==='logs';
 return `<section class="panel"><div class="tools"><input id="search" class="grow" type="search" placeholder="搜索账号或 IP" aria-label="搜索账号或 IP">
 <select id="filter" aria-label="分类">${options(logs?{'':'全部结果',success:'成功',failure:'失败'}:{'':'全部风险',高:'高危',中:'中危',低:'低危'},filter)}</select>
 ${logs?'':`<select id="status" aria-label="复核状态">${options({'':'全部状态',pending:'待复核',done:'已复核'},statusFilter)}</select>`}</div><div id="results"></div></section>`;
}
function updateList(){
 const logs=page==='logs';
 if($('#search').value!==query)$('#search').value=query;
 const data=(logs?rows.slice().reverse():alerts).filter(e=>
  (e.account+' '+e.ip).toLowerCase().includes(query.trim().toLowerCase())&&
  (!filter||filter===(logs?e.result:e.level))&&
  (!statusFilter||e.reviewed===(statusFilter==='done')));
 const size=12;
 offset=Math.min(offset,Math.max(0,Math.ceil(data.length/size)-1));
 const slice=data.slice(offset*size,(offset+1)*size);
 const body=logs?table(['时间 UTC','账号','来源 IP','结果',batch.live?'事件 ID · 类型':'原始行号','操作'],slice.map(e=>`<tr><td>${showTime(e.time)}</td><td title="${esc(e.account)}">${esc(e.account)}</td><td>${esc(e.ip)}</td><td>${e.result==='success'?'<span class="up">成功</span>':'<span class="high">失败</span>'}</td><td>${batch.live?e.code+' · '+esc(e.kind||'未知'):e.line}</td><td>${btn('trace-open','溯源','link',`data-id="${e.line}"`)}</td></tr>`).join('')):alertTable(slice);
 $('#results').innerHTML=body+`<footer>共 ${fmt(data.length)} 条<div class="row">${btn('prev','上一页','',offset?'':'disabled')} ${offset+1} / ${Math.max(1,Math.ceil(data.length/size))} ${btn('next','下一页','',(offset+1)*size<data.length?'':'disabled')}</div></footer>`;
}
function rulesForm(){
 const r=report.rules;
 const field=(key,title,min,max)=>`<label class="field">${title}<input name="${key}" type="number" required min="${min}" max="${max}" value="${r[key]}"></label>`;
 return `<form id="rulesForm" class="panel stack"><h2>当前批次规则</h2>
 <p>按账号与来源 IP 组合统计连续失败。达到阈值后生成中危告警，若随后成功登录则升级为高危。</p>
 <div class="form">${field('count','连续失败次数（2–50）',2,50)}${field('minutes','统计窗口（1–60 分钟）',1,60)}
 ${field('follow','成功关联时限（1–120 分钟）',1,120)}${field('spread','不同账号或来源数（2–50）',2,50)}</div>
 <p class="muted">同一窗口内，单个 IP 关联多个失败账号，或单个账号关联多个失败 IP，达到不同目标数后会触发中危告警。</p>
 <label class="row"><input name="night" type="checkbox" ${r.night?'checked':''}>标记 UTC 00:00 至 06:00 前的成功登录（低危）</label>
 <p class="muted">${batch.live?'保存后立即重算并清空实时复核状态。实时规则和复核仅在本次运行中有效。实时页导入文件使用默认规则。':'保存后生成一个新批次，复核状态从头开始。新导入继承当前批次的规则。'}</p>
 <div class="tools"><button class="primary">保存并重新分析</button>${btn('defaults','填入默认值')}</div></form>`;
}
function reportsPage(){
 const s=report.summary;
 return `<section class="panel stack"><h2 class="wrap">${esc(batch.name)}</h2>
 <p>共读取 ${fmt(s.valid+s.invalid+(batch.live?.skipped||0))} 条记录，成功 ${fmt(s.success)} 次，${s.failure==null?'失败事件未覆盖':'失败 '+fmt(s.failure)+' 次'}，跳过 ${fmt(s.invalid+(batch.live?.skipped||0))} 条无效记录。</p>
 <p>共 ${s.alerts} 条告警，已复核 ${report.alerts.filter(a=>a.reviewed).length} 条。</p>
 ${table(['风险等级','告警数','待复核'],Object.keys(levels).map(level=>{
 const items=report.alerts.filter(a=>a.level===level);
 return `<tr><td>${pill({level})}</td><td>${items.length}</td><td>${items.filter(a=>!a.reviewed).length}</td></tr>`;
 }).join(''))}
 <p>${report.advice}</p><p class="muted">导出完整批次，包括规则、账号、来源 IP、事件明细和证据行号。请在本机妥善保存。</p>
 <div class="tools">${btn('export','下载 JSON 报告','primary')}${btn('history','历史批次')}</div></section>`;
}
function health(live){
 if(live.error)return esc(live.error)+' · 以下为上次成功读取的数据';
 const origin=live.channel==='Security'?'安全日志 4624 / 4625':'仅会话登录与重连 21 / 25，未获 Security 读取权限，无法统计失败';
 return origin+' · 每 5 秒检查 · '+(live.checked?.slice(11,19)||'等待')+' UTC'+
 (live.skipped?' · 跳过 '+live.skipped+' 条':'')+(live.unknown?' · '+live.unknown+' 条来源未知，未参与告警':'')+
 (live.noticeError?' · 桌面通知发送失败':'');
}
function settingsPage(){
 return `<div class="stack">${batch.live?`<section class="panel stack"><h2>Windows 桌面通知</h2><p>仅提示启动后新增的告警，通知不显示账号或地址。系统的免打扰设置可能隐藏横幅。</p>
 <div class="tools">${btn('notifications',batch.live.notifications?'关闭通知':'开启通知')}${btn('test-notice','发送测试通知')}</div></section>`:''}<section class="panel stack"><h2>外观</h2><div class="tools">${btn('theme',theme==='dark'?'使用白色主题':'使用黑色主题')}</div></section>
 <section class="panel stack"><h2>本地数据</h2><p>离线批次保存在本机 SQLite 数据库。实时监控仅在内存保留最近 2,000 条匹配记录，停止程序后清空。时间统一使用 UTC。仅导入有权限分析的脱敏数据。</p>
 <div class="tools">${btn('history','管理批次')}<a class="btn" download="demo.csv" href="/sample.csv">下载 CSV 样例</a></div></section></div>`;
}
function dialog(title,html){
 modal.innerHTML=`<div class="heading"><h2>${title}</h2>${btn('close',icon('close'),'ghost','aria-label="关闭"')}</div><div class="stack">${html}<div id="problem" role="alert" class="error"></div></div>`;
 if(!modal.open)modal.showModal();
 modal.scrollTop=0;
}
function detail(id){
 const a=report.alerts[id-1];
 dialog('告警详情',`<div class="row">${pill(a)}<h3>${a.title}</h3><small>${a.rule}</small></div>
 <p>触发账号　${esc(a.account)}<br>来源 IP　${esc(a.ip)}<br>触发时间　${showTime(a.time)} UTC</p>
 <h3>关联记录 · ${a.evidence.length} 条</h3>
 <div class="timeline">${a.evidence.map(n=>{
 const e=byLine.get(n);
 return `<article><span class="${e.result==='success'?'up':'high'}">${e.result==='success'?'登录成功':'登录失败'}</span>　${showTime(e.time)}<br><small>${batch.live?'事件 '+e.code+' · 记录 '+n:'第 '+n+' 行'} · ${esc(e.account)} · ${esc(e.ip)}</small></article>`;
 }).join('')}</div><p class="muted">${report.advice}</p>
 ${btn('trace-alert',icon('trace')+'开始溯源','',`data-id="${id}"`)}
 ${btn('review',a.reviewed?'撤销复核':'标记已复核','primary',`data-id="${id}"`)}`);
}
function historyDialog(){
 dialog('本地批次',batch.history.map(h=>`<div class="row"><div class="grow">#${h.id} ${esc(h.name)}<br><small>${h.created} UTC</small></div>
 ${h.id===batch.id?'<small>当前</small>':btn('switch','打开','',`data-id="${h.id}"`)}
 ${h.id===1?'':btn('remove','删除','danger ghost',`data-id="${h.id}"`)}</div>`).join(''));
}
async function handle(el){
 const {act,key}=el.dataset;
 const id=Number(el.dataset.id);
 if(act.startsWith('trace-'))return traceAction(act,id);
 switch(act){
 case 'mode':if(await request('load',{id:batch.live?1:-1}))navigate('home');break;
 case 'notifications':await request('notifications',{value:!batch.live.notifications});break;
 case 'test-notice':await request('test-notice');notify('已请求 Windows 发送测试通知');break;
 case 'nav':navigate(key);break;
 case 'level':navigate('alerts');filter=key;render();break;
 case 'theme':
  localStorage.theme=theme=theme==='dark'?'light':'dark';
  document.documentElement.classList.toggle('dark',theme==='dark');render();break;
 case 'close':modal.close();break;
 case 'import':
  dialog('导入登录日志',`<p>选择 UTF-8 CSV，最多 4 MB、20,000 行。每次导入会独立保存，时间使用 UTC。</p>
  <small>标准列名　timestamp, account, source_ip, result<br>Windows　TimeCreated, TargetUserName, IpAddress, EventID</small>
  <input id="file" type="file" accept=".csv" aria-label="选择 CSV">
  <div class="tools">${btn('upload','开始分析','primary')}<a href="/sample.csv" download="demo.csv" class="link">下载样例</a></div>`);break;
 case 'upload':{
  const file=$('#file').files[0];
  if(!file||file.size>4194304)throw Error('请选择 4 MB 以内的 CSV 文件');
  let source;
  try{source=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());}
  catch{throw Error('无法读取，请将文件保存为 UTF-8');}
  if(await request('import',{source,name:file.name})){navigate('home');notify('导入完成，已分析 '+rows.length+' 条有效记录');}
  break;
 }
 case 'errors':dialog('无效记录',report.errors.map(e=>`<p>第 ${e.line} 行 · ${esc(e.reason)}</p>`).join(''));break;
 case 'history':historyDialog();break;
 case 'switch':await request('load',{id});break;
 case 'remove':dialog('删除批次 #'+id,`<p>会同时删除该批次的日志、告警和复核状态，无法恢复。</p><div class="tools">${btn('delete','确认删除','danger',`data-id="${id}"`)}${btn('history','取消')}</div>`);break;
 case 'delete':
  if(await request('delete',{id})){await request('load',{id:id===batch.id?1:batch.id});notify('批次已删除');}break;
 case 'detail':detail(id);break;
 case 'review':
  await request('review',{alert:id,value:!report.alerts[id-1].reviewed});notify('复核状态已保存');break;
 case 'prev':offset--;updateList();break;
 case 'next':offset++;updateList();break;
 case 'defaults':{
  const fields=$('#rulesForm').elements;
  Object.entries({count:5,minutes:5,follow:10,spread:5}).forEach(([k,v])=>fields[k].value=v);
  fields.night.checked=true;break;
 }
 case 'export':{
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([JSON.stringify({batch:batch.name,id:batch.id,monitor:batch.live,...report},null,2)],{type:'application/json'}));
  link.download='LoginWatch-'+batch.id+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),10000);break;
 }
 }
}
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-act]');
 if(el&&!busy)handle(el).catch(fail);
});
document.addEventListener('input',e=>{
 if(e.target.id==='search'){query=e.target.value;offset=0;updateList();}
});
document.addEventListener('change',e=>{
 const {id,value}=e.target;
 if(id==='range'){range=Number(value);reset();render();}
 if(id==='filter'){filter=value;offset=0;updateList();}
 if(id==='status'){statusFilter=value;offset=0;updateList();}
});
document.addEventListener('submit',async e=>{
 e.preventDefault();
 const f=e.target.elements;
 const rules={count:+f.count.value,minutes:+f.minutes.value,follow:+f.follow.value,spread:+f.spread.value,night:f.night.checked};
 try{if(await request('rules',{rules})){navigate('home');notify('重算完成，已保存新批次');}}catch(error){fail(error);}
});
async function poll(){
 if(!batch?.live||busy)return;
 const previous=batch;
 try{
  const res=await fetch('/api/status',{method:'POST',headers:{'X-LoginWatch':'1'},body:'{}'});
  if(!res.ok)throw Error();
  const state=await res.json();
  if(previous!==batch||busy)return;
  if((state.revision!==batch.live.revision||state.session!==batch.live.session)&&!modal.open&&page!=='rules'&&page!=='trace'&&!document.activeElement.matches('input,select')){
   await request('load',{id:-1,refresh:true});
  }else if($('#health'))$('#health').innerHTML=health(state)+(state.revision!==batch.live.revision?' · 有更新待显示':'');
 }catch{
  if($('#health')&&batch?.live)$('#health').textContent='服务已断开，正在重连。当前显示上次读取的数据。';
 }
}
setInterval(poll,5000);
request('load',{id:Number(localStorage.batch)||-1}).catch(()=>request('load',{id:null})).catch(err=>{
 $('#content').textContent='无法连接本地服务，请重新启动 LoginWatch。'+err.message;
});
