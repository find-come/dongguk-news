"""구글 뉴스 RSS에서 keywords.json 의 키워드로 기사를 모아 data/news.json 에 누적 저장합니다."""
import json, hashlib, time, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta

KST = timezone(timedelta(hours=9))
KEEP_DAYS = 60          # 이 기간이 지난 기사는 목록에서 정리
SEARCH_WINDOW = "7d"    # 매번 최근 7일치를 검색 (주말·연휴 기사까지 놓치지 않음)
OUT = "data/news.json"

def fetch(query):
    q = urllib.parse.quote(f"{query} when:{SEARCH_WINDOW}")
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return ET.fromstring(r.read())

def main():
    cfg = json.load(open("keywords.json", encoding="utf-8"))
    try:
        old = json.load(open(OUT, encoding="utf-8"))["items"]
    except Exception:
        old = []
    items = {it["id"]: it for it in old}
    now = datetime.now(KST)

    for group in cfg["groups"]:
        for query in group["queries"]:
            try:
                root = fetch(query)
            except Exception as e:
                print("실패:", query, e)
                continue
            for node in root.iter("item"):
                title = (node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                src_el = node.find("source")
                source = (src_el.text if src_el is not None else "").strip()
                if source and title.endswith(" - " + source):
                    title = title[: -len(source) - 3].strip()
                try:
                    pub = parsedate_to_datetime(node.findtext("pubDate")).astimezone(KST)
                except Exception:
                    pub = now
                iid = hashlib.sha1((title + source).encode("utf-8")).hexdigest()[:16]
                if iid in items:
                    it = items[iid]
                else:
                    it = {"id": iid, "title": title, "source": source, "link": link,
                          "published": pub.isoformat(), "first_seen": now.isoformat(),
                          "groups": [], "keywords": []}
                    items[iid] = it
                if group["name"] not in it["groups"]:
                    it["groups"].append(group["name"])
                kw = query.replace('"', "")
                if kw not in it["keywords"]:
                    it["keywords"].append(kw)
            time.sleep(1)

    cutoff = now - timedelta(days=KEEP_DAYS)
    kept = [i for i in items.values() if datetime.fromisoformat(i["published"]) >= cutoff]
    kept.sort(key=lambda i: i["published"], reverse=True)
    json.dump({"updated": now.isoformat(), "items": kept},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"총 {len(kept)}건 저장")

main()
