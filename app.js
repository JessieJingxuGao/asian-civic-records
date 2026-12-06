import { districtDirectory } from './districts.js';
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = (v) => { try { const u = new URL(v); return ['https:','http:'].includes(u.protocol) ? u.href : '#'; } catch { return '#'; } };
const typeLabel = {post:'X 帖文',legislation:'法案 / 推动',vote:'最终投票'};
const partyLabel = {D:'民主党',R:'共和党',I:'独立 / 其他'};
const impactLabel = {supportive:'支持',restrictive:'限制 / 反对',context:'背景'};
let archive, peopleById, statesByCode;
let state = {states: new Set(),party:'all',type:'all',status:'active',query:'',view:'archive',limits:{best:12,worst:12}};
let filtered = [], ranked = {best:[],worst:[]};

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  state.states = new Set((p.get('states') || '').split(',').filter(s => statesByCode.has(s)));
  state.party = ['D','R','I'].includes(p.get('party')) ? p.get('party') : 'all';
  state.type = ['post','vote','legislation'].includes(p.get('type')) ? p.get('type') : 'all';
  state.status = ['all','candidate','historical'].includes(p.get('status')) ? p.get('status') : 'active';
  state.query = p.get('q') || '';
  state.view = ['coverage','method','districts'].includes(p.get('view')) ? p.get('view') : 'archive';
  districtDirectory.readParams(p);
}
function writeHash() {
  const p = new URLSearchParams();
  if(state.states.size) p.set('states',[...state.states].sort().join(','));
  if(state.party!=='all') p.set('party',state.party);
  if(state.type!=='all') p.set('type',state.type);
  if(state.status!=='active') p.set('status',state.status);
  if(state.query) p.set('q',state.query);
  if(state.view!=='archive') p.set('view',state.view);
  districtDirectory.writeParams(p);
  history.replaceState(null,'',location.pathname+location.search+(p.size?'#'+p.toString():''));
}
function isCandidate(p) { return Boolean(p.candidacies?.length || p.status==='candidate'); }
function matchesPerson(p) {
  return (!state.states.size || state.states.has(p.state)) &&
    (state.party==='all' || (p.party || 'I')===state.party) &&
    (state.status==='all' || (state.status==='active' && (p.status==='current' || isCandidate(p))) ||
      (state.status==='candidate' && isCandidate(p)) || (state.status==='historical' && p.status==='historical'));
}
function searchable(p,r) { return [p.name,p.office,p.state,statesByCode.get(p.state)?.nameZh,statesByCode.get(p.state)?.name,r.title,r.summary,r.billId,r.role].filter(Boolean).join(' ').toLocaleLowerCase(); }
function filterRecords() {
  const query = state.query.trim().toLocaleLowerCase();
  return archive.records.filter(r => {
    const p = peopleById.get(r.personId);
    return p && matchesPerson(p) && (state.type==='all'||r.type===state.type) && (!query||searchable(p,r).includes(query));
  });
}
function scoreRecords(records,impact) {
  const groups = new Map();
  for(const r of records.filter(r=>r.impact===impact)) {
    const key = r.caseId || r.id;
    groups.set(key, Math.max(groups.get(key)||0,r.score||0));
  }
  return [...groups.values()].reduce((a,b)=>a+b,0);
}
function rankRecords(records,impact) {
  const byPerson = new Map();
  for(const r of records) {
    if(!byPerson.has(r.personId)) byPerson.set(r.personId,[]);
    byPerson.get(r.personId).push(r);
  }
  return [...byPerson.entries()].map(([id,rs])=>({person:peopleById.get(id),records:rs,score:scoreRecords(rs,impact)}))
    .filter(x=>x.score>0).sort((a,b)=>b.score-a.score||a.person.name.localeCompare(b.person.name,'en'));
}
function sourceLinks(r) {
  const sources = [...(r.sources||[])];
  if(r.postUrl && !sources.some(s=>s.url===r.postUrl)) sources.unshift({title:'X 原帖',url:r.postUrl});
  return sources.map(s=>`<a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title || '来源原文')}</a>`).join('');
}
function evidence(r) {
  return `<article class="evidence-item"><div class="evidence-meta"><span>${esc(r.eventDate || '日期待核')}</span><span>${typeLabel[r.type]||'记录'}</span><span class="impact-tag ${esc(r.impact)}">${impactLabel[r.impact]} ${r.score?`· ${r.score} 分`:'· 不计分'}</span></div><h5>${esc(r.title)}</h5><p>${esc(r.summary)}</p><p><b>参与角色：</b>${esc(r.role || '公开表达')}${r.office?` · 事件时：${esc(r.office)}`:''}${r.partyAtEvent?` · 当时党派：${partyLabel[r.partyAtEvent]||partyLabel.I}`:''}</p>${r.status?`<p><b>来源时的进度：</b>${esc(r.status)}${r.statusAsOf?`（${esc(r.statusAsOf)}）`:''}</p>`:''}<p><b>评分理由：</b>${esc(r.scoreReason)}</p>${r.caveat?`<p><b>阅读边界：</b>${esc(r.caveat)}</p>`:''}<div class="source-links">${sourceLinks(r)}</div><div class="source-verification">${r.verification==='corroborated'?'转载核对 · X 原帖可用性可能变化':'原始资料 / 机构记录'} · 收录核查 ${esc(archive.meta.reviewedAt)}</div></article>`;
}
function card(item,index,side) {
  const p = item.person;
  const relevant = item.records.filter(r=>r.impact===(side==='best'?'supportive':'restrictive'))
    .sort((a,b)=>b.score-a.score||b.eventDate.localeCompare(a.eventDate));
  const preview = relevant[0];
  const sorted = [...item.records].sort((a,b)=>b.eventDate.localeCompare(a.eventDate));
  const panelId = `${side}-${p.id.replace(/[^a-zA-Z0-9_-]/g,'_')}`;
  const status = p.status==='historical'?' · 历史 / 现职未核实':isCandidate(p)?' · 已宣布参选':'';
  return `<article class="record-card party-${esc(p.party)}"><div class="card-main"><div class="card-top"><span class="rank">${String(index+1).padStart(2,'0')}</span><div class="person-head"><h4>${esc(p.name)}</h4><div class="person-meta"><span class="party-badge ${esc(p.party)}">${partyLabel[p.party]||partyLabel.I}</span><span>${esc(p.state)} · ${esc(p.office)}${status}</span></div></div><div class="score-box"><b>${item.score}</b><span>${side==='best'?'SUPPORT':'CONCERN'}</span></div></div><div class="preview"><div class="preview-tags"><span class="type-badge">${typeLabel[preview.type]}</span><span>${esc(preview.eventDate)}</span></div><h5>${esc(preview.title)}</h5><p>${esc(preview.summary)}</p></div></div><div class="card-bottom"><span>${item.records.length} 条匹配记录${isCandidate(p)?' · 含参选身份':''}</span><button class="expand-button" aria-expanded="false" aria-controls="${panelId}">查看记录与来源 ＋</button></div><div class="evidence-body" id="${panelId}" hidden>${p.candidacies?.map(c=>`<p class="source-verification">已宣布参选：${esc(c.office)}（${esc(c.electionYear)}） · <a href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">竞选来源</a></p>`).join('')||''}${sorted.map(evidence).join('')}</div></article>`;
}
function renderRanks() {
  ranked = {best:rankRecords(filtered,'supportive'),worst:rankRecords(filtered,'restrictive')};
  for(const side of ['worst','best']) {
    $(`#${side}-count`).textContent=ranked[side].length;
    $(`#${side}-list`).innerHTML=ranked[side].length?ranked[side].slice(0,state.limits[side]).map((x,i)=>card(x,i,side)).join(''):
      `<div class="empty"><strong>此筛选下暂无已收录的${side==='best'?'支持':'限制 / 反对'}记录</strong>这不等于该人物或州没有相关言行。<br>可切换记录类型、人物范围，或查看覆盖情况。</div>`;
    $(`#more-${side}`).hidden=ranked[side].length<=state.limits[side];
  }
  const context=filtered.filter(r=>r.impact==='context');
  $('#context-count').textContent=`${context.length} 条`;
  $('#context-list').innerHTML=context.map(r=>`<div class="context-card"><strong>${esc(peopleById.get(r.personId).name)} · ${esc(peopleById.get(r.personId).state)}</strong>${evidence(r)}</div>`).join('');
  $('#result-summary').textContent=`${new Set(filtered.map(r=>r.personId)).size} 位人物 · ${filtered.length} 条匹配记录 · 分数只依据当前筛选内的已收录证据`;
}
function renderCoverage() {
  const query=state.query.trim().toLocaleLowerCase();
  const matchedIds=new Set(filtered.map(r=>r.personId));
  const roster=archive.people.filter(p=>matchesPerson(p)&&(!query||[p.name,p.office,p.state,statesByCode.get(p.state)?.nameZh].join(' ').toLocaleLowerCase().includes(query)||matchedIds.has(p.id)));
  const selected=archive.states.filter(s=>!state.states.size||state.states.has(s.code));
  $('#coverage-table').innerHTML=selected.map(s=>{
    const ps=roster.filter(p=>p.state===s.code),rs=filtered.filter(r=>peopleById.get(r.personId).state===s.code);
    return `<tr><th scope="row">${s.code} · ${esc(s.nameZh)}</th><td>${ps.length}</td><td>${new Set(rs.map(r=>r.personId)).size}</td><td>${rs.filter(r=>r.type==='post').length}</td><td>${rs.filter(r=>r.type==='legislation').length}</td><td>${rs.filter(r=>r.type==='vote').length}</td><td class="missing">${ps.filter(isCandidate).length?`${ps.filter(isCandidate).length} 位已核实 · 非完整名单`:'尚未完成核查'}</td></tr>`;
  }).join('');
  $('#roster-list').innerHTML=roster.sort((a,b)=>a.state.localeCompare(b.state)||a.name.localeCompare(b.name)).map(p=>`<div class="roster-row"><strong>${esc(p.name)}</strong><span class="party-badge ${esc(p.party)}">${partyLabel[p.party]||partyLabel.I}</span><span>${p.state} · ${esc(p.office)}</span><small>${p.status==='current'?'名单快照在任':p.status==='candidate'?'已宣布参选':'历史 / 现职未核实'} · ${filtered.filter(r=>r.personId===p.id).length} 条匹配记录</small>${p.url?`<a href="${esc(safeUrl(p.url))}" target="_blank" rel="noopener noreferrer">身份来源</a>`:''}${p.candidacies?.map(c=>`<span>参选：${esc(c.office)} ${esc(c.electionYear)} · <a href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">公告</a></span>`).join('')||''}</div>`).join('') || '<p>没有匹配的名单记录。</p>';
}
function renderPrint() {
  if(state.view==='districts'){districtDirectory.renderPrint();return;}
  const grouped=new Map();
  filtered.forEach(r=>{ if(!grouped.has(r.personId))grouped.set(r.personId,[]);grouped.get(r.personId).push(r); });
  const selection=state.states.size?[...state.states].sort().join(', '):'全部 50 州';
  $('#print-records').innerHTML=`<p class="print-summary">筛选：${esc(selection)} · ${partyLabel[state.party]||'全部党派'} · ${typeLabel[state.type]||'全部类型'} · 人物范围：${esc($('#status-filter').selectedOptions[0].text)}${state.query?` · 搜索：${esc(state.query)}`:''}<br>${filtered.length} 条记录 · 核查日期 ${esc(archive.meta.reviewedAt)}。评分来自已收录材料，不代表完整评价；参选人与 X 帖文尚未穷尽收录。</p>`+[...grouped.entries()].sort((a,b)=>peopleById.get(a[0]).state.localeCompare(peopleById.get(b[0]).state)||peopleById.get(a[0]).name.localeCompare(peopleById.get(b[0]).name)).map(([id,rs])=>{
    const p=peopleById.get(id);
    return `<article class="print-person"><h3>${esc(p.name)} · ${esc(p.state)} · ${partyLabel[p.party]}</h3><p>${esc(p.office)} · Best ${scoreRecords(rs,'supportive')} / Worst ${scoreRecords(rs,'restrictive')}</p>${rs.sort((a,b)=>b.eventDate.localeCompare(a.eventDate)).map(evidence).join('')}</article>`;
  }).join('');
}
function render() {
  filtered=filterRecords();
  $$('.state-pill').forEach(b=>b.setAttribute('aria-pressed',b.dataset.state==='all'?!state.states.size:state.states.has(b.dataset.state)));
  $('#selection-label').textContent=state.states.size?`已选 ${state.states.size} 州（多选）`:'全部 50 州';
  $$('[data-party]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.party===state.party));
  $('#type-filter').value=state.type;$('#status-filter').value=state.status;$('#search').value=state.query;
  $$('.nav-tab').forEach(b=>{b.classList.toggle('active',b.dataset.view===state.view);b.setAttribute('aria-pressed',b.dataset.view===state.view);});
  for(const v of ['archive','coverage','method','districts']) $(`#${v}-view`).hidden=state.view!==v;
  $('#archive-intro').hidden=state.view==='districts';
  $('#archive-filters').hidden=state.view==='districts';
  $('#footer-data').href=state.view==='districts'?'./data/bay-area.json':'./data/archive.json';
  $('#footer-data').textContent=state.view==='districts'?'湾区名单 JSON':'完整数据 JSON';
  renderRanks();
  if(state.view==='coverage') renderCoverage();
  if(state.view==='districts') districtDirectory.render();
  writeHash();
}
function change(fn) { fn();state.limits={best:12,worst:12};render(); }
function setup() {
  statesByCode=new Map(archive.states.map(s=>[s.code,s]));peopleById=new Map(archive.people.map(p=>[p.id,p]));
  readHash();
  districtDirectory.init(writeHash);
  $('a[href="#results"]').addEventListener('click',e=>{
    e.preventDefault();
    const target=$(state.view==='districts'?'#bay-district-groups':state.view==='archive'?'#results':`#${state.view}-view`);
    target.setAttribute('tabindex','-1');target.focus();target.scrollIntoView({block:'start'});
  });
  $('#state-pills').innerHTML='<button class="state-pill all" data-state="all" aria-pressed="true">全部</button>'+archive.states.map(s=>`<button class="state-pill" data-state="${s.code}" aria-pressed="false" title="${esc(s.nameZh)} · ${s.name}" aria-label="${esc(s.nameZh)} ${s.name}">${s.code}</button>`).join('');
  const count=t=>archive.records.filter(r=>r.type===t).length;
  $('#overview').innerHTML=[[50,'州可筛选'],[count('post'),'条 X 帖文'],[count('legislation'),'条法案 / 行动'],[count('vote'),'条逐人投票']].map(([n,l])=>`<div class="stat"><b>${n}</b><span>${l}</span></div>`).join('');
  $('#cutoff').textContent=`收录截止 ${archive.meta.cutoff} · 人工核查版`;
  $('#footer-date').textContent=`最后核查 ${archive.meta.reviewedAt} · 独立公开资料整理`;
  $('#scope-notice').textContent=archive.meta.coverageNotice;
  $('#scope-method').innerHTML=`<p>${esc(archive.meta.scope)}</p>`;
  $('#limitations').innerHTML=archive.meta.limitations.map(t=>`<p>${esc(t)}</p>`).join('');
  $('#coverage-notes').innerHTML=`<p><b>${archive.people.filter(p=>p.status==='current').length} 位现任人物的名单快照</b>：基础名册 582 位（联邦参众议员与 50 州州长），另加 7 位州级官员；名册覆盖不等于 X 帖文或全部法案覆盖。</p><p>${esc(archive.meta.coverageNotice)}</p><p>国会投票基线为 2021 年 S.937 最终通过投票。党派按人物名单显示，记录保留事件时职务。表内记录数随类型和搜索改变。</p>`;
  $('#source-register').innerHTML=archive.sources.map(s=>`<div class="source-row"><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.title)}</a><small>${esc(s.description||'')} ${s.asOf?`· 来源日期 ${esc(s.asOf)}`:''}</small></div>`).join('');
  $('#state-pills').addEventListener('click',e=>{const b=e.target.closest('[data-state]');if(b)change(()=>{const code=b.dataset.state;if(code==='all')state.states.clear();else if(state.states.has(code))state.states.delete(code);else state.states.add(code);});});
  $('#clear-states').addEventListener('click',()=>change(()=>state.states.clear()));
  $$('[data-party]').forEach(b=>b.addEventListener('click',()=>change(()=>state.party=b.dataset.party)));
  $('#type-filter').addEventListener('change',e=>change(()=>state.type=e.target.value));
  $('#status-filter').addEventListener('change',e=>change(()=>state.status=e.target.value));
  let searchTimer;$('#search').addEventListener('input',e=>{const value=e.target.value;clearTimeout(searchTimer);searchTimer=setTimeout(()=>change(()=>state.query=value),180);});
  $('#reset').addEventListener('click',()=>change(()=>{state={...state,states:new Set(),party:'all',type:'all',status:'active',query:''};}));
  $$('.nav-tab').forEach(b=>b.addEventListener('click',()=>change(()=>state.view=b.dataset.view)));
  $('#method-shortcut').addEventListener('click',e=>{e.preventDefault();change(()=>state.view='method');$('#method-view').scrollIntoView({behavior:'smooth',block:'start'});});
  document.addEventListener('click',e=>{const b=e.target.closest('.expand-button');if(!b)return;const panel=document.getElementById(b.getAttribute('aria-controls'));const open=b.getAttribute('aria-expanded')==='true';panel.hidden=open;b.setAttribute('aria-expanded',!open);b.textContent=open?'查看记录与来源 ＋':'收起记录 −';});
  for(const side of ['best','worst']) $(`#more-${side}`).addEventListener('click',()=>{state.limits[side]+=12;renderRanks();});
  $('#print').addEventListener('click',()=>{renderPrint();window.print();});
  window.addEventListener('beforeprint',renderPrint);
  $('#download').addEventListener('click',()=>{const ids=new Set(filtered.map(r=>r.personId));const blob=new Blob([JSON.stringify({meta:archive.meta,filter:{states:[...state.states],party:state.party,type:state.type,status:state.status,query:state.query},people:archive.people.filter(p=>ids.has(p.id)),records:filtered},null,2)],{type:'application/json;charset=utf-8'});const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`asian-civic-records-${archive.meta.cutoff}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);});
  window.addEventListener('hashchange',()=>{readHash();render();});
  $('#loading').hidden=true;render();
}
fetch('./data/archive.json').then(r=>{if(!r.ok)throw new Error(`HTTP ${r.status}`);return r.json();}).then(data=>{archive=data;setup();}).catch(error=>{console.error(error);$('#loading').hidden=true;$('#error').hidden=false;$('#error').textContent='数据加载失败。请刷新页面重试，或在 GitHub 查看 data/archive.json。';});
