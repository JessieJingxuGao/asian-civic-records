#!/usr/bin/env python3
"""Publication guards: all county seats, no duplicate seat, sourced X accounts."""
import json
import re
import hashlib
from pathlib import Path
from urllib.parse import urlparse

root=Path(__file__).resolve().parents[1]
d=json.loads((root/'data/bay-area.json').read_text())
rs=d['records']
counties={c['id'] for c in d['counties']}
assert len(counties)==9
assert len({r['id'] for r in rs})==len(rs),'Duplicate record ID'
seats=set()
for r in rs:
 assert r['counties'] and set(r['counties'])<=counties,r['id']
 assert r['level'] in d['levels'],r['id']
 assert r['status'] in ('current','vacant'),r['id']
 assert r['asOf']<=d['meta']['asOf'],r['id']
 assert urlparse(r['officeUrl']).scheme=='https',r['id']
 assert r['sources'] and all(urlparse(s['url']).scheme=='https' for s in r['sources']),r['id']
 if r['status']=='current':assert r['name'],r['id']
 if r['status']=='vacant':assert not r['xAccounts'],r['id']
 if r['level']!='us-senate':
  seat=(r['level'],r['counties'][0] if r['level']=='county' else 'CA',r['district'])
  assert seat not in seats,seat
  seats.add(seat)
 for a in r['xAccounts']:
  assert re.fullmatch(r'[A-Za-z0-9_]{1,15}',a['handle']),a
  assert a['url'].lower()=='https://x.com/'+a['handle'].lower(),a
  assert urlparse(a['sourceUrl']).scheme=='https',a
  assert a['type'] in ('official','personal','campaign','directory'),a
for c in counties:
 actual={int(r['district']) for r in rs if r['level']=='county' and r['counties']==[c]}
 expected=set(range(1,12 if c=='san-francisco' else 6))
 assert actual==expected,(c,actual)
assert sum(r['level']=='county' for r in rs)==51
assert sum(r['level']=='us-senate' for r in rs)==2
expected_districts={
 'us-house':{2,4,7,8,9,10,11,12,14,15,16,17,18,19},
 'state-senate':{2,3,5,7,9,10,11,13,15},
 'state-assembly':{2,4,11,12,14,15,16,17,18,19,20,21,23,24,25,26,28,29},
}
for level,expected in expected_districts.items():
 assert {int(r['district']) for r in rs if r['level']==level}==expected,level
for filename,source in d['sourceAudit'].items():
 assert hashlib.sha256((root/'research'/filename).read_bytes()).hexdigest()==source['sha256'],filename
print(f"PASS: {len(rs)} unique seats/records; complete 51 county seats; nine counties; current/vacant statuses; all accounts and office records sourced.")
