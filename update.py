import json, time, datetime as dt, urllib.request, urllib.parse, xml.etree.ElementTree as ET

def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(r, timeout=30).read()

YEAR_AGO = (dt.date.today() - dt.timedelta(days=365)).isoformat()

def num(x):
    return float(str(x).replace(",", ""))

def tgju(slug):  # [تاریخ، باز، بیشترین، کمترین، بسته] ریال -> تومان
    rows = json.loads(get(f"https://api.tgju.org/v1/market/indicator/summary-table-data/{slug}?lang=fa"))["data"]
    h = [[r[6].replace("/", "-"), num(r[0])/10, num(r[2])/10, num(r[1])/10, num(r[3])/10] for r in rows]
    return sorted(p for p in h if p[0] >= YEAR_AGO)

def yahoo(sym):
    j = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d"))["chart"]["result"][0]
    q = j["indicators"]["quote"][0]
    return [[dt.date.fromtimestamp(t).isoformat()] + [round(v, 2) for v in r]
            for t, *r in zip(j["timestamp"], q["open"], q["high"], q["low"], q["close"]) if all(r)]

def wallex():
    now = int(time.time())
    j = json.loads(get(f"https://api.wallex.ir/v1/udf/history?symbol=USDTTMN&resolution=1D&from={now-365*86400}&to={now}"))
    return [[dt.date.fromtimestamp(int(t)).isoformat(), num(o), num(h), num(l), num(c)]
            for t, o, h, l, c in zip(j["t"], j["o"], j["h"], j["l"], j["c"])]

def nobitex():
    j = json.loads(get("https://apiv2.nobitex.ir/market/stats?srcCurrency=usdt&dstCurrency=rls"))
    return num(j["stats"]["usdt-rls"]["latest"]) / 10

def usdt():
    try: return tgju("crypto-tether-irr"), "tgju"
    except Exception: return wallex(), "والکس"

def silver_toman():
    usd = {r[0]: r[4] for r in tgju("price_dollar_rl")}; last = None; out = []
    for day, *prices in yahoo("SI=F"):
        last = usd.get(day, last)
        if last: out.append([day] + [round(p / 31.1035 * 0.999 * last) for p in prices])
    return out

SOURCES = {
    "usd": lambda: tgju("price_dollar_rl"), "gold18": lambda: tgju("geram18"),
    "silver_ir": silver_toman,
    "brent": lambda: yahoo("BZ=F"), "gold": lambda: yahoo("GC=F"), "silver": lambda: yahoo("SI=F"),
}

data = json.loads(open("data.js", encoding="utf-8").read().split("=", 1)[1].rstrip().rstrip(";"))
ok = 0
for item in data["items"]:
    try:
        if item["id"] == "usdt":
            h, item["auto_source"] = usdt()
            item["others"] = {}
            for name, fn in (("والکس", lambda: wallex()[-1][4]), ("نوبیتکس", nobitex)):
                try: item["others"][name] = fn()
                except Exception as e: print("خطا:", name, e)
        else:
            h = SOURCES[item["id"]]()
        price = h[-1][4]
        item["prev"], item["prev_time"] = item["price"], data["updated"]
        item.update(history=h, price=price, source=item["auto_source"], stale=False); ok += 1
    except Exception as e:
        item["stale"] = True
        print("خطا:", item["id"], e)

try:
    q = urllib.parse.quote("قیمت دلار طلا when:1d")
    root = ET.fromstring(get(f"https://news.google.com/rss/search?q={q}&hl=fa&gl=IR&ceid=IR:fa"))
    news = [{"title": i.findtext("title"), "link": i.findtext("link")} for i in root.iter("item")][:10]
    if news: data["news"] = news
except Exception as e:
    print("خطای خبر:", e)

if not ok: raise SystemExit("هیچ قیمتی دریافت نشد")
data["updated"] = dt.datetime.now(dt.timezone.utc).isoformat()
open("data.js", "w", encoding="utf-8").write("window.DATA=" + json.dumps(data, ensure_ascii=False) + ";")
