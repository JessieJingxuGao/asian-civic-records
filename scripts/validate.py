#!/usr/bin/env python3
"""Meaningful data guards for publication: provenance, identity, votes, dates, score."""
import json
import collections
import datetime
import re
from pathlib import Path
from urllib.parse import urlparse

root=Path(__file__).resolve().parents[1]
data=json.loads((root/'data/archive.json').read_text())
ps={p['id']:p for p in data['people']}
rs=data['records']
assert len(ps)==len(data['people']), 'Duplicate person ID'
assert len({r['id'] for r in rs})==len(rs), 'Duplicate record ID'
states={s['code'] for s in data['states']}
assert len(states)==50
assert all(p['state'] in states and p['party'] in ('D','R','I') for p in ps.values())
assert sum(p['status']=='current' for p in ps.values())==data['sourceAudit']['rosterCounts']['people']+data['supplementalCurrentCount']
assert len({p['state'] for p in ps.values() if p['status']=='current'})==50
assert len({ps[r['personId']]['state'] for r in rs})==50
for r in rs:
    assert r['personId'] in ps,r['id']
    assert r['sources'] and all(urlparse(s['url']).scheme=='https' for s in r['sources']),r['id']
    assert r['eventDate']<=data['meta']['cutoff'],r['id']
    datetime.date.fromisoformat(r['eventDate'])
    assert isinstance(r['score'],int) and 0<=r['score']<=5,r['id']
    assert r['scoreReason'] and r['summary'] and r['role'],r['id']
    assert (r['impact']=='context') == (r['score']==0),r['id']
    if r['type']=='post':
        assert re.match(r'https://(?:x|twitter)\.com/[^/]+/status/\d+',r['postUrl']),r['id']
        assert r['score']<=3,r['id']
    if r['type']=='vote':
        assert r['caseId']=='US-117-S937'
        assert r['score']==(3 if 'Yea' in r['role'] else 2 if 'Nay' in r['role'] else 0)
for chamber,expected in [('senate',{'supportive':94,'restrictive':1,'context':5}),('house',{'supportive':364,'restrictive':62,'context':3})]:
    votes=[r for r in rs if r['id'].startswith(f'vote-117-{chamber}-')]
    assert dict(collections.Counter(r['impact'] for r in votes))==expected,chamber
# Governor/senator office changes must remain one person.
assert not any(p['id'] in ('B001310','A000377','S001209','S001207') for p in ps.values())
assert all(p['status']!='candidate' or p.get('candidacies') for p in ps.values())
print(f'PASS: {len(ps)} unique people; {len(rs)} sourced records; 50 states; both official vote totals; cutoff; dates; score rules; candidacies; cross-office identity.')
