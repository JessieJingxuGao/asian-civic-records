#!/usr/bin/env python3
"""Merge reviewed Bay Area membership/account sources; do not infer X handles."""
import json
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RESEARCH=ROOT/'research'
COUNTIES=[
 ('alameda','Alameda','阿拉米达','Alameda'),
 ('contra-costa','Contra Costa','康特拉科斯塔','Contra Costa'),
 ('marin','Marin','马林','Marin'),
 ('napa','Napa','纳帕','Napa'),
 ('san-francisco','San Francisco','旧金山','SF'),
 ('san-mateo','San Mateo','圣马特奥','San Mateo'),
 ('santa-clara','Santa Clara','圣克拉拉','Santa Clara'),
 ('solano','Solano','索拉诺','Solano'),
 ('sonoma','Sonoma','索诺马','Sonoma')
]
files=['bay-legislators.json','bay-counties-a.json','bay-counties-b.json']
records=[]
sources=[
 {'title':'MTC — Nine Bay Area Counties','url':'https://mtc.ca.gov/about-mtc/what-mtc'},
 {'title':'California Legislature — Find Your Representatives','url':'https://findyourrep.legislature.ca.gov/'},
 {'title':'U.S. House — Current Congress and address lookup','url':'https://www.house.gov/representatives/find-your-representative'}
]
limitations=[]
audit={}
for name in files:
 raw=(RESEARCH/name).read_bytes()
 d=json.loads(raw)
 records.extend(d['records'])
 for r in d.get('vacancies',[]):
  if isinstance(r,dict) and r.get('id') and not any(p['id']==r['id'] for p in records):
   records.append(r)
 sources.extend(d.get('sources',[]))
 limitations.extend(d.get('limitations',[]))
 audit[name]={'sha256':hashlib.sha256(raw).hexdigest(),'coverage':d.get('coverage',{})}
levels=['us-senate','us-house','state-senate','state-assembly','county']
for r in records:
 r['district']=str(r['district'])
 r.setdefault('asOf','2026-12-05')
 r.setdefault('xAccounts',[])
 r.setdefault('status','current')
 r.setdefault('party',None)
 r.setdefault('name','')
 for a in r['xAccounts']:
  a['handle']=a['handle'].lstrip('@')
  a['url']='https://x.com/'+a['handle']
  a.setdefault('type','directory')
records.sort(key=lambda r:(levels.index(r['level']),r['counties'][0] if r['level']=='county' else '',int(r['district']) if r['district'].isdigit() else 0,r['name']))
source_map={}
for s in sources:
 if isinstance(s,dict) and s.get('url'):source_map[s['url']]=s
data={
 'meta':{
  'schemaVersion':1,'asOf':'2026-12-05','timezone':'America/Los_Angeles',
  'scope':'在任名单 · 湾区九县的联邦众议员、加州参众议员、全部 51 位县监事，以及全州两位联邦参议员。X 账号按来源列示；没有核实到账号的人仍保留。暂不含市议会、学区及全部参选人。',
  'boundaryBasis':'使用当前任期的选区与官方县—选区关系。2026 年选举的新国会地图和未就任赢家不替代当前代表；县内行政交集不保证该县每个地址都属于该选区。',
  'limitations':[
   '这是所列职位的在任代表目录，不是湾区居民名单。市议会、学区、特别区、全州行政职位和全部参选人不在本次范围。',
   'X 账号可分为公务、个人公开、竞选或名录列示账号。身份来源与账号来源分别保留；指向账号不保证账号仍持续发帖或 X 可免登录访问。',
   '“尚未核实公开 X 账号”表示缺少可确认来源，不表示此人没有 X 账号。空缺席位不会使用前任或未就任候任者账号填充。',
   '县筛选列出与该县相交的选区，可能包含零选民行政区域。请通过官方地址查询核实自己的选区；本页不会根据县名直接判断你的代表。',
   '县监事职位以无党派职位展示，不从个人言论、其他职位或政党背书推断党派。',
   'X 账号清单是本网站目录；动态按钮使用 X 公开搜索，不是由用户账号创建的 X 平台 List。'
  ]+list(dict.fromkeys(limitations))
 },
 'counties':[dict(zip(['id','name','nameZh','shortName'],c)) for c in COUNTIES],
 'levels':levels,
 'records':records,
 'sources':list(source_map.values()),
 'sourceAudit':audit
}
(ROOT/'data/bay-area.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'records':len(records),'current':sum(r['status']=='current' for r in records),'vacant':sum(r['status']=='vacant' for r in records),'xAccounts':len({a['handle'].lower() for r in records for a in r['xAccounts']}),'withX':sum(bool(r['xAccounts']) for r in records),'byLevel':{l:sum(r['level']==l for r in records) for l in levels}},ensure_ascii=False))
