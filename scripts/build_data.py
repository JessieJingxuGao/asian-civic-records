#!/usr/bin/env python3
"""Build the public archive from pinned, reviewed source snapshots (stdlib only)."""
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / 'research'
CUTOFF = '2026-12-05'

def read(name):
    return json.loads((RESEARCH / name).read_text())

def norm(name):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower())

STATE_TEXT = '''AL|Alabama|阿拉巴马
AK|Alaska|阿拉斯加
AZ|Arizona|亚利桑那
AR|Arkansas|阿肯色
CA|California|加利福尼亚
CO|Colorado|科罗拉多
CT|Connecticut|康涅狄格
DE|Delaware|特拉华
FL|Florida|佛罗里达
GA|Georgia|佐治亚
HI|Hawaii|夏威夷
ID|Idaho|爱达荷
IL|Illinois|伊利诺伊
IN|Indiana|印第安纳
IA|Iowa|艾奥瓦
KS|Kansas|堪萨斯
KY|Kentucky|肯塔基
LA|Louisiana|路易斯安那
ME|Maine|缅因
MD|Maryland|马里兰
MA|Massachusetts|马萨诸塞
MI|Michigan|密歇根
MN|Minnesota|明尼苏达
MS|Mississippi|密西西比
MO|Missouri|密苏里
MT|Montana|蒙大拿
NE|Nebraska|内布拉斯加
NV|Nevada|内华达
NH|New Hampshire|新罕布什尔
NJ|New Jersey|新泽西
NM|New Mexico|新墨西哥
NY|New York|纽约
NC|North Carolina|北卡罗来纳
ND|North Dakota|北达科他
OH|Ohio|俄亥俄
OK|Oklahoma|俄克拉何马
OR|Oregon|俄勒冈
PA|Pennsylvania|宾夕法尼亚
RI|Rhode Island|罗得岛
SC|South Carolina|南卡罗来纳
SD|South Dakota|南达科他
TN|Tennessee|田纳西
TX|Texas|得克萨斯
UT|Utah|犹他
VT|Vermont|佛蒙特
VA|Virginia|弗吉尼亚
WA|Washington|华盛顿
WV|West Virginia|西弗吉尼亚
WI|Wisconsin|威斯康星
WY|Wyoming|怀俄明'''
states = [dict(zip(['code', 'name', 'nameZh'], line.split('|'))) for line in STATE_TEXT.splitlines()]
codes = {s['code'] for s in states}
roster = read('roster.json')
office_labels = {'US House':'联邦众议员', 'US Senate':'联邦参议员', 'Governor':'州长', 'Candidate':'参选人', 'Mississippi State Auditor':'州审计长'}
people = {}
for source in roster['people']:
    p = dict(source)
    p['status'] = 'current'
    p['office'] = office_labels.get(p['office'], p['office'])
    p['party'] = p['party'] if p['party'] in ('D','R') else 'I'
    people[p['id']] = p

for c in read('candidates.json')['people']:
    if c['id'] not in people:
        people[c['id']] = {'id':c['id'],'name':c['name'],'state':c['state'],'party':c['party'],'office':office_labels.get(c['office'],c['office']),'status':'candidate','url':c['url']}
    people[c['id']].setdefault('candidacies',[]).append({'office':office_labels.get(c['officeSought'],c['officeSought']),'electionYear':c['electionYear'],'url':c['url'],'asOf':c['statusAsOf'],'sources':c['sources']})

# Reviewed name aliases, never fuzzy-matching across individuals.
ALIASES = {'Mazie Hirono':'H001042','Susan Collins':'C001035','Riley Moore':'M001235','Andy Ogles':'O000175','Addison McDowell':'M001240','Troy Nehls':'N000026','Jerry Moran':'M000934','Judy Chu':'C001080','Pramila Jayapal':'J000298','Grace Meng':'M001188','Ted Lieu':'L000582','Mark Takano':'T000472'}
identity_data = read('legislator-identities.json')
identities = identity_data['identities']
if isinstance(identities,list):
    identities = {p.get('id',p.get('bioguide')):p for p in identities}
lis_ids = {(p.get('lis') or p.get('lisId')):key for key,p in identities.items() if p.get('lis') or p.get('lisId')}

# Same person, a new office: retain one profile and the historical event office.
office_changes = {bid:gov_id for gov_id,bid in identity_data['rosterAliases'].items()}

def ensure_person(person_id, name, state, party, office, url):
    person_id = office_changes.get(person_id, person_id)
    if person_id not in people:
        people[person_id] = {'id':person_id,'name':name,'state':state,'party':party if party in ('D','R') else 'I','office':office,'status':'historical','url':url}
    return person_id

def find_person(name,state,party,office,url):
    if name in ALIASES:
        assert ALIASES[name] in people, name
        return ALIASES[name]
    found = [p for p in people.values() if p['state']==state and norm(p['name'])==norm(name)]
    if len(found)==1:
        return found[0]['id']
    pid = f'historical-{state.lower()}-{norm(name)}'
    return ensure_person(pid,name,state,party,office,url)

records=[]
vote_sources = {
 'senate':{'title':'U.S. Senate — Roll Call 165, final passage of S.937','url':'https://www.senate.gov/legislative/LIS/roll_call_votes/vote1171/vote_117_1_00165.htm','publishedAt':'2021-04-22'},
 'house':{'title':'U.S. House Clerk — Roll Call 145, final passage of S.937','url':'https://clerk.house.gov/Votes/2021145','publishedAt':'2021-05-18'}
}

def vote_record(person_id,chamber,value,party,office):
    positive=value=='Yea'
    negative=value=='Nay'
    impact='supportive' if positive else 'restrictive' if negative else 'context'
    result='赞成' if positive else '反对' if negative else '未投票'
    return {'id':f'vote-117-{chamber}-s937-{person_id}','personId':person_id,'eventDate':vote_sources[chamber]['publishedAt'],'type':'vote','title':f'{result}《COVID-19 Hate Crimes Act》最终通过','summary':f'在 {"参议院第 165 次" if chamber=="senate" else "众议院第 145 次"}记名表决中，官方记录为{result}。S.937 针对疫情相关仇恨犯罪，包含审查、举报和数据支持措施。','role':f'最终通过表决 · {value}','office':office,'partyAtEvent':party,'impact':impact,'score':3 if positive else 2 if negative else 0,'scoreReason':'支持最终通过直接涉及仇恨犯罪应对的法案，计 3 分。' if positive else '反对这一权益保障法案，计 2 分；只记录该次表决，不据此认定歧视动机。' if negative else '未投票不等于反对，不计分。','billId':'US-117-S937','caseId':'US-117-S937','status':'2021-05-20 签署为 Public Law 117-13','statusAsOf':'2021-05-20','sources':[vote_sources[chamber],{'title':'Public Law 117-13 — enacted text','url':'https://www.govinfo.gov/content/pkg/PLAW-117publ13/html/PLAW-117publ13.htm','publishedAt':'2021-05-20'}],'verification':'primary','caveat':'本条是投票记录，不表示该人物提出或共同提案。反对票可能有不同的政策理由；缺席不计为反对。','scope':'全国；包括亚裔美国人的仇恨犯罪应对'}

for member in ET.parse(RESEARCH/'senate-117-165.xml').findall('./members/member'):
    name=member.findtext('first_name')+' '+member.findtext('last_name')
    lis=member.findtext('lis_member_id')
    assert lis in lis_ids, (name,lis)
    bid=lis_ids[lis]
    pid=ensure_person(bid,identities[bid]['name'],member.findtext('state'),member.findtext('party'),'联邦参议员（事件时）',vote_sources['senate']['url'])
    records.append(vote_record(pid,'senate',member.findtext('vote_cast'),member.findtext('party'),'联邦参议员'))

for item in ET.parse(RESEARCH/'house-117-145.xml').findall('./vote-data/recorded-vote'):
    member=item.find('legislator');bid=member.get('name-id')
    if member.get('state') not in codes:
        continue
    assert bid in identities, bid
    pid=ensure_person(bid,identities[bid]['name'],member.get('state'),member.get('party'),'联邦众议员（事件时）',vote_sources['house']['url'])
    records.append(vote_record(pid,'house',item.findtext('vote'),member.get('party'),'联邦众议员'))

excluded=[]
for name in ['legislation.json','posts.json']:
    for raw in read(name):
        if raw['name']=='Donald Trump':
            excluded.append({'id':raw['id'],'reason':'全国总统职务不归属某一州；暂存研究文件，避免将全国记录误归档为佛州地方职位。'})
            continue
        r=dict(raw)
        r['personId']=find_person(r['name'],r['state'],r['party'],r['office'],r['sources'][0]['url'])
        r['score']=r.pop('severity') if r['impact']!='context' else 0
        r.pop('severity',None)
        r['caseId']=r.get('billId') or r['id']
        # Standardize public speech to 1–3; proposed bills 3–4; enacted direct restrictions 4–5.
        if r['type']=='post':
            r['score']=min(r['score'],3)
        r['caveat']=r.pop('verificationNote',None) or (r['verification'] if r['verification'] not in ('primary','corroborated') else '')
        r['verification']='corroborated' if raw.get('verification')=='corroborated' else 'primary'
        r['partyAtEvent']=r.pop('party')
        r.pop('name');r.pop('state')
        records.append(r)

for supplement in read('supplemental-offices.json'):
    pid=supplement['id']
    if pid in people:
        people[pid].update(supplement)
        people[pid]['status']='current'
        people[pid]['supplementalOffice']=True

for p in people.values():
    p['recordCount']=sum(r['personId']==p['id'] for r in records)
records.sort(key=lambda r:(r['eventDate'],r['id']),reverse=True)
sources=[{'title':s['title'],'url':s['url'],'asOf':s.get('sourceLastUpdated',s.get('retrievedAt',roster['asOf']))[:10],'description':s.get('authority','')} for s in roster['sources']]
sources.extend([dict(s,asOf=s['publishedAt'],description='最终通过表决；逐人记录') for s in vote_sources.values()])
sources.append({'title':'Congress-legislators identity snapshot','url':identity_data.get('sourceUrl','https://github.com/unitedstates/congress-legislators'),'asOf':CUTOFF,'description':'仅用于历史人物标识与跨职务合并；在任身份以官方名录为准'})

archive={
 'meta':{'schemaVersion':1,'cutoff':CUTOFF,'reviewedAt':CUTOFF,'timezone':'America/Los_Angeles',
 'title':'Asian Civic Record · 华裔与亚裔公共记录合订本',
 'scope':'首版完整基础名册为 50 州现任联邦参众议员与州长，另有 3 位已核实的 2027 年州长参选人。另核实 7 位州级官员，附历史人物记录；州议会和市县职位未作全量名册。',
 'coverageNotice':'研究初版 · 50 州均有官方投票记录；X 帖文、其他法案和参选人是已核实样本，尚非全量收录。日期表示本次核查截止，不表示每个人的记录都已更新至当天。',
 'limitations':['名单截至 2026-12-05 核查：582 位在任者（432 名联邦众议员、100 名参议员、50 名州长）。部分在任者经任命或继任上任，不代表每人都赢得当前任期的选举。','2021 年 S.937 是唯一批量导入的投票基线。不同人物的资料搜集深度不同，累计评分会受收录量影响，不能当成全国完整排名。','在任名单和参选公告分别核查。3 位即将参选者只是样本，其他州参选人仍待核验；参选但尚无相关证据者不参与评分。','CA34、FL20、TX23 在本次官方众议院名录中为空缺；社区数据中的旧成员身份不作为当前在任依据。','法律状态只对应每条记录注明的来源日期；涉及购地限制的后续诉讼和执行范围没有全量更新。'],
 'excludedResearchRecords':excluded},
 'supplementalCurrentCount':sum(p.get('supplementalOffice',False) for p in people.values()),
 'states':states,'people':sorted(people.values(),key=lambda p:(p['state'],p['name'])),'records':records,'sources':sources,
 'sourceAudit':{'rosterCounts':roster['counts'],'vacancies':roster['vacancies'],'sourceDiscrepancies':roster['sourceDiscrepancies']}
}
(ROOT/'data'/'archive.json').write_text(json.dumps(archive,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'people':len(people),'current':sum(p['status']=='current' for p in people.values()),'records':len(records),'types':{t:sum(r['type']==t for r in records) for t in ['post','legislation','vote']},'statesWithRecords':len({people[r['personId']]['state'] for r in records})},ensure_ascii=False))
