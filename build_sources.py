# -*- coding: utf-8 -*-
"""LibreTV 源列表自动构建器（GitHub Actions 版）
--------------------------------------------
① 读 candidates.txt 的候选点播接口，逐个实测「真的能搜到片」
② 拉 iptv-org 直播列表，生成 live.m3u
③ 合成 sources.json（LibreTV-SourceList 格式：点播源 + 直播源）
输出：sources.json、live.m3u、report.txt
"""
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.abspath(__file__))
CAND = os.path.join(ROOT, "candidates.txt")
OUT_JSON = os.path.join(ROOT, "sources.json")
OUT_M3U = os.path.join(ROOT, "live.m3u")
OUT_REPORT = os.path.join(ROOT, "report.txt")

TIMEOUT = 12
WORKERS = 16
KEYWORD = "测试"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

LIVE_SOURCES = [
    ("IPTV-org 中国大陆", "https://iptv-org.github.io/iptv/countries/cn.m3u"),
    ("IPTV-org 中国香港", "https://iptv-org.github.io/iptv/countries/hk.m3u"),
    ("IPTV-org 中国台湾", "https://iptv-org.github.io/iptv/countries/tw.m3u"),
]

# 明显不适合入库的词（源站名/片名命中即跳过）
ADULT_WORDS = ["av", "成人", "成人片", "情色", "色情", "福利"]


def load_candidates():
    if not os.path.exists(CAND):
        return []
    items = []
    for line in open(CAND, encoding="utf-8"):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "|" in s:
            name, url = s.split("|", 1)
            name, url = name.strip(), url.strip()
        else:
            url = s
            name = urlparse(url).netloc or url
        items.append((name, url))
    return items


def get_json(url):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json,*/*"})
    with urlopen(req, timeout=TIMEOUT) as r:
        raw = r.read(2 * 1024 * 1024)
    text = raw.decode("utf-8", "ignore").strip()
    text = re.sub(r"^\ufeff", "", text)
    if not text.startswith("{"):
        i, j = text.find("{"), text.rfind("}")
        if i >= 0 and j > i:
            text = text[i:j + 1]
    return json.loads(text)


def normalize(api):
    base = api.rstrip("/")
    if "/provide/vod" not in base:
        base = base + "/api.php/provide/vod"
    return base


def probe(item):
    name, api = item
    base = normalize(api)
    try:
        data = get_json(base + "/?ac=videolist&wd=" + quote(KEYWORD) + "&pg=1")
    except Exception as e:
        return (name, base, "DEAD", 0, type(e).__name__)
    vids = data.get("list") or data.get("data") or []
    if not isinstance(vids, list):
        vids = []
    if not vids:
        return (name, base, "NOSRCH", 0, str(data.get("msg") or "")[:40])
    title = str(vids[0].get("vod_name") or "")
    low = (name + title).lower()
    if any(w in low for w in ADULT_WORDS):
        return (name, base, "ADULT", len(vids), title)
    return (name, base, "OK", len(vids), title)


def fetch_live():
    if not os.path.exists(OUT_M3U):
        open(OUT_M3U, "w", encoding="utf-8").write("#EXTM3U\n")
    lines, seen = ["#EXTM3U"], set()
    for name, url in LIVE_SOURCES:
        try:
            req = Request(url, headers={"User-Agent": UA})
            with urlopen(req, timeout=30) as r:
                text = r.read().decode("utf-8", "ignore")
        except Exception as e:
            print("直播列表拉取失败:", name, e, file=sys.stderr)
            continue
        extinf = ""
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#EXTINF"):
                extinf = line
            elif line and not line.startswith("#") and extinf:
                if line in seen:
                    extinf = ""
                    continue
                seen.add(line)
                lines.append(extinf)
                lines.append(line)
                extinf = ""
    lines.append("")
    open(OUT_M3U, "w", encoding="utf-8").write("\n".join(lines))
    return len(seen)


def main():
    cands = load_candidates()
    rows = []
    if cands:
        print("候选 %d 个，并发 %d" % (len(cands), WORKERS))
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            futs = [ex.submit(probe, c) for c in cands]
            for f in as_completed(futs):
                rows.append(f.result())

    ok = [{"name": n, "url": u} for n, u, st, hits, note in rows if st == "OK"]
    live_count = fetch_live()

    payload = {
        "name": "我的 LibreTV 源列表",
        "sources": ok,
        "liveSources": [{"name": n, "url": u} for n, u in LIVE_SOURCES],
    }
    json.dump(payload, open(OUT_JSON, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    report = ["点播源候选: %d  可用: %d" % (len(rows), len(ok)),
              "直播频道: %d" % live_count, ""]
    for n, u, st, hits, note in sorted(rows, key=lambda r: (r[2] != "OK", r[0])):
        report.append("%-7s %-16s 命中%-3d %s" % (st, n[:16], hits, note))
    open(OUT_REPORT, "w", encoding="utf-8").write("\n".join(report))
    print("\n".join(report[:6]))


if __name__ == "__main__":
    main()
