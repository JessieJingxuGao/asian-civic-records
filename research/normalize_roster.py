"""Build a public-office roster from the downloaded, dated source snapshots.

Run from this directory after refreshing the named source files. No package dependencies.
The official House/Senate directories determine office membership; community data
supplies identifiers, terms, and official X account pointers. A roster is not an
endorsement or a completed review of anybody's statements.
"""

from collections import Counter
from datetime import datetime, timezone
from html import unescape
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
AS_OF = "2026-12-05"
STATES = dict(item.split(":", 1) for item in (
    "AL:Alabama|AK:Alaska|AZ:Arizona|AR:Arkansas|CA:California|CO:Colorado|"
    "CT:Connecticut|DE:Delaware|FL:Florida|GA:Georgia|HI:Hawaii|ID:Idaho|"
    "IL:Illinois|IN:Indiana|IA:Iowa|KS:Kansas|KY:Kentucky|LA:Louisiana|"
    "ME:Maine|MD:Maryland|MA:Massachusetts|MI:Michigan|MN:Minnesota|"
    "MS:Mississippi|MO:Missouri|MT:Montana|NE:Nebraska|NV:Nevada|"
    "NH:New Hampshire|NJ:New Jersey|NM:New Mexico|NY:New York|"
    "NC:North Carolina|ND:North Dakota|OH:Ohio|OK:Oklahoma|OR:Oregon|"
    "PA:Pennsylvania|RI:Rhode Island|SC:South Carolina|SD:South Dakota|"
    "TN:Tennessee|TX:Texas|UT:Utah|VT:Vermont|VA:Virginia|WA:Washington|"
    "WV:West Virginia|WI:Wisconsin|WY:Wyoming"
).split("|"))
STATE_CODES = {name: code for code, name in STATES.items()}
PARTIES = {"Republican": "R", "Democrat": "D", "Democratic": "D", "Independent": "I"}


def read(name):
    return json.loads((ROOT / name).read_text())


def retrieved(name):
    return datetime.fromtimestamp((ROOT / name).stat().st_mtime, timezone.utc).isoformat()


def text(value):
    return " ".join(unescape(re.sub("<[^>]+>", " ", value)).split())


def normalized_name(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(c))


community = read("legislators-current.json")
community_by_id = {p["id"]["bioguide"]: p for p in community}
community_house = {(p["terms"][-1]["state"], p["terms"][-1].get("district")): p
                   for p in community if p["terms"][-1]["type"] == "rep"}
social = {p["id"]["bioguide"]: p.get("social", {})
          for p in read("legislators-social-media.json")}
current_commit = read("repo-current-commit.json")[0]
social_commit = read("repo-social-commit.json")[0]
people, vacancies, discrepancies = [], [], []


def congressional_record(person, official_name, state, party, office, official_url, directory, district=None):
    term = person["terms"][-1] if person else {}
    pid = person["id"]["bioguide"] if person else f"{office}-{state}-{district}"
    record = {
        "id": pid,
        "name": person["name"].get("official_full", official_name) if person else official_name,
        "state": state,
        "party": party,
        "office": office,
        "termStart": term.get("start"),
        "termEnd": term.get("end"),
        "url": official_url,
        "status": "current-officeholder-in-directory",
        "asOf": AS_OF,
        "membershipSource": directory,
        "membershipCheck": "matched-official-directory",
        "evidenceCoverage": "not-reviewed",
    }
    if district is not None:
        record["district"] = district
    if person:
        record["bioguideId"] = pid
        record["fecIds"] = person["id"].get("fec", [])
        record["termSource"] = "congress-legislators"
        if PARTIES.get(term.get("party")) != party:
            discrepancies.append({"id": pid, "field": "party", "community": term.get("party"), "official": party})
        if social.get(pid, {}).get("twitter"):
            record["xHandle"] = social[pid]["twitter"]
            record["xSource"] = "congress-legislators-social-media"
            record["xVerification"] = "source-directory-only; not individually checked"
    return record


house_html = (ROOT / "house-directory.html").read_text()
for table in re.findall(r"<table\b[^>]*>(.*?)</table>", house_html, re.S):
    caption = re.search(r"<caption\b[^>]*>(.*?)</caption>", table, re.S)
    state = STATE_CODES.get(text(caption.group(1))) if caption else None
    if not state:
        continue
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S):
        cols = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
        if len(cols) < 3:
            continue
        district_label, directory_name, party = map(text, cols[:3])
        district = 0 if district_label == "At Large" else int(re.search(r"\d+", district_label).group())
        link = re.search(r'href="([^"]+)"', cols[1])
        url = unescape(link.group(1)) if link else None
        if "vacancy" in directory_name.lower() or (url and "/vacancy" in url):
            vacancies.append({"state": state, "district": district, "office": "US House", "url": url, "asOf": AS_OF})
            if community_house.get((state, district)):
                discrepancies.append({"office": "US House", "state": state, "district": district, "field": "membership", "community": community_house[(state, district)]["name"], "official": directory_name, "resolution": "official-directory-vacancy-takes-precedence"})
            continue
        person = community_house.get((state, district))
        if person and normalized_name(person["name"]["last"].split()[-1]) not in normalized_name(directory_name):
            discrepancies.append({"office": "US House", "state": state, "district": district, "community": person["name"], "official": directory_name})
            person = None
        name_parts = directory_name.split(", ", 1)
        name = " ".join(reversed(name_parts))
        people.append(congressional_record(person, name, state, party, "US House", url, "house-directory", district))

senate_xml = ET.parse(ROOT / "senate-current.xml").getroot()
for member in senate_xml.findall("member"):
    state = member.findtext("state")
    if state not in STATES:
        continue
    person = community_by_id.get(member.findtext("bioguide_id"))
    name = member.findtext("first_name") + " " + member.findtext("last_name")
    people.append(congressional_record(person, name, state, member.findtext("party"), "US Senate", member.findtext("website"), "senate-directory"))

governor_social = {}
for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", (ROOT / "nga-social.html").read_text(), re.S):
    cols = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.S)
    if len(cols) < 3 or text(cols[0]) not in STATE_CODES:
        continue
    website = re.search(r'href="([^"]+)"[^>]*>Website</a>', cols[2])
    twitter = re.search(r'href="https?://(?:www\.)?(?:twitter|x)\.com/([^"/?]+)', cols[2])
    governor_social[STATE_CODES[text(cols[0])]] = {
        "name": text(cols[1]).removeprefix("Gov. "),
        "url": website.group(1) if website else None,
        "xHandle": twitter.group(1) if twitter else None,
    }

for governor in read("nga-governor-profiles.json"):
    state = STATE_CODES.get(governor["stateName"])
    if not state:
        continue
    source_social = governor_social.get(state, {})
    matches = source_social.get("name") == governor["name"]
    start = re.search(r"([A-Za-z]+ \d{1,2}, \d{4}) - Current", governor.get("terms") or "")
    term_start = datetime.strptime(start.group(1), "%B %d, %Y").date().isoformat() if start else None
    person = {
        "id": "gov-" + state.lower() + "-" + re.sub(r"[^a-z0-9]+", "-", governor["name"].lower()).strip("-"),
        "name": governor["name"], "state": state,
        "party": PARTIES.get(governor["party"], "Other"), "office": "Governor",
        "termStart": term_start, "termEnd": None,
        "url": source_social.get("url") if matches else governor["url"],
        "profileUrl": governor["url"],
        "status": "current-officeholder-in-directory", "asOf": AS_OF,
        "membershipSource": "nga-governors", "membershipCheck": "listed-in-NGA-current-directory",
        "evidenceCoverage": "not-reviewed",
    }
    if matches and source_social.get("xHandle"):
        person["xHandle"] = source_social["xHandle"]
        person["xSource"] = "nga-social"
        person["xVerification"] = "source-directory-only; not individually checked"
    if not matches:
        discrepancies.append({"office": "Governor", "state": state, "field": "social-directory-name", "profile": governor["name"], "socialDirectory": source_social.get("name")})
    people.append(person)

people.sort(key=lambda p: (p["state"], p["office"], p["name"]))
assert len({p["id"] for p in people}) == len(people), "Duplicate person ID"
assert len({p["state"] for p in people}) == 50, "Not all 50 states represented"
assert sum(p["office"] == "US Senate" for p in people) == 100
assert sum(p["office"] == "Governor" for p in people) == 50
assert sum(p["office"] == "US House" for p in people) + len(vacancies) == 435

roster = {
    "schemaVersion": 1,
    "asOf": AS_OF,
    "retrievedAt": max(retrieved(name) for name in ("house-directory.html", "senate-current.xml", "nga-governors.html", "nga-social.html")),
    "timezone": "America/Los_Angeles",
    "scope": "50 states; incumbent US House, US Senate and governors. No state legislators, other statewide officers, local offices, DC or territories.",
    "source": "Official House and Senate membership directories; NGA current governor profiles; congress-legislators identifiers and X-account pointers.",
    "sources": [
        {"id": "house-directory", "title": "U.S. House Directory of Representatives", "url": "https://www.house.gov/representatives", "retrievedAt": retrieved("house-directory.html"), "sourceLastModified": "2026-12-06T03:30:09Z", "authority": "official-government"},
        {"id": "senate-directory", "title": "U.S. Senate current-member XML", "url": "https://www.senate.gov/general/contact_information/senators_cfm.xml", "retrievedAt": retrieved("senate-current.xml"), "sourceLastUpdated": senate_xml.findtext("last_updated"), "authority": "official-government"},
        {"id": "congress-legislators", "title": "unitedstates/congress-legislators", "url": "https://github.com/unitedstates/congress-legislators", "snapshotCommit": current_commit["sha"], "sourceLastUpdated": current_commit["commit"]["committer"]["date"], "authority": "community-maintained; CC0"},
        {"id": "congress-legislators-social-media", "title": "Congress official social-media directory", "url": "https://github.com/unitedstates/congress-legislators/blob/main/legislators-social-media.yaml", "snapshotCommit": social_commit["sha"], "sourceLastUpdated": social_commit["commit"]["committer"]["date"], "authority": "community-maintained; CC0"},
        {"id": "nga-governors", "title": "National Governors Association current governors", "url": "https://www.nga.org/governors/", "retrievedAt": max(p["retrievedAt"] for p in read("nga-governor-profiles.json")), "authority": "governors-association", "note": "Individual profiles checked for party and current term; source provides no explicit snapshot date."},
        {"id": "nga-social", "title": "National Governors Association social accounts", "url": "https://www.nga.org/governors/social/", "retrievedAt": retrieved("nga-social.html"), "authority": "governors-association"},
    ],
    "counts": {"people": len(people), "states": 50, "offices": dict(Counter(p["office"] for p in people)), "withXHandle": sum(bool(p.get("xHandle")) for p in people)},
    "people": people,
    "vacancies": vacancies,
    "sourceDiscrepancies": discrepancies,
    "limitations": [
        "Source retrieval date and office term dates are different concepts. This is a dated directory snapshot, not a guarantee against changes after retrieval.",
        "A roster entry means a person is listed as an incumbent; it does not mean their X history or legislative record has been comprehensively researched.",
        "X handles are pointers supplied by source directories, not individually verified accounts or complete post archives. Deleted, private, suspended and unindexed posts are not available here.",
        "Governors' precise future term-end dates are left null because NGA supplies Current rather than an exact end date. Newly elected successors do not replace incumbents until they take office.",
        "Some incumbents entered by appointment or succession. This directory does not assert that every incumbent won the election for the term currently served.",
        "Political party is recorded from the official membership directory or NGA profile. Independents remain separate rather than being assigned a red/blue party.",
        "Candidates are maintained separately and need an explicit upcoming election and a current candidacy source; an FEC registration alone does not establish an active campaign.",
    ],
}
(ROOT / "roster.json").write_text(json.dumps(roster, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({"counts": roster["counts"], "vacancies": vacancies, "discrepancies": discrepancies}, indent=2))
