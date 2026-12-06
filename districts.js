const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = (v) => { try { const u = new URL(v); return ['https:','http:'].includes(u.protocol) ? u.href : '#'; } catch { return '#'; } };
const LEVELS = [
  {id:'us-senate',label:'联邦参议员',description:'代表全加州，服务湾区九县。'},
  {id:'us-house',label:'联邦众议院',description:'当前国会任期的选区；与所选县部分相交的选区也会列出。'},
  {id:'state-senate',label:'加州参议院',description:'在任州参议员及空缺席位。'},
  {id:'state-assembly',label:'加州众议院',description:'在任州众议员，按 Assembly District 编号排列。'},
  {id:'county',label:'县监事会',description:'县级 Board of Supervisors；旧金山为市县合一政府。'}
];
const ACCOUNT_TYPES={official:'公务账号',personal:'个人公开账号',campaign:'竞选账号',directory:'名录列示账号'};
let data, onChange=()=>{}, selected=[], state={counties:new Set(),level:'all',query:'',hasX:false};
let countyMap=new Map(), searchTimer;
function accountSourceLabel(a){
  if(a.sourceStatus==='historical')return '历史来源';
  if(a.sourceStatus==='profile')return '公开资料页';
  if(a.sourceStatus==='directory'||/directory/.test(a.verification||''))return '名录列示';
  if(a.verification==='candidate-website-link')return '竞选网站链接';
  if(a.sourceStatus==='current-link'||a.verification==='official-website-link')return '网站直接链接';
  return '附账号来源';
}

function readParams(p){
  clearTimeout(searchTimer);
  state.counties=new Set((p.get('bayCounties')||'').split(',').filter(Boolean));
  if(data)state.counties=new Set([...state.counties].filter(c=>countyMap.has(c)));
  state.level=LEVELS.some(l=>l.id===p.get('bayLevel'))?p.get('bayLevel'):'all';
  state.query=p.get('bayQ')||'';
  state.hasX=p.get('bayX')==='1';
}
function writeParams(p){
  if(state.counties.size)p.set('bayCounties',[...state.counties].sort().join(','));
  if(state.level!=='all')p.set('bayLevel',state.level);
  if(state.query)p.set('bayQ',state.query);
  if(state.hasX)p.set('bayX','1');
}
function districtLabel(r){
  if(r.level==='us-senate')return 'CA · 全州';
  if(r.level==='county')return `${countyMap.get(r.counties[0])?.shortName||r.counties[0]} · D${r.district}`;
  return `${{'us-house':'CA','state-senate':'SD','state-assembly':'AD'}[r.level]}-${String(r.district).padStart(2,'0')}`;
}
function countyNames(r){return r.counties.map(c=>countyMap.get(c)?.name||c).join(' · ');}
function matches(r){
  const q=state.query.trim().toLowerCase().replace(/^@/,'');
  const text=[r.name,r.district,districtLabel(r),r.level,countyNames(r),...r.counties.map(c=>countyMap.get(c)?.nameZh),...r.xAccounts.map(a=>a.handle)].join(' ').toLowerCase();
  return (!state.counties.size||r.counties.some(c=>state.counties.has(c))) && (state.level==='all'||state.level===r.level) && (!state.hasX||r.xAccounts.length>0) && (!q||text.includes(q));
}
function getAccounts(records){
  const accounts=new Map();
  for(const r of records)for(const a of r.xAccounts){const key=a.handle.toLowerCase();if(!accounts.has(key))accounts.set(key,{...a,names:[r.name],districts:[districtLabel(r)]});else{accounts.get(key).names.push(r.name);accounts.get(key).districts.push(districtLabel(r));}}
  return [...accounts.values()].sort((a,b)=>a.names[0].localeCompare(b.names[0],'en'));
}
function links(sources){return (sources||[]).map(s=>`<a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title||'来源')}</a>`).join('');}
function card(r){
  const vacant=r.status==='vacant';
  const party=r.party==='D'?'民主党':r.party==='R'?'共和党':r.party==='I'?'独立 / 其他':r.level==='county'?'无党派职位':'党派未注明';
  const accounts=r.xAccounts.map(a=>`<div class="district-account"><a class="x-account-link" href="${esc(safeUrl(a.url))}" target="_blank" rel="noopener noreferrer"><span aria-hidden="true">𝕏</span> @${esc(a.handle)}</a><span>${ACCOUNT_TYPES[a.type]||'公开账号'} · ${accountSourceLabel(a)}</span></div>`).join('');
  return `<article class="district-card ${r.party?'party-'+esc(r.party):'party-N'}${vacant?' vacant':''}"><div class="district-card-top"><span class="district-code">${esc(districtLabel(r))}</span><span class="party-badge ${r.party||'N'}">${vacant?'席位空缺':party}</span></div><h3>${esc(vacant?'当前席位空缺':r.name)}</h3><p class="district-county-label">${esc(r.level==='us-senate'?'全加州 · 包括湾区九县':countyNames(r))}</p><div class="district-accounts">${accounts||`<span class="missing-account">${vacant?'暂无在任代表账号':'尚未核实公开 X 账号'}</span>`}</div><div class="district-card-actions"><a href="${esc(safeUrl(r.officeUrl))}" target="_blank" rel="noopener noreferrer">官方${vacant?'席位信息':'代表页面'}</a><details><summary>身份与账号来源</summary><div class="district-evidence"><p>在任核查：${esc(r.asOf||data.meta.asOf)}${r.termNote?` · ${esc(r.termNote)}`:''}</p>${r.note?`<p>${esc(r.note)}</p>`:''}<div class="source-links">${links(r.sources)}</div>${r.xAccounts.map(a=>`<p><b>@${esc(a.handle)}</b> · ${ACCOUNT_TYPES[a.type]||'公开账号'}<br><a href="${esc(safeUrl(a.sourceUrl))}" target="_blank" rel="noopener noreferrer">账号来源 · ${accountSourceLabel(a)}</a>${a.sourceDate?`（${esc(a.sourceDate)}）`:``}${a.sourceNote?` · ${esc(a.sourceNote)}`:``}${a.note?` · ${esc(a.note)}`:''}</p>`).join('')}${r.boundarySources?.length?`<p>县与选区关系：</p><div class="source-links">${links(r.boundarySources)}</div>`:''}</div></details></div></article>`;
}
function render(){
  if(!data)return;
  $('#bay-copy-status').textContent='';
  selected=data.records.filter(matches);
  const accounts=getAccounts(selected);
  document.querySelectorAll('[data-bay-county]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.bayCounty==='all'?!state.counties.size:state.counties.has(b.dataset.bayCounty)));
  document.querySelectorAll('[data-bay-level]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.bayLevel===state.level));
  $('#bay-selection-label').textContent=state.counties.size?`已选 ${state.counties.size} 县`:'全部九县';
  $('#bay-search').value=state.query;$('#bay-has-x').checked=state.hasX;
  $('#bay-x-count').textContent=`${accounts.length} 个账号`;
  $('#bay-x-handles').innerHTML=accounts.length?accounts.map(a=>`<a href="${esc(safeUrl(a.url))}" target="_blank" rel="noopener noreferrer" title="${esc(a.names.join(' / '))} · ${esc(a.districts.join(' / '))}"><span>${esc(a.names[0])}</span> @${esc(a.handle)}</a>`).join(''):'<p>当前筛选下没有有来源的账号。人物和空缺席位仍可在下方查看。</p>';
  $('#bay-x-searches').innerHTML=Array.from({length:Math.ceil(accounts.length/20)},(_,i)=>{const chunk=accounts.slice(i*20,i*20+20),q=chunk.map(a=>`from:${a.handle}`).join(' OR ');return `<a href="https://x.com/search?q=${encodeURIComponent('('+q+')')}&amp;src=typed_query&amp;f=live" target="_blank" rel="noopener noreferrer">在 X 查看动态${accounts.length>20?` · 第 ${i+1} 组`:''}</a>`;}).join('');
  $('#bay-copy').disabled=!accounts.length;
  $('#bay-result-summary').textContent=`${selected.filter(r=>r.status!=='vacant').length} 位在任代表 · ${selected.filter(r=>r.status==='vacant').length} 个空缺席位 · ${accounts.length} 个 X 账号 · 核查 ${data.meta.asOf}`;
  $('#bay-district-groups').innerHTML=selected.length?LEVELS.map(l=>{const records=selected.filter(r=>r.level===l.id);return records.length?`<section class="district-level-group"><div class="district-level-heading"><h2>${l.label} <span>${records.length}</span></h2><p>${l.description}</p></div><div class="district-card-grid">${records.map(card).join('')}</div></section>`:'';}).join(''):'<div class="empty"><strong>没有匹配的选区或人物</strong>试试其他县、层级或姓名。没有核实到账号不代表不存在该账号。</div>';
}
function changed(fn){fn();render();onChange();}
function exportCsv(){
  const rows=[['level','district','counties','name','status','party','x_handle','x_url','account_type','account_source','source_status','source_date','source_note','office_url','checked_as_of']];
  for(const r of selected)for(const a of r.xAccounts.length?r.xAccounts:[{}])rows.push([r.level,districtLabel(r),countyNames(r),r.name,r.status,r.party||'',a.handle||'',a.url||'',a.type||'',a.sourceUrl||'',accountSourceLabel(a),a.sourceDate||'',a.sourceNote||a.note||'',r.officeUrl,r.asOf||data.meta.asOf]);
  const csv='\uFEFF'+rows.map(row=>row.map(value=>'"'+String(value??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=`bay-area-representatives-${data.meta.asOf}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function renderPrint(){
  if(!data)return;
  $('#print-records').innerHTML=`<h2>熟悉你的选区 · 湾区代表与 X 账号</h2><p class="print-summary">核查 ${esc(data.meta.asOf)} · ${state.counties.size?esc([...state.counties].map(c=>countyMap.get(c)?.name||c).join('、')):'全部九县'} · ${selected.length} 条匹配席位记录。县筛选不是精确地址匹配；新当选但未就任者不替代现任名单。</p>`+selected.map(r=>`<article class="print-person"><h3>${esc(districtLabel(r))} · ${esc(r.name||'席位空缺')}</h3><p>${esc(countyNames(r))} · ${esc(LEVELS.find(l=>l.id===r.level)?.label)}</p><div class="source-links">${r.xAccounts.map(a=>`<a href="${esc(safeUrl(a.url))}">@${esc(a.handle)} · ${ACCOUNT_TYPES[a.type]||'公开账号'}</a>`).join('')||'<p>尚未核实公开 X 账号</p>'}<a href="${esc(safeUrl(r.officeUrl))}">官方代表 / 席位页面</a></div>${r.note?`<p>${esc(r.note)}</p>`:''}</article>`).join('');
}
async function init(callback){
  onChange=callback;
  $('#bay-counties').addEventListener('click',e=>{const b=e.target.closest('[data-bay-county]');if(b)changed(()=>{const c=b.dataset.bayCounty;if(c==='all')state.counties.clear();else if(state.counties.has(c))state.counties.delete(c);else state.counties.add(c);});});
  $('#bay-levels').addEventListener('click',e=>{const b=e.target.closest('[data-bay-level]');if(b)changed(()=>state.level=b.dataset.bayLevel);});
  $('#bay-reset').addEventListener('click',()=>changed(()=>{clearTimeout(searchTimer);state={counties:new Set(),level:'all',query:'',hasX:false};}));
  $('#bay-search').addEventListener('input',e=>{const value=e.target.value;clearTimeout(searchTimer);searchTimer=setTimeout(()=>changed(()=>state.query=value),180);});
  $('#bay-has-x').addEventListener('change',e=>changed(()=>state.hasX=e.target.checked));
  $('#bay-download').addEventListener('click',exportCsv);
  $('#bay-print').addEventListener('click',()=>{renderPrint();window.print();});
  $('#bay-copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText(getAccounts(selected).map(a=>'@'+a.handle).join('\n'));$('#bay-copy-status').textContent='已复制当前筛选的账号。';}catch{$('#bay-copy-status').textContent='浏览器未允许复制；请使用下载选区名册。';}});
  try{
    const response=await fetch('./data/bay-area.json');if(!response.ok)throw new Error(`HTTP ${response.status}`);data=await response.json();
    countyMap=new Map(data.counties.map(c=>[c.id,c]));state.counties=new Set([...state.counties].filter(c=>countyMap.has(c)));
    $('#bay-counties').innerHTML='<button data-bay-county="all" aria-pressed="true">全部九县</button>'+data.counties.map(c=>`<button data-bay-county="${c.id}" aria-pressed="false" title="${esc(c.nameZh)}">${esc(c.name)}</button>`).join('');
    $('#bay-levels').innerHTML='<button data-bay-level="all" aria-pressed="true">全部层级</button>'+LEVELS.map(l=>`<button data-bay-level="${l.id}" aria-pressed="false">${l.label}</button>`).join('');
    const current=data.records.filter(r=>r.status!=='vacant');const allAccounts=getAccounts(data.records);
    $('#bay-overview').innerHTML=[[9,'个湾区县'],[current.length,'位在任代表'],[allAccounts.length,'个有来源 X 账号'],[current.filter(r=>!r.xAccounts.length).length,'位账号待核实']].map(([n,l])=>`<div class="stat"><b>${n}</b><span>${l}</span></div>`).join('');
    $('#bay-scope').textContent=data.meta.scope;
    $('#bay-source-notes').innerHTML=`<p>核查日期：${esc(data.meta.asOf)} · ${esc(data.meta.boundaryBasis)}</p>`+data.meta.limitations.map(s=>`<p>${esc(s)}</p>`).join('');
    $('#bay-source-register').innerHTML=data.sources.map(s=>`<div class="source-row"><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a></div>`).join('');
    $('#bay-loading').hidden=true;$('#bay-content').hidden=false;render();
  }catch(error){console.error(error);$('#bay-loading').hidden=true;$('#bay-error').hidden=false;$('#bay-error').textContent='湾区名单加载失败，请刷新重试。其他 tab 仍可使用。';}
}
export const districtDirectory={init,render,readParams,writeParams,renderPrint};
