#!/usr/bin/env python3
"""
Unduh data pasar ENTSO-E lewat RESTful API untuk DE, NL, PL, IT (2015-2025):
  - harga day-ahead            (documentType A44, per zona penawaran)
  - perkiraan beban day-ahead  (A65, processType A01)
  - perkiraan angin & surya DA (A69, processType A01)

Cara pakai (di folder yang sama dengan skrip lain):
  python entsoe_api_market.py                  # semua negara, 2015-2025
  python entsoe_api_market.py --countries PL --start 2022 --end 2023   # uji kecil
  python entsoe_api_market.py --countries ES,GR                         # Spanyol dan Yunani

Token diketik saat diminta (tidak tampil) atau dibaca dari variabel ENTSOE_TOKEN; tidak disimpan.
Hasil: entsoe_market/market_<NEGARA>.csv.gz  dengan kolom: country, series, zone, time_utc, value
Bisa dihentikan dan dijalankan ulang: potongan yang sudah selesai dicatat di entsoe_market/_selesai.txt
"""
import argparse, getpass, gzip, io, os, sys, time, zipfile, re, csv
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

try:
    import requests
except ImportError:
    sys.exit("Paket belum terpasang. Jalankan dulu:  pip install requests")

API = "https://web-api.tp.entsoe.eu/api"
WAIT = 0.3
OUT = "entsoe_market"

# Zona harga: Jerman berganti zona pada 1 Okt 2018 (DE-AT-LU -> DE-LU). Italia memakai zona Utara.
PRICE_ZONES = {
    "DE": [("10Y1001A1001A63L", "2015-01-01", "2018-10-01"), ("10Y1001A1001A82H", "2018-10-01", "2100-01-01")],
    "NL": [("10YNL----------L", "2015-01-01", "2100-01-01")],
    "PL": [("10YPL-AREA-----S", "2015-01-01", "2100-01-01")],
    "IT": [("10Y1001A1001A73I", "2015-01-01", "2100-01-01")],
    "ES": [("10YES-REE------0", "2015-01-01", "2100-01-01")],
    "GR": [("10YGR-HTSO-----Y", "2015-01-01", "2100-01-01")],
}
# Domain negara untuk beban dan perkiraan angin/surya
COUNTRY_DOMAIN = {"DE": "10Y1001A1001A83F", "NL": "10YNL----------L", "PL": "10YPL-AREA-----S", "IT": "10YIT-GRTN-----B", "ES": "10YES-REE------0", "GR": "10YGR-HTSO-----Y"}
PSR = {"B16": "solar_da", "B18": "wind_offshore_da", "B19": "wind_onshore_da"}


def local(tag):
    return tag.rsplit("}", 1)[-1]


def kids(el, name):
    return [c for c in el if local(c.tag) == name]


def first(el, path):
    cur = [el]
    for n in path.split("/"):
        cur = [c for p in cur for c in kids(p, n)]
        if not cur:
            return None
    return cur[0]


def txt(el, path):
    x = first(el, path)
    return x.text.strip() if x is not None and x.text else ""


def minutes(res):
    m = re.fullmatch(r"PT(\d+)M", res or "")
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"PT(\d+)H", res or "")
    return int(m.group(1)) * 60 if m else None


def parse(xml_bytes, value_tag):
    """Kembalikan (rows, reason). rows = list of (time_utc_iso, value, psrType). Mengisi celah kurva A03."""
    root = ET.fromstring(xml_bytes)
    if local(root.tag).startswith("Acknowledgement"):
        return None, txt(root, "Reason/text")
    rows = []
    for ts in kids(root, "TimeSeries"):
        psr = txt(ts, "MktPSRType/psrType")
        for per in kids(ts, "Period"):
            start = datetime.fromisoformat(txt(per, "timeInterval/start").replace("Z", "+00:00"))
            end = datetime.fromisoformat(txt(per, "timeInterval/end").replace("Z", "+00:00"))
            step = minutes(txt(per, "resolution"))
            if not step:
                continue
            n = int((end - start).total_seconds() // 60 // step)
            vals = {}
            for pt in kids(per, "Point"):
                vals[int(txt(pt, "position"))] = txt(pt, value_tag)
            last = None
            for pos in range(1, n + 1):           # kurva A03: posisi yang hilang = nilai sebelumnya
                v = vals.get(pos, last)
                last = v
                if v is None:
                    continue
                t = start + timedelta(minutes=step * (pos - 1))
                rows.append((t.strftime("%Y-%m-%dT%H:%MZ"), v, psr))
    return rows, None


def get(params, token):
    p = dict(params, securityToken=token)
    for _ in range(6):
        time.sleep(WAIT)
        try:
            r = requests.get(API, params=p, timeout=300)
        except requests.RequestException as e:
            print(f"   koneksi bermasalah ({e}); coba lagi 30 detik"); time.sleep(30); continue
        if r.status_code in (200, 400):
            return r.content
        if r.status_code == 401:
            sys.exit("Token ditolak (HTTP 401).")
        if r.status_code == 429:
            print("   batas permintaan; tunggu 70 detik"); time.sleep(70); continue
        if r.status_code >= 500:
            print(f"   server error {r.status_code}; tunggu 60 detik"); time.sleep(60); continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    raise RuntimeError("gagal setelah beberapa percobaan")


def unpack(blob):
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            return [z.read(n) for n in z.namelist() if n.lower().endswith(".xml")]
    return [blob]


def fmt(d):
    return d.strftime("%Y%m%d%H%M")


def jobs(country, y0, y1):
    """Daftar (series, zone, params, value_tag, start, end) per tahun."""
    for y in range(y0, y1 + 1):
        a, b = datetime(y, 1, 1, tzinfo=timezone.utc), datetime(y + 1, 1, 1, tzinfo=timezone.utc)
        for zone, z0, z1 in PRICE_ZONES[country]:
            s = max(a, datetime.fromisoformat(z0).replace(tzinfo=timezone.utc))
            e = min(b, datetime.fromisoformat(z1).replace(tzinfo=timezone.utc))
            if s < e:
                yield ("price_da", zone, {"documentType": "A44", "in_Domain": zone, "out_Domain": zone}, "price.amount", s, e)
        d = COUNTRY_DOMAIN[country]
        yield ("load_da", d, {"documentType": "A65", "processType": "A01", "outBiddingZone_Domain": d}, "quantity", a, b)
        yield ("res_da", d, {"documentType": "A69", "processType": "A01", "in_Domain": d}, "quantity", a, b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--countries", default="DE,NL,PL,IT")
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2025)
    a = ap.parse_args()
    token = os.environ.get("ENTSOE_TOKEN") or getpass.getpass("Token API (tidak tampil saat diketik): ").strip()
    os.makedirs(OUT, exist_ok=True)
    done_path = os.path.join(OUT, "_selesai.txt")
    done = set(open(done_path).read().split()) if os.path.exists(done_path) else set()

    for c in [x.strip().upper() for x in a.countries.split(",")]:
        path = os.path.join(OUT, f"market_{c}.csv.gz")
        new = not os.path.exists(path)
        with gzip.open(path, "at", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["country", "series", "zone", "time_utc", "value"])
            for series, zone, params, vtag, s, e in jobs(c, a.start, a.end):
                key = f"{c}|{series}|{zone}|{s:%Y%m%d}"
                if key in done:
                    continue
                n = 0
                # pecah per kuartal agar tidak melebihi batas ukuran respons
                q0 = s
                while q0 < e:
                    q1 = min(e, (q0.replace(day=1) + timedelta(days=95)).replace(day=1))
                    blob = get(dict(params, periodStart=fmt(q0), periodEnd=fmt(q1)), token)
                    for x in unpack(blob):
                        rows, reason = parse(x, vtag)
                        if rows is None:
                            print(f"   [{c} {series} {q0:%Y-%m}] {reason or 'tidak ada data'}")
                            continue
                        for t, v, psr in rows:
                            name = PSR.get(psr, series) if series == "res_da" else series
                            if series == "res_da" and psr not in PSR:
                                continue
                            w.writerow([c, name, zone, t, v]); n += 1
                    q0 = q1
                print(f"[{c}] {series:9s} {s:%Y}: {n} baris")
                with open(done_path, "a") as d:
                    d.write(key + "\n")
                done.add(key)
    print(f"\nSelesai. Unggah file {OUT}/market_*.csv.gz ke percakapan.")


if __name__ == "__main__":
    main()
