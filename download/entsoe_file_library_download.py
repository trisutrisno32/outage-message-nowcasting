#!/usr/bin/env python3
"""
Unduh data ENTSO-E Transparency Platform File Library (FMS) dan saring per negara.

Dataset (dicari otomatis di /TP_export/):
  - outages   : UnavailabilityOfProductionAndGenerationUnits_15.1.A_B_C_D  (semua versi pesan)
  - generation: ActualGenerationOutputPerGenerationUnit_16.1.A
  - installed : InstalledGenerationCapacityPerProductionUnit_14.1.B

Cara pakai (Windows / macOS / Linux):
  pip install requests pandas
  python entsoe_file_library_download.py
  (opsional) python entsoe_file_library_download.py --start 2015 --end 2025 --countries DE NL PL IT

Login memakai email dan kata sandi akun Transparency Platform Anda.
Kata sandi diketik saat diminta (tidak tampil di layar) dan TIDAK disimpan.
Skrip bisa dihentikan dan dijalankan ulang: file yang sudah selesai dilewati.

Sumber endpoint: File Library Guide, Transparency Platform Helpdesk.
"""
import argparse, csv, getpass, gzip, io, json, os, re, sys, time, zipfile

try:
    import requests
    import pandas as pd
except ImportError:
    sys.exit("Paket belum terpasang. Jalankan dulu:  pip install requests pandas")

TOKEN_URL = "https://keycloak.tp.entsoe.eu/realms/tp/protocol/openid-connect/token"
FMS_URL = "https://fms.tp.entsoe.eu"
TOP = "TP_export"
MIN_INTERVAL = 0.8          # detik antar-permintaan (batas resmi: 100 permintaan/menit)

DATASETS = {
    "outages":    r"^UnavailabilityOfProductionAndGenerationUnits_15\.1\.A_B_C_D",
    "generation": r"^ActualGenerationOutputPerGenerationUnit_16\.1\.A",
    "installed":  r"^InstalledGenerationCapacityPerProductionUnit_14\.1\.B",
}
DROP_COLS = {"Comment", "AreaDisplayName"}


class FMS:
    def __init__(self, user, pwd):
        self.user, self.pwd = user, pwd
        self.s = requests.Session()
        self.token, self.exp, self.last = None, 0, 0.0

    def _wait(self):
        dt = time.time() - self.last
        if dt < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - dt)
        self.last = time.time()

    def _login(self):
        self._wait()
        r = self.s.post(TOKEN_URL, data={"client_id": "tp-fms-public", "grant_type": "password",
                                         "username": self.user, "password": self.pwd}, timeout=60)
        if r.status_code != 200:
            sys.exit(f"Login gagal (HTTP {r.status_code}). Periksa email/kata sandi Transparency Platform.\n{r.text[:300]}")
        j = r.json()
        self.token = j["access_token"]
        self.exp = time.time() + int(j.get("expires_in", 600)) - 60

    def post(self, endpoint, body, binary=False):
        for attempt in range(6):
            if time.time() > self.exp:
                self._login()
            self._wait()
            try:
                r = self.s.post(f"{FMS_URL}/{endpoint}", json=body, timeout=600,
                                headers={"Authorization": f"Bearer {self.token}"})
            except requests.RequestException as e:
                print(f"   koneksi bermasalah ({e}); coba lagi dalam 30 detik")
                time.sleep(30); continue
            if r.status_code == 200:
                return r.content if binary else r.json()
            if r.status_code == 401:
                self.exp = 0; continue
            if r.status_code == 429:
                print("   batas 100 permintaan/menit tercapai; menunggu 11 menit ...")
                time.sleep(660); continue
            if r.status_code >= 500:
                print(f"   server error {r.status_code}; coba lagi dalam 60 detik")
                time.sleep(60); continue
            raise RuntimeError(f"{endpoint} HTTP {r.status_code}: {r.text[:300]}")
        raise RuntimeError(f"{endpoint}: gagal setelah beberapa percobaan")

    def list_folder(self, path):
        items, page = [], 0
        while True:
            j = self.post("listFolder", {"path": path,
                                         "sorterList": [{"key": "periodCovered.from", "ascending": True}],
                                         "pageInfo": {"pageIndex": page, "pageSize": 5000}})
            batch = j.get("contentItemList", [])
            items += batch
            if len(batch) < 5000:
                return items
            page += 1

    def download(self, file_id):
        return self.post("downloadFileContent", {"fileIdList": [file_id], "topLevelFolder": TOP,
                                                 "downloadAsZip": True}, binary=True)


def read_extract(blob):
    """Kembalikan DataFrame dari isi unduhan (ZIP atau CSV mentah, dipisah tab)."""
    if blob[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            frames = []
            for n in z.namelist():
                if n.lower().endswith(".csv"):
                    with z.open(n) as fh:
                        frames.append(pd.read_csv(fh, sep="\t", dtype=str, low_memory=False, quoting=csv.QUOTE_NONE, on_bad_lines="warn"))
            return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return pd.read_csv(io.BytesIO(blob), sep="\t", dtype=str, low_memory=False, quoting=csv.QUOTE_NONE, on_bad_lines="warn")


def filter_countries(df, countries):
    """Saring baris berdasarkan kolom MapCode (mis. AreaMapCode = DE_LU, NL, IT-NORTH)."""
    col = next((c for c in df.columns if "mapcode" in c.lower()), None)
    if col is None:
        return df, None
    pat = r"^(" + "|".join(re.escape(c) for c in countries) + r")(\b|_|-|$)"
    keep = df[col].fillna("").str.match(pat)
    return df[keep], col


def year_of(name):
    m = re.match(r"^(\d{4})_", name)
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2025)
    ap.add_argument("--countries", nargs="+", default=["DE", "NL", "PL", "IT"])
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=list(DATASETS))
    ap.add_argument("--out", default="entsoe_data")
    ap.add_argument("--local-zip", help="uji penyaringan pada file ZIP lokal (tanpa login)")
    a = ap.parse_args()

    if a.local_zip:                                   # mode uji offline
        df = read_extract(open(a.local_zip, "rb").read())
        f, col = filter_countries(df, a.countries)
        print(f"Uji lokal: {len(df)} baris -> {len(f)} baris setelah disaring (kolom {col}).")
        print(f[col].value_counts().head(15) if col else "Tidak ada kolom MapCode.")
        return

    os.makedirs(a.out, exist_ok=True)
    done_path = os.path.join(a.out, "_selesai.txt")
    done = set(open(done_path).read().split("\n")) if os.path.exists(done_path) else set()
    log = open(os.path.join(a.out, "_log.csv"), "a", newline="")
    logw = csv.writer(log)

    print("Login ke ENTSO-E Transparency Platform File Library")
    user = input("Email akun Transparency Platform: ").strip()
    pwd = getpass.getpass("Kata sandi (tidak tampil saat diketik): ")
    fms = FMS(user, pwd)
    fms._login()
    print("Login berhasil.\n")

    root = fms.list_folder(f"/{TOP}/")
    folders = [i["name"] for i in root if str(i.get("type", "")).lower() in ("folder", "dir", "directory")] \
              or [i["name"] for i in root]
    for key in a.datasets:
        cands = sorted([f for f in folders if re.match(DATASETS[key], f)])
        if not cands:
            print(f"[{key}] folder tidak ditemukan. Contoh folder yang ada: {folders[:10]}")
            continue
        folder = cands[-1]                            # revisi terbaru (mis. _r3.1)
        print(f"[{key}] folder: {folder}")
        files = [i for i in fms.list_folder(f"/{TOP}/{folder}/") if i["name"].lower().endswith(".csv")]
        sel = [i for i in files if (year_of(i["name"]) is None) or (a.start <= year_of(i["name"]) <= a.end)]
        print(f"[{key}] {len(sel)} file dipilih dari {len(files)}")
        out_path = os.path.join(a.out, f"{key}_{'_'.join(a.countries)}_{a.start}_{a.end}.csv.gz")
        for k, it in enumerate(sel, 1):
            tag = f"{folder}/{it['name']}"
            if tag in done:
                continue
            t0 = time.time()
            df = read_extract(fms.download(it["fileId"]))
            f, col = filter_countries(df, a.countries)
            if col is None:
                print(f"   peringatan: tidak ada kolom MapCode di {it['name']}; disimpan tanpa saring")
            f = f.drop(columns=[c for c in f.columns if c in DROP_COLS])
            f.insert(0, "SourceFile", it["name"])
            header = not os.path.exists(out_path)
            cols_path = out_path + ".columns.json"
            if header:
                json.dump(list(f.columns), open(cols_path, "w"))
            else:                                      # samakan urutan kolom antar-bulan
                cols = json.load(open(cols_path))
                extra = [c for c in f.columns if c not in cols]
                if extra:
                    print(f"   peringatan: kolom baru diabaikan {extra}")
                f = f.reindex(columns=cols)
            with gzip.open(out_path, "at", newline="", encoding="utf-8") as fh:
                f.to_csv(fh, index=False, header=header)
            with open(done_path, "a") as fh:
                fh.write(tag + "\n")
            logw.writerow([tag, len(df), len(f), round(time.time() - t0, 1)]); log.flush()
            print(f"   {k}/{len(sel)} {it['name']}: {len(df)} -> {len(f)} baris ({time.time()-t0:.0f} dtk)")
    print(f"\nSelesai. Hasil di folder '{a.out}'. Unggah file *.csv.gz ke percakapan.")


if __name__ == "__main__":
    main()
