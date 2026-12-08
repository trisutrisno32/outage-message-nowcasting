#!/usr/bin/env python3
"""
Pecah file generasi hasil unduhan menjadi dua bagian per tahun agar bisa diunggah (< 400 MB).

Cara pakai (di folder Downloads):
  python split_generation.py entsoe_data\\generation_DE_NL_PL_IT_2015_2025.csv.gz

Hasil:
  entsoe_data\\generation_part1_2015_2020.csv.gz
  entsoe_data\\generation_part2_2021_2025.csv.gz
Isi baris tidak diubah sama sekali; hanya dipisah berdasarkan tahun di kolom SourceFile.
"""
import gzip, os, sys

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join("entsoe_data", "generation_DE_NL_PL_IT_2015_2025.csv.gz")
folder = os.path.dirname(src) or "."
out1 = os.path.join(folder, "generation_part1_2015_2020.csv.gz")
out2 = os.path.join(folder, "generation_part2_2021_2025.csv.gz")

n1 = n2 = 0
with gzip.open(src, "rt", encoding="utf-8", newline="") as fin, \
     gzip.open(out1, "wt", encoding="utf-8", newline="") as f1, \
     gzip.open(out2, "wt", encoding="utf-8", newline="") as f2:
    header = fin.readline()
    f1.write(header); f2.write(header)
    for line in fin:
        year = line[:4]                     # kolom pertama = SourceFile, diawali tahun (YYYY_MM_...)
        if year.isdigit() and int(year) <= 2020:
            f1.write(line); n1 += 1
        else:
            f2.write(line); n2 += 1
        if (n1 + n2) % 5_000_000 == 0:
            print(f"  {n1 + n2:,} baris diproses ...")

for p, n in ((out1, n1), (out2, n2)):
    print(f"{os.path.basename(p)}: {n:,} baris, {os.path.getsize(p) / 1e6:.0f} MB")
print("Selesai. Unggah kedua file ini ke percakapan.")
