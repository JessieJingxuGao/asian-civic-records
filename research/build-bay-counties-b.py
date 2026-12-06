import json
from pathlib import Path

AS_OF = '2026-12-05'
records = []

rosters = {
    'san-francisco': ('San Francisco Board of Supervisors — official roster', 'https://sfgov.legistar.com/MainBody.aspx'),
    'marin': ('Marin County — About the Board of Supervisors', 'https://www.marincounty.gov/departments/board/about-board-supervisors'),
    'napa': ('Napa County Board of Supervisors', 'https://www.napacounty.gov/2116/Board-of-Supervisors'),
    'solano': ('Solano County Board of Supervisors', 'https://www.solanocounty.gov/government/board-supervisors'),
    'sonoma': ('Sonoma County Board of Supervisors', 'https://sonomacounty.gov/administrative-support-and-fiscal-services/board-of-supervisors'),
}

# This describes the evidence behind an account link, separately from account type.
# A current-link can be on a campaign website; sourceNote identifies the host.
x_source_evidence = {
    'conniechansf': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 X 账号。'},
    'scsherrill': {'sourceStatus': 'historical', 'sourceDate': '2025-01-31', 'sourceNote': '2025-01-31 第二区办公室 newsletter 正文明确写出 @scsherrill；证据为第三方保存的历史邮件，尚未核实当前政府官网链接。'},
    'DannySauter': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 Twitter/X 账号。'},
    'alankennywong': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 X 账号。'},
    'bilalmahmood': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 Twitter/X 账号。'},
    'mattdorsey': {'sourceStatus': 'profile', 'sourceNote': 'X 账号简介标明 San Francisco 第六区监事并链接本人竞选网站；尚未核实当前政府官网对该账号的链接。'},
    'RafaelMandelman': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 X 账号。'},
    'jackiefielder_': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 Twitter/X 账号。'},
    'supbriancolbert': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的办公室 Linktree 直接链接该 X 账号，同时标明 Marin 第二区并链接县政府地区页面。'},
    'ericlucan': {'sourceStatus': 'current-link', 'sourceNote': '当前可访问的本人竞选网站直接链接该 Twitter/X 账号。'},
    'AnneCottrell': {'sourceStatus': 'directory', 'sourceNote': '2022 年 Democrats of Napa Valley 候选人社交账号目录列出该账号；属于历史第三方目录，尚未核实当前政府官网链接。'},
    'cassandracrj': {'sourceStatus': 'historical', 'sourceDate': '2023-12-14', 'sourceNote': '本人于 2023-12-14 提交的候选人问卷列出该 Twitter/X 网址；属于历史竞选材料，尚未核实当前政府官网链接。'},
    'supervisorgore': {'sourceStatus': 'directory', 'sourceNote': 'After the Fire 访谈发布方的嘉宾介绍列出该 X 账号；属于合作机构人物资料，尚未核实当前政府官网链接。'},
    'SonomaDistrict5': {'sourceStatus': 'current-link', 'sourceNote': '当前 Sonoma 第五区政府官网直接链接该 Twitter/X 办公室账号；这是地区办公室账号。'},
}

def add(county, district, name, office, handle=None, account_type=None, account_source=None, source_title=None, note=None):
    title, roster = rosters[county]
    item = {
        'id': f'county-{county}-{district}',
        'level': 'county',
        'district': str(district),
        'name': name,
        'party': None,
        'counties': [county],
        'officeUrl': office,
        'xAccounts': [],
        'sources': [{'title': title, 'url': roster}, {'title': f'{name} — official district page', 'url': office}],
        'status': 'current',
        'asOf': AS_OF,
    }
    if handle:
        item['xAccounts'].append({'handle': handle, 'url': f'https://x.com/{handle}', 'type': account_type, 'sourceUrl': account_source, **x_source_evidence[handle]})
        item['sources'].append({'title': source_title or f'{name} — X account source', 'url': account_source})
    else:
        item['note'] = '尚未核实公开 X 账号'
    if note:
        item['note'] = (item.get('note', '') + '；' + note).strip('；')
    records.append(item)

sf = [
    ('Connie Chan','connie-chan','conniechansf','campaign','https://www.conniechansf.com/','Campaign website links to X'),
    ('Stephen Sherrill','stephen-sherrill','scsherrill','official','https://politicalemails.org/messages/1714610','District 2 January 2025 newsletter — supervisor identifies X handle'),
    ('Danny Sauter','danny-sauter','DannySauter','campaign','https://dannysauter.com/','Campaign website links to Twitter'),
    ('Alan Wong','alan-wong','alankennywong','campaign','https://alanwong.com/','Campaign website links to X'),
    ('Bilal Mahmood','bilal-mahmood','bilalmahmood','campaign','https://www.bilalmahmood.com/','Campaign website links to Twitter'),
    ('Matt Dorsey','matt-dorsey','mattdorsey','personal','https://x.com/mattdorsey/with_replies','X profile identifies District 6 office and links to campaign website'),
    ('Myrna Melgar','myrna-melgar',None,None,None,None),
    ('Rafael Mandelman','rafael-mandelman','RafaelMandelman','campaign','https://www.rafaelmandelman.com/','Campaign website links to X'),
    ('Jackie Fielder','jackie-fielder','jackiefielder_','campaign','https://jackieforsf.com/','Campaign website links to Twitter'),
    ('Shamann Walton','shamann-walton',None,None,None,None),
    ('Chyanne Chen','chyanne-chen',None,None,None,None),
]
for district, row in enumerate(sf, 1):
    name, slug, handle, typ, source, title = row
    office = f'https://www.sf.gov/profile--{slug}' if district != 4 else 'https://www.sf.gov/alan-wong'
    add('san-francisco', district, name, office, handle, typ, source, title)

marin = [('Mary Sackett','mary-sackett'),('Brian Colbert','brian-colbert'),('Stephanie Moulton-Peters','stephanie-moulton-peters'),('Dennis Rodoni','dennis-rodoni'),('Eric Lucan','eric-lucan')]
for district, (name, slug) in enumerate(marin, 1):
    kwargs = {}
    if district == 2:
        kwargs = {'handle':'supbriancolbert','account_type':'official','account_source':'https://linktr.ee/supervisorcolbert','source_title':'Brian Colbert official Linktree — X link'}
    elif district == 5:
        kwargs = {'handle':'ericlucan','account_type':'campaign','account_source':'https://www.ericlucan.com/','source_title':'Eric Lucan campaign website — Twitter link'}
    add('marin', district, name, f'https://www.marincounty.gov/departments/board/district-{district}/{slug}', **kwargs)

napa = [('Joelle Gallagher',1350),('Liz Alessio',1358),('Anne Cottrell',1366),('Amber Manfree',1372),('Belia Ramos',1379)]
for district, (name, page) in enumerate(napa, 1):
    kwargs = {}
    if district == 3:
        kwargs = {'handle':'AnneCottrell','account_type':'campaign','account_source':'https://napavalleydems.org/wp-content/uploads/Social-Media-Endorsed-Candidates-Targeted-CA-Congress-Senate-Links.pdf','source_title':'Democrats of Napa Valley — endorsed candidates social media directory', 'note':'X 账号由地方党组织发布的候选人社交目录交叉核实；不表示该非党派席位的党派归属。'}
    add('napa', district, name, f'https://www.napacounty.gov/{page}/District-{district}', **kwargs)

solano = [('Cassandra James','cassandra-james-district-1'),('Monica Brown','monica-brown-district-2'),('Wanda Williams','wanda-williams-district-3'),('John M. Vasquez','supervisor-john-m-vasquez'),('Mitch Mashburn','mitch-mashburn-district-5')]
for district, (name, slug) in enumerate(solano, 1):
    kwargs = {}
    if district == 1:
        kwargs = {'handle':'cassandracrj','account_type':'campaign','account_source':'https://progressivedemocratsofbenicia.org/wp-content/uploads/2024/02/Cassandra-James-for-District-1-Supervisor-Dec.-2023-Central-Committee-Questionnaire.pdf','source_title':'Cassandra James — self-submitted candidate questionnaire with X URL'}
    add('solano', district, name, f'https://www.solanocounty.gov/government/board-supervisors/board-members/{slug}', **kwargs)

sonoma = ['Rebecca Hermosillo','David Rabbitt','Chris Coursey','James Gore','Lynda Hopkins']
for district, name in enumerate(sonoma, 1):
    office = f'https://sonomacounty.gov/administrative-support-and-fiscal-services/board-of-supervisors/supervisorial-districts/board-of-supervisors-district-{district}' if district != 5 else 'https://sonomacounty.gov/district5'
    kwargs = {}
    if district == 4:
        kwargs = {'handle':'supervisorgore','account_type':'official','account_source':'https://www.howtodisaster.com/013-day-2-day-2-embracing-relentless-imperfect-progress-in-disaster-recovery-with-james-gore/','source_title':'James Gore — After the Fire interview speaker profile includes X URL'}
    elif district == 5:
        kwargs = {'handle':'SonomaDistrict5','account_type':'official','account_source':office,'source_title':'District 5 official website links to office Twitter account'}
    add('sonoma', district, name, office, **kwargs)

sources = [{'title': title, 'url': url} for title, url in rosters.values()]
sources += [
    {'title': 'San Francisco official 2026 bond offering — current supervisors by district', 'url':'https://media.api.sf.gov/documents/18273_City_and_County_of_SF_2026A_COPs_OS.pdf'},
    {'title': 'Marin County FY2026–28 budget — current board roster and nonpartisan election rule', 'url':'https://assets.marincounty.gov/marincounty-prod/public/2026-05/FY2026-28%20June%20Budget%20Book%20-%20reduced%20size.pdf'},
    {'title': 'California Secretary of State — 2026 California Roster (Sonoma current board)', 'url':'https://admin.cdn.sos.ca.gov/ca-roster/2026/complete-roster.pdf'},
]

out = {
    'records': records,
    'sources': sources,
    'limitations': [
        '覆盖五县全部31个现任县监事席位，资料截止2026-12-05；不将2027年才就职的继任者写成现任。',
        '本文件仅收录县监事（San Francisco兼市议会）；不包括独立城市的市长、市议员、学区及特别区席位，也不包括参选人。',
        'X链接来自本人或办公室网页、本人公告/问卷、本人X简介或直接合作机构的资料；未核实的账号保持为空，不能解读为该人没有账号。',
        '账号链接核实不保证账号活跃、无需登录或所有历史帖文可读；campaign类型表示链接来源为竞选网站或竞选材料，不判断每条帖文性质。',
        '每个 X 链接的 sourceStatus 区分当前可访问网页直接链接（current-link）、历史公告或竞选材料（historical）、第三方目录或机构人物资料（directory）、账号自身简介（profile）；sourceNote 说明具体证据，current-link 不一定来自政府官网。',
        '地方县监事席位为非党派职位，party统一为null；不从个人观点、姓名或第三方评价推断党派。',
        '未把政府网站页脚的全县或全市X账号误记为个人账号。',
    ],
    'coverage': {'asOf': AS_OF, 'expectedSeats':31, 'coveredSeats':len(records), 'peopleWithVerifiedX':sum(bool(r['xAccounts']) for r in records), 'counties': {c: {'expectedSeats': 11 if c == 'san-francisco' else 5, 'coveredSeats':sum(c in r['counties'] for r in records), 'peopleWithVerifiedX':sum(c in r['counties'] and bool(r['xAccounts']) for r in records)} for c in rosters}},
}
Path(__file__).with_name('bay-counties-b.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(out['coverage'],ensure_ascii=False))
