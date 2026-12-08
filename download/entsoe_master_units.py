#!/usr/bin/env python3
"""
Cari dan unduh master data unit pembangkit ENTSO-E (kapasitas terpasang per unit generasi).

Letakkan file ini di folder yang sama dengan entsoe_file_library_download.py, lalu jalankan:
  python entsoe_master_units.py
  python entsoe_master_units.py --countries ES GR --only-units

Yang dilakukan:
  1. Login (kata sandi tidak tampil dan tidak disimpan).
  2. Menyimpan daftar semua folder File Library ke  entsoe_master/folders_list.txt
  3. Mencari folder yang kemungkinan berisi master data unit (nama mengandung "Unit"/"Production",
     di luar tiga dataset yang sudah diunduh), lalu mengunduh file terbaru dari tiap folder itu.
  4. Menyaring baris untuk DE, NL, PL, IT dan menyimpannya sebagai entsoe_master/master_<folder>.csv.gz
"""
import os, re, gzip, getpass, argparse
from entsoe_file_library_download import FMS, TOP, read_extract, filter_countries

COUNTRIES = ["DE", "NL", "PL", "IT"]
OUT = "entsoe_master"
SUDAH = re.compile(r"^(UnavailabilityOf|ActualGenerationOutputPerGenerationUnit|InstalledGenerationCapacityPerProductionUnit)")
KANDIDAT = re.compile(r"(?i)(unit|production|generation.*capacity|master)")
MAKS_FOLDER = 8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--countries", nargs="+", default=COUNTRIES)
    ap.add_argument("--only-units", action="store_true", help="hanya unduh folder ProductionAndGenerationUnits")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    print("Login ke ENTSO-E Transparency Platform File Library")
    user = input("Email akun Transparency Platform: ").strip()
    pwd = getpass.getpass("Kata sandi (tidak tampil saat diketik): ")
    fms = FMS(user, pwd)
    fms._login()
    print("Login berhasil.\n")

    root = fms.list_folder(f"/{TOP}/")
    names = sorted(i["name"] for i in root)
    with open(os.path.join(OUT, "folders_list.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(names))
    print(f"{len(names)} folder ditemukan; daftar lengkap disimpan di {OUT}/folders_list.txt\n")

    cands = [n for n in names if KANDIDAT.search(n) and not SUDAH.match(n)]
    if args.only_units:
        cands = [n for n in cands if n.startswith("ProductionAndGenerationUnits")]
    print("Folder kandidat master data unit:")
    for n in cands:
        print("  -", n)
    if not cands:
        print("  (tidak ada) -> unggah folders_list.txt ke percakapan.")
        return
    print()

    for folder in cands[:MAKS_FOLDER]:
        files = [i for i in fms.list_folder(f"/{TOP}/{folder}/") if i["name"].lower().endswith(".csv")]
        if not files:
            print(f"[{folder}] tidak ada file CSV"); continue
        latest = sorted(files, key=lambda i: i["name"])[-1]
        print(f"[{folder}] {len(files)} file; mengunduh yang terbaru: {latest['name']}")
        df = read_extract(fms.download(latest["fileId"]))
        f, col = filter_countries(df, args.countries)
        if col is None:
            print("   tidak ada kolom MapCode; disimpan tanpa saring")
        print(f"   {len(df)} baris -> {len(f)} baris; kolom: {', '.join(list(f.columns)[:12])} ...")
        f.insert(0, "SourceFile", latest["name"])
        path = os.path.join(OUT, f"master_{folder[:60]}_{'_'.join(args.countries)}.csv.gz")
        with gzip.open(path, "wt", newline="", encoding="utf-8") as fh:
            f.to_csv(fh, index=False)
        print(f"   disimpan: {path}\n")

    print(f"Selesai. Unggah semua file di folder '{OUT}' (folders_list.txt dan *.csv.gz) ke percakapan.")


if __name__ == "__main__":
    main()
