"""Refresh the public directory using official employer feeds and the Python standard library."""
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HK = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(HK).date().isoformat()
FILE = Path(__file__).with_name("jobs.json")
BOARDS = {
    "point72": "Point72", "bybit": "Bybit", "binance": "Binance",
    "okx": "OKX", "galaxydigitalservices": "Galaxy", "aqr": "AQR",
    "capstoneinvestmentadvisors": "Capstone Investment Advisors",
    "squarepointcapital": "Squarepoint Capital",
}
WORKDAY = {
    "aia": ("wd3", "External", "AIA"),
    "prudential": ("wd3", "prudential", "Prudential"),
    "pimco": ("wd1", "pimco-careers", "PIMCO"),
    "ing": ("wd3", "ICSGBLCOR", "ING"),
    "wellington": ("wd5", "External", "Wellington Management"),
    "mizuhogroup": ("wd102", "External", "Mizuho Securities"),
    "jainglobal": ("wd5", "LinkedInCareerSite", "Jain Global"),
}
CITIES = {
    "香港": r"\bhong\s*kong\b|\bhk\b|香港", "上海": "shanghai|上海", "北京": "beijing|北京",
    "深圳": "shenzhen|深圳", "廣州": "guangzhou|广州|廣州", "杭州": "hangzhou|杭州",
    "成都": "chengdu|成都", "南京": "nanjing|南京", "武漢": "wuhan|武汉|武漢",
    "蘇州": "suzhou|苏州|蘇州", "天津": "tianjin|天津", "大連": "dalian|大连|大連",
    "西安": "xi[ ’'-]?an|西安", "青島": "qingdao|青岛|青島", "重慶": "chongqing|重庆|重慶",
}
INTERNSHIP = r"\bintern(?:ship)?s?\b|\bsummer analyst\b|off[- ]cycle analyst|实习|實習|accelerat(?:or|ion) program"
EXCLUDE = (r"\bquant\w*|algorithmic trading|\btrader\b|systematic trading|market making|量化|"
           r"insurance sales|financial advisor|wealth advisor|保[險险][銷销]售|marketing|branding|"
           r"communications|human resources|recruitment|talent acquisition|business development|"
           r"expression of interest|talent pool|graduate programme|campus ambassador")
FUNCTIONS = {
    "精算": r"actuar|精算", "風險及合規": r"risk|compliance|aml|kyc|合规|合規|風險|风险",
    "財務及審計": r"financ(?:e|ial)|accounting|audit|treasury|財務|财务|審計|审计",
    "銀行及投資": r"banking|investment|asset manag|portfolio|equity|equities|fixed income|"
                 r"private credit|securities|capital markets|fundamental|wealth manag|投資|投资|銀行|银行",
    "環球市場及營運": r"global markets|prime services|payments|settlement|trade support|交易營運",
    "證券研究": r"equity research|research analyst|research intern|corporate access|行業研究|行业研究",
}
TECH = r"blockchain|smart contract|web3|wallet|on.chain|security engineer|software|developer|backend|front.end|test (?:development )?engineer|區塊鏈|区块链"
CRYPTO = {"binance", "bybit", "okx", "galaxydigitalservices"}


def match(pattern, text):
    return re.search(pattern, text, re.I)


def places(text):
    cities = [c for c, p in CITIES.items() if match(p, text)]
    if not cities and match(r"mainland china|china mainland|^china$|中国大陆|中國大陸", text.strip()):
        cities = ["中國大陸"]
    return cities


def classify(title, source):
    if not match(INTERNSHIP, title) or match(EXCLUDE, title):
        return
    if source in CRYPTO and match(TECH, title):
        return "區塊鏈", "區塊鏈技術"
    for label, pattern in FUNCTIONS.items():
        if match(pattern, title):
            return ("區塊鏈" if source in CRYPTO else "金融"), label


def request(url, params=None):
    data = json.dumps(params).encode() if params is not None else None
    req = Request(url, data, {"Accept": "application/json", "Content-Type": "application/json",
                              "User-Agent": "InternshipDesk/1.0 (public job directory)"})
    with urlopen(req, timeout=20) as response:
        return json.loads(response.read(24000000))


def record(source, ref, company, title, location, url, end=None):
    cities = places(location)
    category = classify(title, source)
    if not cities or not category or not ref or not re.fullmatch(r"[\w.-]+", str(ref)):
        return
    link = urlsplit(url)
    if link.scheme != "https" or link.username or link.password or not link.hostname:
        return
    deadline = None
    if end:
        deadline = (dt.datetime.fromisoformat(end.replace("Z", "+00:00")).astimezone(HK).date().isoformat()
                    if "T" in end else dt.date.fromisoformat(end).isoformat())
    return dict(id=f"{source}:{ref}", company=company, title=title.strip(), cities=cities,
                category=category[0], function=category[1], url=url, deadline=deadline,
                checkedAt=TODAY, status="closed" if deadline and deadline < TODAY else "open")


def greenhouse(source):
    body = request(f"https://boards-api.greenhouse.io/v1/boards/{source}/jobs")
    rows = body["jobs"]
    if not rows or body.get("meta", {}).get("total", len(rows)) != len(rows):
        raise ValueError("incomplete board")
    for j in rows:
        link = urlsplit(j["absolute_url"])
        if link.hostname not in {"boards.greenhouse.io", "job-boards.greenhouse.io",
                                  "job-boards.eu.greenhouse.io", "boards.eu.greenhouse.io"}:
            continue
        if link.path.rstrip("/") != f"/{source}/jobs/{j['id']}":
            continue
        yield record(source, j["id"], BOARDS[source], j["title"], j["location"]["name"],
                     link._replace(query="", fragment="").geturl(), j.get("application_deadline"))


def workday(source):
    shard, site, company = WORKDAY[source]
    host = f"{source}.{shard}.myworkdayjobs.com"
    base = f"https://{host}/wday/cxs/{source}/{site}"
    for offset in range(0, 200, 20):
        results = request(base + "/jobs", dict(appliedFacets={}, limit=20, offset=offset, searchText="Intern Hong Kong" if source == "ing" else "Intern"))
        for job in results["jobPostings"]:
            location = job["locationsText"]
            if not classify(job["title"], source) or not (places(location) or match("locations", location)):
                continue
            path = job["externalPath"]
            if not path.startswith("/job/"):
                continue
            time.sleep(.35)
            detail = request(base + path)["jobPostingInfo"]
            if detail.get("canApply") is not True or detail.get("posted") is False:
                continue
            url = detail["externalUrl"]
            if urlsplit(url).hostname != host or "/job/" not in url:
                continue
            locations = ", ".join([detail["location"], *(detail.get("additionalLocations") or [])])
            yield record(source, detail["jobReqId"], company, detail["title"], locations, url, detail.get("endDate"))
        if len(results["jobPostings"]) < 20 or offset + 20 >= results.get("total", 201):
            return
        time.sleep(.4)
    raise ValueError("page limit")


def jpm():
    base = "https://jpmc.fa.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
    for offset in range(0, 600, 25):
        data = request(base + "?onlyData=true&expand=requisitionList&finder=findReqs;"
                       f"siteNumber=CX_1001,keyword=Internship,limit=25,offset={offset}")["items"][0]
        for j in data["requisitionList"]:
            link = f"https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/{j['Id']}"
            yield record("jpm", j["Id"], "J.P. Morgan", j["Title"], j["PrimaryLocation"],
                         link, j.get("PostingEndDate"))
        if offset + 25 >= data["TotalJobsCount"]:
            return
        time.sleep(.35)
    raise ValueError("page limit")


def merge(previous, latest, complete, now):
    # Never publish an empty refresh or replace the last known good data on a broad outage.
    found = {r["id"]: r for r in latest if r}
    if not any(j["status"] == "open" for j in found.values()):
        raise ValueError("No live matches. Keeping previous file.")
    for old in previous:
        if old["id"] in found:
            continue
        j = old.copy()
        source = j["id"].split(":")[0]
        if j["deadline"] and j["deadline"] < TODAY:
            j["status"] = "closed"
        elif j["status"] != "closed":
            j["status"] = "uncertain"
            if source in complete and source in BOARDS:
                # Only full, unfiltered boards provide reliable absence evidence.
                if j.get("missingSince") and j["missingSince"] < TODAY:
                    j["status"] = "closed"
                j.setdefault("missingSince", TODAY)
        found[j["id"]] = j
    jobs = sorted(found.values(), key=lambda x: x["id"])
    if len(jobs) > 3500 or len({j["url"] for j in jobs}) != len(jobs):
        raise ValueError("Invalid job count or duplicate URLs")
    return dict(version=1, updatedAt=TODAY, finishedAt=now, complete=sorted(complete), jobs=jobs)


def main():
    earlier = json.loads(FILE.read_text(encoding="utf-8"))["jobs"] if FILE.exists() else []
    matches, complete = [], set()
    for name in [*BOARDS, *WORKDAY, "jpm"]:
        before = len(matches)
        try:
            items = greenhouse(name) if name in BOARDS else workday(name) if name in WORKDAY else jpm()
            for job in items:
                if job:
                    matches.append(job)
            complete.add(name)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            print(f"Partial refresh for {name} ({type(exc).__name__}, {getattr(exc,'code','-')})")
        print(name, len(matches) - before, flush=True)
    output = merge(earlier, matches, complete, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    contents = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    if len(contents.encode()) > 3000000:
        sys.exit("Feed too large")
    FILE.with_suffix(".tmp").write_text(contents, encoding="utf-8")
    FILE.with_suffix(".tmp").replace(FILE)
    print(f"Saved {len(output['jobs'])} records from {len(complete)} completed searches")


if __name__ == "__main__":
    main()
