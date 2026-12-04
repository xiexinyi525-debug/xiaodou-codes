#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小豆邀请码爬虫：抓取最近 1 小时内的公开帖子，提取 6 位邀请码。
仅用 Python 标准库。输出 data/codes.json 供前端双源合流。

来源（尽力而为，逐源容错）：
  - v2ex    : sov2ex.com 搜索 API（带时间戳，最可靠）
  - bing    : 必应网页搜索聚合，限定最近1小时，site: 限定微博/小红书/贴吧/豆瓣/LINUX DO
  - tieba   : 百度贴吧搜索（常有安全验证，失败则跳过）
  - weibo   : 微博 m 站搜索 API（需登录概率大，失败则跳过）
  - manual  : crawler/manual.json 人工核对快照（学 xiaodou-codes 快照做法）
"""
import base64
import gzip
import html as htmllib
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

HOUR_MS = 60 * 60 * 1000
NOW = int(time.time() * 1000)
TZ_CN = 8 * 3600  # +08:00

UA_MOBILE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
             "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1")
UA_DESKTOP = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

CTX = ssl.create_default_context()
# 部分国内站证书链较老，宽松一点（只抓公开页面，风险可控）
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

QUERIES = ["小豆邀请码", "小豆 邀请码"]
CODE_BLACKLIST = {
    "XIAODOU", "DOUBAO", "XIAODO", "DAOBAN", "QUANWEN", "HONGSHU",
    "XINLANG", "WEIBOO", "TIEBA1", "XIAOHONG", "GONGZHONG", "YAOQING",
}

# ---------------------------------------------------------------- utilities
def http_get(url, headers=None, timeout=12):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA_MOBILE,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept-Encoding": "gzip",
        **(headers or {}),
    })
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding", "").lower() == "gzip":
            raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
        return resp.geturl(), raw.decode("utf-8", "replace")


def strip_tags(s):
    s = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = htmllib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def to_ms(secs):
    return int(secs * 1000) if secs else None


def parse_ts(v):
    """sov2ex/manual 的时间：unix 秒或 ISO 字符串（按 UTC 处理）。"""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return to_ms(v)
    s = str(v)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})", s)
    if m:
        import calendar
        y, mo, d, hh, mm, ss = (int(x) for x in m.groups())
        try:
            return to_ms(calendar.timegm((y, mo, d, hh, mm, ss, 0, 0, 0)))
        except Exception:
            return None
    try:
        return to_ms(float(s))
    except ValueError:
        return None


# ---------------------------------------------------------------- code 提取
CODE_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z0-9]{6})(?![A-Za-z0-9])")
STRICT_RE = re.compile(r"(?:邀请码|兑换码|口令|码)[：:是\s]{0,3}([A-Za-z0-9]{6})(?![A-Za-z0-9])")


def extract_codes(text):
    """从正文提取 6 位邀请码：默认要求字母+数字混合；紧跟“邀请码/兑换码/口令”后的放宽。"""
    out, seen = [], set()
    text = text.upper()
    for m in STRICT_RE.finditer(text):
        c = m.group(1)
        if c not in CODE_BLACKLIST and c not in seen:
            seen.add(c)
            out.append(c)
    for m in CODE_RE.finditer(text):
        c = m.group(1)
        if c in seen or c in CODE_BLACKLIST:
            continue
        if re.search(r"[A-Z]", c) and re.search(r"\d", c):  # 字母数字混合
            seen.add(c)
            out.append(c)
    return out


def post_mentions_xiaodou(text):
    return bool(re.search(r"小豆|xiaodou|豆豆", text, re.I))


# ---------------------------------------------------------------- 来源实现
def fetch_v2ex():
    """sov2ex API：带 created 时间戳。"""
    items = []
    for q in QUERIES[:1]:
        url = ("https://www.sov2ex.com/api/search?q=" + urllib.parse.quote(q) + "&size=50")
        _, body = http_get(url, headers={"User-Agent": UA_DESKTOP})
        data = json.loads(body)
        for hit in data.get("hits", []):
            if not isinstance(hit, dict) or not isinstance(hit.get("_source"), dict):
                continue
            src = hit["_source"]
            text = (str(src.get("title", "")) + " " + str(src.get("content", "")))
            if not post_mentions_xiaodou(text):
                continue
            at = parse_ts(src.get("created"))
            mem = src.get("member")
            who = mem.get("username", "") if isinstance(mem, dict) else str(mem or "")
            for c in extract_codes(text):
                items.append({
                    "c": c, "at": at, "rv": NOW,
                    "x": "", "who": who[:30],
                    "src": "v2ex", "su": "https://www.v2ex.com/t/" + str(hit.get("_id", "")),
                })
    return items


BING_TARGETS = [
    ("weibo",   "site:weibo.com 小豆邀请码"),
    ("xhs",     "site:xiaohongshu.com 小豆邀请码"),
    ("tieba",   "site:tieba.baidu.com 小豆邀请码"),
    ("douban",  "site:douban.com 小豆邀请码"),
    ("linuxdo", "site:linux.do 小豆邀请码"),
    ("web",     "小豆邀请码 领取"),
]


def bing_decode_url(u):
    if "bing.com/ck/a" in u and "u=a1" in u:
        try:
            token = re.search(r"u=a1([\w-]+)", u).group(1)
            pad = "=" * (-len(token) % 4)
            return base64.urlsafe_b64decode(token + pad).decode("utf-8", "replace")
        except Exception:
            return u
    return u


def fetch_bing():
    """必应聚合，ex1:"ez5" = 最近 1 小时；无时间戳的按抓取时间算（窗口内保守）。"""
    items = []
    for src_name, q in BING_TARGETS:
        url = ("https://www.bing.com/search?q=" + urllib.parse.quote(q)
               + "&setmkt=zh-CN&count=20&filters=ex1%3A%22ez5%22")
        body = None
        for attempt in range(2):  # 必应对连续自动请求不稳定，重试一次
            try:
                _, body = http_get(url, headers={"User-Agent": UA_DESKTOP, "Referer": "https://www.bing.com/"})
                if "b_algo" in body:
                    break
            except Exception:
                body = None
            time.sleep(0.8 + attempt)
        if not body or "b_algo" not in body:
            continue
        found = 0
        for block in re.findall(r'<li class="b_algo[\s\S]*?</li>', body)[:20]:
            m_link = re.search(r'<a[^>]+href="([^"]+)"', block)
            m_cap = re.search(r'<div class="b_caption">([\s\S]*?)</div>', block)
            if not m_link:
                continue
            link = bing_decode_url(htmllib.unescape(m_link.group(1)))
            text = strip_tags(m_cap.group(1)) if m_cap else ""
            text += " " + strip_tags(block)
            if not post_mentions_xiaodou(text):
                continue
            for c in extract_codes(text):
                items.append({"c": c, "at": NOW, "rv": NOW, "x": "",
                              "who": "", "src": src_name, "su": link[:300]})
                found += 1
        if not found:
            continue
        time.sleep(0.6)
    return items


def parse_cn_relative(s):
    """解析“刚刚/45秒前/3分钟前/2小时前/今天 HH:MM”等中文相对时间 → epoch ms。"""
    now = NOW
    s = s.strip()
    if s == "刚刚":
        return now
    m = re.match(r"(\d+)\s*秒前", s)
    if m:
        return now - int(m.group(1)) * 1000
    m = re.match(r"(\d+)\s*分钟前", s)
    if m:
        return now - int(m.group(1)) * 60000
    m = re.match(r"(\d+)\s*小时前", s)
    if m:
        return now - int(m.group(1)) * 3600000
    m = re.search(r"今天\s*(\d{1,2}):(\d{2})", s)
    if m:
        local = time.gmtime(now / 1000 + TZ_CN)
        day0 = int((now / 1000 + TZ_CN) // 86400) * 86400
        return to_ms((day0 + int(m.group(1)) * 3600 + int(m.group(2)) * 60 - TZ_CN))
    return None


def fetch_tieba():
    items = []
    for q in QUERIES[:1]:
        url = ("https://tieba.baidu.com/f/search/res?ie=utf-8&qw=" + urllib.parse.quote(q))
        _, body = http_get(url, headers={"User-Agent": UA_DESKTOP})
        if "百度安全验证" in body or "captcha" in body.lower():
            raise RuntimeError("baidu captcha")
        for m in re.finditer(
                r'<a[^>]+class="bluelink[^"]*"[^>]+href="(/p/\d+)[^"]*"[\s\S]{0,2000}?'
                r'(?:(\d{1,2})\s*秒前|(\d{1,3})\s*分钟前|(\d{1,2})\s*小时前|刚刚)?',
                body):
            tid_url, sec, minute, hour = m.group(1), m.group(2), m.group(3), m.group(4)
            seg = body[max(0, m.start() - 400): m.start()]
            text = strip_tags(seg) + " " + strip_tags(body[m.start(): m.end() + 800])
            if not post_mentions_xiaodou(text):
                continue
            at = parse_cn_relative("刚刚" if sec else (minute and minute + "分钟前")
                                   or (hour and hour + "小时前") or "刚刚")
            for c in extract_codes(text):
                items.append({"c": c, "at": at, "rv": NOW, "x": "", "who": "",
                              "src": "tieba", "su": "https://tieba.baidu.com" + tid_url})
    return items


def fetch_weibo():
    items = []
    for q in QUERIES[:1]:
        cid = "100103type=1&q=" + q
        url = ("https://m.weibo.cn/api/container/getIndex?containerid="
               + urllib.parse.quote(cid, safe="") + "&page_type=searchall")
        _, body = http_get(url, headers={"Referer": "https://m.weibo.cn/", "X-Requested-With": "XMLHttpRequest"})
        if not body.strip().startswith("{"):
            raise RuntimeError("weibo not json (login wall)")
        data = json.loads(body)
        cards = data.get("data", {}).get("cards", [])
        for card in cards:
            group = card.get("card_group") or [card]
            for g in group:
                mb = g.get("mblog")
                if not mb:
                    continue
                text = strip_tags(mb.get("text", "")) + " " + strip_tags(mb.get("longText", {}).get("longTextContent", "") if isinstance(mb.get("longText"), dict) else "")
                if not post_mentions_xiaodou(text):
                    continue
                at = parse_cn_relative(str(mb.get("created_at", "")))
                if at is None:
                    at = parse_weibo_date(str(mb.get("created_at", "")))
                for c in extract_codes(text):
                    items.append({"c": c, "at": at, "rv": NOW, "x": "",
                                  "who": (mb.get("user") or {}).get("screen_name", "")[:30],
                                  "src": "weibo",
                                  "su": "https://weibo.com/%s/%s" % (mb.get("user", {}).get("id", ""), mb.get("bid", ""))})
    return items


WEIBO_DATE = re.compile(r"[A-Z][a-z]{2}\s+([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})\s+\+0800\s+(\d{4})")
MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
          "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}


def parse_weibo_date(s):
    m = WEIBO_DATE.search(s)
    if not m:
        return None
    mon, day, hh, mm, ss, year = m.groups()
    import calendar
    epoch = calendar.timegm((int(year), MONTHS[mon], int(day), int(hh), int(mm), int(ss), 0, 0, 0)) - TZ_CN
    return to_ms(epoch)


def fetch_manual():
    """人工快照：crawler/manual.json，[{c, at?, src, su?, who?, note?}]"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual.json")
    if not os.path.exists(path):
        return []
    with io.open(path, encoding="utf-8") as f:
        arr = json.load(f)
    items = []
    for it in arr:
        c = str(it.get("c", "")).upper()
        if not re.fullmatch(r"[A-Z0-9]{6}", c):
            continue
        src = str(it.get("src", "manual"))[:10]
        items.append({"c": c, "at": parse_ts(it.get("at")) or NOW, "rv": NOW, "x": "",
                      "who": str(it.get("who", ""))[:30], "src": src,
                      "su": str(it.get("su", ""))[:300]})
    return items


SOURCES = [
    ("v2ex", fetch_v2ex),
    ("bing", fetch_bing),
    ("tieba", fetch_tieba),
    ("weibo", fetch_weibo),
    ("manual", fetch_manual),
]

SRC_LABELS = {
    "v2ex": "V2EX", "bing-web": "网页", "web": "网页", "weibo": "微博",
    "xhs": "小红书", "tieba": "贴吧", "douban": "豆瓣", "linuxdo": "LINUX DO",
    "manual": "快照",
}


def run(only=None, quiet=False):
    stats, merged, seen = [], [], {}
    for name, fn in SOURCES:
        if only and name not in only:
            continue
        t0 = time.time()
        try:
            items = fn()
            for it in items:
                it["src"] = it.get("src") or name
                c = it["c"]
                if c not in seen or (it.get("at") or 0) > (seen[c].get("at") or 0):
                    seen[c] = it
            stats.append({"name": name, "ok": True, "count": len(items),
                          "ms": int((time.time() - t0) * 1000), "error": ""})
        except Exception as e:
            stats.append({"name": name, "ok": False, "count": 0,
                          "ms": int((time.time() - t0) * 1000), "error": str(e)[:120]})
    # 只保留 1 小时内的帖子
    for c, it in seen.items():
        eff = min(it.get("at") or NOW, it.get("rv") or NOW)
        it["eff"] = eff
        if NOW - eff < HOUR_MS:
            merged.append(it)
    merged.sort(key=lambda x: x["eff"])
    merged = merged[-200:]
    out = {"v": 1, "t": NOW, "sources": stats, "codes": merged}
    if not quiet:
        for s in stats:
            print("[%s] ok=%s count=%d %dms %s" % (s["name"], s["ok"], s["count"], s["ms"], s["error"]))
        print("fresh codes: %d" % len(merged))
    return out


def selftest():
    cases = [
        ("小豆邀请码：AB12CD 速领", ["AB12CD"]),
        ("小豆公测口令 K9M2XQ 大家冲", ["K9M2XQ"]),
        ("小豆码 abc123 试试", ["ABC123"]),
        ("小豆邀请码 XYZABC 纯字母紧跟关键词", ["XYZABC"]),
        ("小豆邀请码是 XIAODOU 这个单词不是码", []),
        ("小豆邀请码 CD34EF 已被领", ["CD34EF"]),
    ]
    gates = [
        ("小豆邀请码：AB12CD", True),
        ("xiaodou code AB12CD", True),
        ("无关内容 ABCD12 不要收", False),
    ]
    ok = True
    for text, expect in cases:
        got = extract_codes(text)
        if got != expect:
            ok = False
            print("FAIL %r -> %s (expect %s)" % (text, got, expect))
    for text, expect in gates:
        got = post_mentions_xiaodou(text)
        if got != expect:
            ok = False
            print("FAIL gate %r -> %s (expect %s)" % (text, got, expect))
    print("selftest", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = set(a.split("=", 1)[1].split(","))
    result = run(only=only)
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "codes.json")
    old = None
    if os.path.exists(out_path):
        try:
            with io.open(out_path, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = None
    changed = not old or [x["c"] for x in old.get("codes", [])] != [x["c"] for x in result["codes"]]
    with io.open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written %s (changed=%s)" % (out_path, changed))
