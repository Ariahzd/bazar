import json, datetime as dt, urllib.request, urllib.parse, xml.etree.ElementTree as ET

def get(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(r, timeout=30).read()

YEAR_AGO = (dt.date.today() - dt.timedelta(days=365)).isoformat()

def tgju(slug):  # ریال -> تومان
    rows = json.loads(get(f"https://api.tgju.org/v1/market/indicator/summary-table-data/{slug}?lang=fa"))["data"]
    h = [[r[6].replace("/", "-"), float(str(r[3]).replace(",", "")) / 10] for r in rows]
    return sorted(p for p in h if p[0] >= YEAR_AGO)

def yahoo(sym):
    j = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1y&interval=1d"))["chart"]["result"][0]
    close = j["indicators"]["quote"][0]["close"]
    return [[dt.date.fromtimestamp(t).isoformat(), round(c, 2)] for t, c in zip(j["timestamp"], close) if c]

def silver_toman():  # محاسباتی: نقره جهانی × دلار آزاد
    usd = dict(tgju("price_dollar_rl")); last = None; out = []
    for day, price in yahoo("SI=F"):
        last = usd.get(day, last)
        if last: out.append([day, round(price / 31.1035 * 0.999 * last)])
    return out

SOURCES = {
    "usd": lambda: tgju("price_dollar_rl"), "gold18": lambda: tgju("geram18"),
    "usdt": lambda: tgju("crypto-tether-irr"), "silver_ir": silver_toman,
    "brent": lambda: yahoo("BZ=F"), "gold": lambda: yahoo("GC=F"), "silver": lambda: yahoo("SI=F"),
}

data = json.loads(open("data.js", encoding="utf-8").read().split("=", 1)[1].rstrip().rstrip(";"))
ok = 0
for item in data["items"]:
    try:
        h = SOURCES[item["id"]]()
        item["history"], item["price"] = h, h[-1][1]
        item["source"] = item["auto_source"]; ok += 1
    except Exception as e:
        print("خطا:", item["id"], e)  # داده قبلی حفظ می‌شود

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
