"""Electronic Source Thailand (ES) lookup by exact MPN: dated listing evidence for the BOM (ES-only rule).

Usage:  py tools/es_lookup.py MPN [MPN ...] [--out bom/es_lookup_<date>.json]

An exact-MPN search on es.co.th returns the product detail page directly; this tool fetches
https://www.es.co.th/tabs.asp?keyword=<MPN>, and, if it is a detail page whose "Product P/N" equals the MPN,
records ES P/N, manufacturer, description, stock (real time), the first price break and package/specs.
Anything else is reported as NOT FOUND (exact) so a human can check the category listing. Read-only GETs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def text_of(raw: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "|", t))
    return re.sub(r"\s*\|[\s|]*", " | ", t)


def field(t: str, label: str, n: int = 1):
    m = re.search(re.escape(label) + r" \| (.*?) \|", t)
    return m.group(1).strip() if m else None


def lookup(mpn: str) -> dict:
    url = "https://www.es.co.th/tabs.asp?keyword=" + urllib.parse.quote(mpn)
    out = {"query": mpn, "url": url, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    try:
        t = text_of(fetch(url))
    except Exception as e:  # network error is not "not found"
        out["status"] = f"ERROR {e!r}"
        return out
    pn = field(t, "Product P/N:")
    if not pn or pn.replace(" ", "").upper() != mpn.replace(" ", "").upper():
        out["status"] = "NOT FOUND (exact MPN)"
        return out
    es = field(t, "ES P/N:")
    stock = re.search(r"จำนวนที่มีในสต็อก \| ([\d,]+)", t)
    price = re.search(r"Unit Price THB \| ([\d,]+)(?: - [\d,]+| up)? \| ([\d.]+)", t)
    head = re.search(r"Ferrite Beads.*?\| (.*?) \| Product P/N:|\| > \| [^|]+ \| ([^|]+) \| Product P/N:", t)
    spec = re.search(r"Product Specification \| (.*?) \| (?:Documents|Related|$)", t)
    out.update({
        "status": "VERIFIED-LISTED" if stock and int(stock.group(1).replace(",", "")) > 0 else "LISTED-OUT-OF-STOCK",
        "es_pn": es, "detail_url": "https://www.es.co.th/detail.asp?Prod=" + (es or "").replace("-", ""),
        "manufacturer": field(t, "Manufacturer:"),
        "description": (head.group(1) or head.group(2)).strip() if head else None,
        "stock": int(stock.group(1).replace(",", "")) if stock else None,
        "price_first_break_thb": float(price.group(2)) if price else None,
        "first_break_qty": price.group(1) if price else None,
        "package": field(t, "Package/Case"),
        "specification": spec.group(1)[:400] if spec else None,
    })
    return out


def listing(keyword: str, catc: str) -> list:
    """Category listing (af.asp) filtered by keyword: rows of ES P/N, MPN, stock, first-break price, text."""
    url = ("https://www.es.co.th/af.asp?keyword=" + urllib.parse.quote(keyword) + "&catc=" + catc + "&mfrc=")
    t = text_of(fetch(url))
    rows = []
    for m in re.finditer(r"(\d{4}-\d{4}-\d) \| ([^|]+?) \| ([\d,]+) \| ([\d.]+) \|(.{0,260})", t):
        rows.append({"es_pn": m.group(1), "mpn": m.group(2).strip(), "stock": int(m.group(3).replace(",", "")),
                     "price_thb": float(m.group(4)), "text": re.sub(r" \| ", " ", m.group(5)).strip(),
                     "url": url, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mpn", nargs="*")
    ap.add_argument("--list", nargs=2, metavar=("KEYWORD", "CATC"), help="category listing filtered by keyword")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.list:
        for r in listing(*a.list):
            print(f"{r['es_pn']}  {r['mpn']:28s} stock {r['stock']:7d}  {r['price_thb']:6.2f}  {r['text'][:150]}")
        return 0
    res = []
    for m in a.mpn:
        r = lookup(m)
        res.append(r)
        print(f"{m:28s} {r['status']:24s} {r.get('es_pn') or '':12s} stock {r.get('stock')}  "
              f"{r.get('price_first_break_thb')} THB ({r.get('first_break_qty')})  {r.get('package') or ''}")
        time.sleep(1.0)   # be polite to the server
    if a.out:
        old = json.loads(a.out.read_text(encoding="utf-8")) if a.out.exists() else []
        a.out.write_text(json.dumps(old + res, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
