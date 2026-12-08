#!/usr/bin/env python3
"""
Unduh pesan outage unit generasi (ENTSO-E 15.1.A/B) lewat RESTful API Transparency Platform.

Kegunaan: cadangan untuk memperbarui data di luar File Library (mis. negara tambahan atau
periode terbaru) dan untuk memeriksa riwayat satu peristiwa. Untuk naskah saat ini data
File Library sudah lengkap.

Cara pakai:
  pip install requests pandas
  python entsoe_api_outages.py --test                                # cek token saja (NL, 7 hari)
  python entsoe_api_outages.py --zone NL --start 2025-12-01 --end 2026-01-01
  python entsoe_api_outages.py --zone PL --start 2025-01-01 --end 2025-02-01 --type forced
  python entsoe_api_outages.py --zone DE --start 2025-01-01 --end 2025-01-08 --unit 11WD8GOLD1H---AL

Token dibuat di "My Account Settings" Transparency Platform. Token diketik saat diminta
(tidak tampil) atau dibaca dari variabel lingkungan ENTSOE_TOKEN; token TIDAK disimpan.
Jangan pernah menempelkan token di chat atau email.

Hasil: folder entsoe_api/  ->  XML mentah (raw_*.zip/xml) dan tabel outages_<zona>_<awal>_<akhir>.csv
Catatan: skrip ini belum diuji ke server ENTSO-E (memerlukan token Bapak). Jika muncul galat,
kirim pesan galatnya (tanpa token) ke percakapan.
"""
import argparse, getpass, io, os, sys, time, zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

try:
    import requests
    import pandas as pd
except ImportError:
    sys.exit("Paket belum terpasang. Jalankan dulu:  pip install requests pandas")

API = "https://web-api.tp.entsoe.eu/api"
WAIT = 0.3                      # detik antar-permintaan (batas resmi sekitar 400 permintaan/menit)
OUT = "entsoe_api"

# Kode EIC zona penawaran (bidding zone). Italia terdiri atas beberapa zona.
ZONES = {
    "DE": ["10Y1001A1001A82H"],                       # DE-LU
    "NL": ["10YNL----------L"],
    "PL": ["10YPL-AREA-----S"],
    "IT": ["10Y1001A1001A73I", "10Y1001A1001A70O", "10Y1001A1001A71M",
           "10Y1001A1001A788", "10Y1001A1001A75E", "10Y1001A1001A74G", "10Y1001C--00096J"],
}
BUSINESS = {"planned": "A53", "forced": "A54"}
STATUS = {"A05": "Active", "A09": "Cancelled", "A13": "Withdrawn"}


def local(tag):
    return tag.rsplit("}", 1)[-1]


def find(el, path):
    """Cari anak berdasarkan nama lokal (abaikan namespace); path dipisah '/'."""
    cur = [el]
    for name in path.split("/"):
        cur = [c for p in cur for c in p if local(c.tag) == name]
        if not cur:
            return None
    return cur[0]


def text(el, path, default=""):
    x = find(el, path)
    return x.text.strip() if x is not None and x.text else default


def psr(ts, field):
    """Data unit generasi: tag bisa berbentuk datar (...pSRType.powerSystemResources.mRID) atau bersarang."""
    return (text(ts, f"production_RegisteredResource.pSRType.powerSystemResources.{field}")
            or text(ts, f"production_RegisteredResource.pSRType/powerSystemResources/{field}"))


def step(res):
    """Durasi resolusi ISO 8601 (PT1M, PT15M, PT60M, P1D) dalam menit."""
    import re
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?", res or "")
    if not m:
        return None
    d, h, mi = (int(x) if x else 0 for x in m.groups())
    return d * 1440 + h * 60 + mi


def parse_doc(xml_bytes):
    root = ET.fromstring(xml_bytes)
    if local(root.tag).startswith("Acknowledgement"):
        return None, text(root, "Reason/text")
    rows = []
    doc = dict(mRID=text(root, "mRID"), revisionNumber=text(root, "revisionNumber"),
               createdDateTime=text(root, "createdDateTime"),
               docStatus=STATUS.get(text(root, "docStatus/value"), "Active"))
    for ts in [c for c in root if local(c.tag) == "TimeSeries"]:
        base = dict(doc,
                    businessType=text(ts, "businessType"),
                    production_unit=text(ts, "production_RegisteredResource.mRID"),
                    production_name=text(ts, "production_RegisteredResource.name"),
                    generation_unit=psr(ts, "mRID"),
                    generation_name=psr(ts, "name"),
                    nominalP=psr(ts, "nominalP"))
        for per in [c for c in ts if local(c.tag) == "Available_Period"]:
            start = text(per, "timeInterval/start")
            res = text(per, "resolution")
            mins = step(res)
            t0 = datetime.fromisoformat(start.replace("Z", "+00:00")) if start else None
            for pt in [c for c in per if local(c.tag) == "Point"]:
                pos = text(pt, "position")
                pstart = (t0 + timedelta(minutes=mins * (int(pos) - 1))).strftime("%Y-%m-%dT%H:%MZ") \
                    if (t0 and mins and pos.isdigit()) else ""
                # kurva blok: kapasitas tersedia berlaku dari pointStart sampai titik berikutnya / periodEnd
                rows.append(dict(base, periodStart=start, periodEnd=text(per, "timeInterval/end"),
                                 resolution=res, position=pos, pointStart=pstart, quantity=text(pt, "quantity")))
    return rows, None


def get(params, token):
    p = dict(params, securityToken=token)
    for attempt in range(5):
        time.sleep(WAIT)
        try:
            r = requests.get(API, params=p, timeout=300)
        except requests.RequestException as e:
            print(f"   koneksi bermasalah ({e}); coba lagi dalam 30 detik"); time.sleep(30); continue
        if r.status_code == 200:
            return r.content
        if r.status_code == 401:
            sys.exit("Token ditolak (HTTP 401). Periksa token di My Account Settings.")
        if r.status_code == 429:
            print("   batas permintaan tercapai; menunggu 70 detik"); time.sleep(70); continue
        if r.status_code == 400:            # biasanya Acknowledgement berisi alasan
            return r.content
        if r.status_code >= 500:
            print(f"   server error {r.status_code}; coba lagi dalam 60 detik"); time.sleep(60); continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    raise RuntimeError("gagal setelah beberapa percobaan")


def unpack(blob):
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            return [z.read(n) for n in z.namelist() if n.lower().endswith(".xml")]
    return [blob]


def fmt(d):
    return d.strftime("%Y%m%d%H%M")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zone", choices=list(ZONES), default="NL")
    ap.add_argument("--start", help="YYYY-MM-DD (UTC)")
    ap.add_argument("--end", help="YYYY-MM-DD (UTC), tidak termasuk")
    ap.add_argument("--type", choices=["all", "planned", "forced"], default="all")
    ap.add_argument("--unit", help="kode EIC unit (opsional)")
    ap.add_argument("--test", action="store_true", help="cek token: NL, 7 hari terakhir")
    a = ap.parse_args()

    token = os.environ.get("ENTSOE_TOKEN") or getpass.getpass("Token API (tidak tampil saat diketik): ").strip()
    if a.test:
        end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        start, a.zone = end - timedelta(days=7), "NL"
    else:
        if not (a.start and a.end):
            sys.exit("Isi --start dan --end, atau pakai --test.")
        start = datetime.fromisoformat(a.start).replace(tzinfo=timezone.utc)
        end = datetime.fromisoformat(a.end).replace(tzinfo=timezone.utc)

    os.makedirs(OUT, exist_ok=True)
    rows, ndocs = [], 0
    for zone in ZONES[a.zone]:
        for bt in ([BUSINESS[a.type]] if a.type != "all" else list(BUSINESS.values())):
            offset = 0
            while True:
                params = {"documentType": "A80", "businessType": bt, "biddingZone_Domain": zone,
                          "periodStart": fmt(start), "periodEnd": fmt(end), "offset": offset}
                if a.unit:
                    params["registeredResource"] = a.unit
                blob = get(params, token)
                docs = unpack(blob)
                got = 0
                for x in docs:
                    r, reason = parse_doc(x)
                    if r is None:
                        if offset == 0:
                            print(f"   [{zone} {bt}] {reason or 'tidak ada data'}")
                        break
                    rows += r; got += 1
                ndocs += got
                if got:
                    raw = os.path.join(OUT, f"raw_{a.zone}_{zone}_{bt}_{fmt(start)}_{offset}.{'zip' if blob[:2]==b'PK' else 'xml'}")
                    open(raw, "wb").write(blob)
                    print(f"   [{zone} {bt}] offset {offset}: {got} dokumen")
                if got < 200:            # API mengembalikan paling banyak 200 dokumen per permintaan
                    break
                offset += 200
                if offset > 4800:
                    print("   batas offset tercapai; perpendek periode (--start/--end)"); break

    if a.test:
        print(f"\nToken berfungsi. {ndocs} dokumen outage NL dalam 7 hari terakhir.")
    path = os.path.join(OUT, f"outages_{a.zone}_{start:%Y%m%d}_{end:%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(path, index=False)
    print(f"Selesai: {ndocs} dokumen, {len(rows)} baris -> {path}")


if __name__ == "__main__":
    main()
