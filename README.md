# Dashboard Market Basket Analysis: Kategori Produk x Rating (Olist)

Dashboard Streamlit untuk melihat kaitan kategori produk dengan rating ulasan.
Satu order = satu keranjang. Rating: 1-2 rendah, 3 netral, 4-5 tinggi.

## Cara menjalankan

1. Pasang Python 3.10 atau lebih baru.
2. Di folder ini, pasang paket:
   ```
   pip install -r requirements.txt
   ```
3. Pastikan tiga file ada di folder `data/`:
   - `staging_v1.csv` (order_id, kategori, n_kategori, rating_skor, rating_kategori; kategori multi dipisah `|`)
   - `hasil_eclat_A.csv` (antecedent, consequent, n_kategori, n_order, support, confidence, lift)
   - `hasil_eclat_B.csv` (antecedent, consequent, n_order, support, confidence, lift)
4. Jalankan:
   ```
   streamlit run app.py
   ```
   Browser terbuka di http://localhost:8501.

Kalau `hasil_eclat_A.csv` atau `hasil_eclat_B.csv` belum ada, dashboard tetap jalan memakai `staging_v1.csv` (tertulis "sementara" di sidebar). Setelah file masuk ke `data/`, muat ulang halaman (tekan R).
File juga bisa diganti lewat sidebar "Ganti file data".

## Halaman

| Halaman | Isi |
|---|---|
| Ringkasan | Total order, persen rating rendah, order multi-kategori, sebaran rating, kategori terbanyak, dan tabel QC angka |
| Rating per kategori | Dua tab: batang persen rating rendah (garis rata-rata) dan sebaran rendah/netral/tinggi per kategori; slider minimal order (default 100) |
| Top itemset | Itemset teratas berdasarkan jumlah order (mode A: semua order, mode B: order multi-kategori), dengan jenis dan ukuran itemset |
| Aturan Eclat A | Tabel dan grafik kategori -> rating, urut lift, slider minimal lift dan order |
| Kombinasi kategori (B) | Pasangan kategori dan kombinasi -> rating |

## Filter (sidebar, berlaku di semua halaman)

- Kategori produk: kosong = semua. Kalau diisi, hanya order yang memuat kategori itu.
- Rating: rendah, netral, tinggi. Order di luar rating terpilih dikeluarkan dari semua angka.

## QC dan dokumentasi

- `python qc_checklist.py` menjalankan 29 cek pada staging dan hasil Eclat, lalu menulis `qc_hasil.csv`.
- `DOKUMENTASI.md` menjelaskan alur data, aturan, ambang, rumus, rekonsiliasi angka, dan keterbatasan.

## Catatan membaca hasil

- Lift di atas 1 berarti kategori lebih sering bertemu rating itu daripada rata-rata. Ini kaitan, bukan sebab.
- Kategori kecil hasilnya tidak stabil, lihat jumlah ordernya.
- Eclat dijalankan dengan pyECLAT; mlxtend dipakai untuk FP-Growth.

## Data dan file proyek (Google Drive)

Semua data, hasil analisis, notebook, dan dokumen proyek ada di folder Google Drive berikut:

**[Project Big Data (Google Drive)](https://drive.google.com/drive/folders/1thjzPLZ_2oLfJ5HWk9TaxJUFzaWp0xIK?usp=drive_link)**

| Folder | Isi |
|---|---|
| `00_raw` | Data mentah Olist dari [Kaggle - Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), meliputi `olist_order_items_dataset.csv`, `olist_order_reviews_dataset.csv`, `olist_products_dataset.csv`, dan `product_category_name_translation.csv`. |
| `01_staging` | `staging_v1.csv`, berisi satu baris per order sebagai hasil proses cleaning dan join data. |
| `02_output` | `hasil_eclat_A.csv`, `hasil_eclat_B.csv`, dan `tabel_eksperimen.csv` sebagai hasil analisis menggunakan algoritma Eclat. |
| `03_notebooks` | Notebook yang berisi pipeline pengolahan data dan implementasi algoritma Eclat. |
| `04_docs` | Laporan, slide presentasi, Decision Log, dan dokumen pendukung lainnya. |