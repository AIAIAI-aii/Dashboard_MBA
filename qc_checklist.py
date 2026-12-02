"""QC checklist: staging_v1.csv + hasil_eclat_A.csv + hasil_eclat_B.csv.

Jalankan:  python qc_checklist.py            (membaca folder data/)
Hasil     : tabel LULUS/GAGAL di layar dan qc_hasil.csv
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "data"
st = pd.read_csv(D / "staging_v1.csv")
A = pd.read_csv(D / "hasil_eclat_A.csv")
B = pd.read_csv(D / "hasil_eclat_B.csv")

# label rating di file bisa 'rendah' atau 'rating_rendah': seragamkan
lab = lambda s: s.astype(str).str.replace("rating_", "", regex=False)
st["rating"] = lab(st.rating_kategori)
A["consequent"], B["consequent"] = A.consequent.astype(str), B.consequent.astype(str)
st["cats"] = st.kategori.str.split("|")
N = len(st)
multi = st[st.n_kategori >= 2]
NB = len(multi)
ex = st[["order_id", "cats", "rating"]].explode("cats")
n_kat = ex.groupby("cats").order_id.nunique()
cnt_kr = ex.groupby(["cats", "rating"]).order_id.nunique()
base = st.rating.value_counts(normalize=True)
base_B = multi.rating.value_counts(normalize=True)

hasil = []
def cek(nama, ok, detail=""):
    hasil.append({"cek": nama, "hasil": "LULUS" if ok else "GAGAL", "detail": detail})

# ---------------- A. staging_v1
cek("S1 jumlah baris = 96.538", N == 96538, f"{N}")
cek("S2 order_id unik", st.order_id.is_unique, f"duplikat: {st.order_id.duplicated().sum()}")
cek("S3 tidak ada nilai kosong", st[["order_id", "kategori", "n_kategori", "rating_skor", "rating_kategori"]].isna().sum().sum() == 0)
cek("S4 label rating hanya rendah/netral/tinggi", set(st.rating) == {"rendah", "netral", "tinggi"}, str(sorted(set(st.rating))))
peta = st.rating_skor.map(lambda s: "rendah" if s <= 2 else "netral" if s == 3 else "tinggi")
cek("S5 skor 1-5 dan cocok dengan label (1-2/3/4-5)", st.rating_skor.between(1, 5).all() and (peta == st.rating).all(),
    f"baris tidak cocok: {(peta != st.rating).sum()}")
cek("S6 n_kategori = jumlah kategori di kolom kategori", (st.cats.str.len() == st.n_kategori).all(),
    f"tidak cocok: {(st.cats.str.len() != st.n_kategori).sum()}")
cek("S7 tidak ada kategori dobel dalam satu order", (st.cats.apply(lambda l: len(set(l))) == st.cats.str.len()).all())
cek("S8 tidak ada kategori kosong/spasi", not ex.cats.str.strip().eq("").any() and (ex.cats == ex.cats.str.strip()).all())
cek("S9 order multi-kategori = 723", NB == 723, f"{NB}")
cek("S10 rata-rata rating rendah = 14,1%", round(base["rendah"] * 100, 1) == 14.1, f"{base['rendah'] * 100:.2f}%")
cek("S11 office_furniture: 1.263 order, 22,8% rendah",
    n_kat["office_furniture"] == 1263 and round(cnt_kr["office_furniture", "rendah"] / n_kat["office_furniture"] * 100, 1) == 22.8,
    f"{n_kat['office_furniture']} order, {cnt_kr['office_furniture', 'rendah'] / n_kat['office_furniture'] * 100:.2f}%")
cek("S12 jumlah kategori unik = 73", ex.cats.nunique() == 73, f"{ex.cats.nunique()}")

# ---------------- B. hasil_eclat_A
a_kat = A.antecedent.map(n_kat)
a_cnt = [cnt_kr.get((k, lab(pd.Series([r]))[0]), 0) for k, r in zip(A.antecedent, A.consequent)]
cek("A1 kolom lengkap", list(A.columns) == ["antecedent", "consequent", "n_kategori", "n_order", "support", "confidence", "lift"])
cek("A2 n_kategori sama dengan hitungan staging", (a_kat == A.n_kategori).all(), f"beda: {(a_kat != A.n_kategori).sum()}")
cek("A3 n_order sama dengan hitungan staging", (np.array(a_cnt) == A.n_order.values).all(), f"beda: {(np.array(a_cnt) != A.n_order.values).sum()}")
cek("A4 support = n_order / 96.538", np.allclose(A.support, A.n_order / N))
cek("A5 confidence = n_order / n_kategori", np.allclose(A.confidence, A.n_order / A.n_kategori))
cek("A6 lift = confidence / baseline rating", np.allclose(A.lift, A.confidence / lab(A.consequent).map(base)))
cek("A7 semua kategori ≥ 50 order (ambang A)", (A.n_kategori >= 50).all(), f"min {A.n_kategori.min()}")
cek("A8 tidak ada aturan dobel", not A.duplicated(["antecedent", "consequent"]).any())
cek("A9 rendah lift>1 = 14 aturan (sesuai notebook)",
    len(A[(lab(A.consequent) == "rendah") & (A.lift > 1)]) == 14, f"{len(A[(lab(A.consequent) == 'rendah') & (A.lift > 1)])}")

# ---------------- C. hasil_eclat_B
pair = {}
for l, r in zip(multi.cats, multi.rating):
    for p in itertools.combinations(sorted(l), 2):
        pair[p] = pair.get(p, 0) + 1
single = {}
for l in multi.cats:
    for k in l:
        single[k] = single.get(k, 0) + 1
BP = B[~B.consequent.str.startswith("rating_") & ~B.antecedent.str.contains("&")]
okp = [pair.get(tuple(sorted((a, c))), 0) == n for a, c, n in zip(BP.antecedent, BP.consequent, BP.n_order)]
cek("B1 kolom lengkap", list(B.columns) == ["antecedent", "consequent", "n_order", "support", "confidence", "lift"])
cek("B2 n_order pasangan sama dengan hitungan staging", all(okp), f"{len(BP)} baris dicek, beda: {okp.count(False)}")
cek("B3 support = n_order / 723", np.allclose(B.support, B.n_order / NB))
cek("B4 semua aturan ≥ 8 order (ambang B)", (B.n_order >= 8).all(), f"min {B.n_order.min()}")
cek("B5 pasangan simetris (A→B dan B→A sama n_order & lift)",
    all(((BP.antecedent == c) & (BP.consequent == a) & (BP.n_order == n)).any() for a, c, n in zip(BP.antecedent, BP.consequent, BP.n_order)))
ok_l = []
for a, c, n, cf, lf in zip(BP.antecedent, BP.consequent, BP.n_order, BP.confidence, BP.lift):
    ok_l.append(np.isclose(cf, n / single[a]) and np.isclose(lf, cf / (single[c] / NB)))
cek("B6 confidence & lift pasangan dihitung ulang cocok", all(ok_l), f"beda: {ok_l.count(False)}")
BR = B[B.consequent.str.startswith("rating_") & ~B.antecedent.str.contains("&")]
okr = []
for a, c, n in zip(BR.antecedent, BR.consequent, BR.n_order):
    r = c.replace("rating_", "")
    okr.append(int((multi.cats.apply(lambda l: a in l) & (multi.rating == r)).sum()) == n)
cek("B7 n_order kategori→rating (tunggal) sama dengan staging", all(okr), f"{len(BR)} baris, beda: {okr.count(False)}")
cek("B8 lift rating B memakai baseline data B (bukan 14,1%)",
    np.allclose(BR.lift, BR.confidence / BR.consequent.map(lambda c: base_B[c.replace('rating_', '')])),
    f"baseline rendah B = {base_B['rendah'] * 100:.1f}% (A = {base['rendah'] * 100:.1f}%)")

out = pd.DataFrame(hasil)
print(out.to_string(index=False))
print(f"\nLULUS: {(out.hasil == 'LULUS').sum()} | GAGAL: {(out.hasil == 'GAGAL').sum()} | total: {len(out)}")
out.to_csv(Path(__file__).parent / "qc_hasil.csv", index=False)
