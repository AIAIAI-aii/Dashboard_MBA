# Dokumentasi Teknis: Market Basket Analysis Kategori Produk x Rating (Olist)
 
Tim: Adella Rheina Sweeta (PM dan Data Architect), Lubna Adibah (Data Engineer dan Analyst), Aisyah (Dashboard dan Dokumentasi).
 
## 1. Tujuan
 
Mencari kategori produk yang sering muncul bersama dalam satu order, dan kaitan kategori atau kombinasi kategori dengan rating ulasan. Hasilnya dipakai untuk strategi bundling dan cross-selling, serta mengenali kategori yang berkaitan dengan rating rendah lebih awal.
 
## 2. Keputusan desain
 
| Keputusan | Isi |
|---|---|
| Keranjang | Satu order = satu keranjang |
| Item | Kategori produk (bukan produk satu per satu) ditambah satu label rating |
| Rating | Skor 1-2 = rendah, 3 = netral, 4-5 = tinggi |
| Order dengan beberapa review | Skor = rata-rata review, dibulatkan dengan `round()` Python (.5 ke genap: 2,5 jadi 2, 3,5 jadi 4). Cocok 100% dengan staging. |
| Algoritma | Eclat (pyECLAT). mlxtend dipakai untuk FP-Growth sebagai pembanding |
| Dashboard | Streamlit |
 
## 3. Data dan alur
 
| Tahap | Isi |
|---|---|
| 01 Ingestion | `olist_order_items_dataset`, `olist_order_reviews_dataset`, `olist_products_dataset`, `product_category_name_translation` dibaca dengan `pd.read_csv` (batch, sekali ambil). Nama file mentah memuat spasi sebelum `.csv`. |
| 02 Storage | `staging_v1.csv`, satu baris per order: `order_id, kategori, n_kategori, rating_skor, rating_kategori`. Kategori ganda dipisah `\|`. |
| 03 Processing | Cleaning, join, kategorisasi rating, bentuk keranjang, Eclat A dan B (`02_Eclat.ipynb`) |
| 04 Consumption | Dashboard Streamlit (`app.py`) |
 
### Rekonsiliasi angka
 
| Angka | Arti |
|---|---|
| 98.666 | Order unik di `order_items` |
| 749 | Order tanpa review, dikeluarkan |
| 1.389 | Order tanpa satu pun kategori produk, dikeluarkan (10 di antaranya juga tanpa review). Baris item tanpa kategori ada 1.603, berasal dari 1.451 order; 62 order sisanya masih punya item berkategori dan tetap dipakai. |
| 96.538 | Order di staging (98.666 - 749 - 1.389 + 10 = 96.538) |
| 723 | Order dengan 2 kategori atau lebih (708 dengan 2 kategori, 15 dengan 3) |
| 2.135 | Order berreview yang tidak masuk analisis: 1.379 punya item tapi kategori kosong, ditambah 756 ada di file review tetapi tidak ada di `order_items`. Sekitar 40,1% berating rendah. |
 
Dua kategori tidak punya terjemahan di file terjemahan (`pc_gamer`, 8 order, dan `portateis_cozinha_e_preparadores_de_alimentos`, 14 order). Keduanya tetap memakai nama Portugis aslinya (`fillna` dengan nama asli), sehingga 21 order tambahan ikut masuk. Tanpa langkah ini hasilnya 96.517 order.
 
Angka 2.135 bukan 98.666 dikurangi 96.538 (= 2.128), karena 756 order di dalamnya tidak ada di 98.666.
 
### Nama kategori
 
Beberapa nama mengikuti dataset asli Olist, termasuk salah ketik: `home_confort`, `costruction_tools_tools`, `costruction_tools_garden`, `fashio_female_clothing`. Nama tidak diubah supaya cocok dengan hasil Eclat.
 
## 4. Analisis Eclat
 
| | Analisis A | Analisis B |
|---|---|---|
| Data | Semua order (96.538) | Order multi-kategori (723) |
| Ambang | Minimal 50 order | Minimal 8 order |
| Ukuran itemset | Maksimal 2 | Maksimal 3 |
| Itemset lolos | 172 | 113 |
| Aturan | 110 (kategori -> rating) | 98 (pasangan kategori dan kategori -> rating) |
| File hasil | `hasil_eclat_A.csv` | `hasil_eclat_B.csv` |
 
Percobaan ambang (`tabel_eksperimen.csv`): A 30 / 50 / 100 order menghasilkan 128 / 110 / 89 aturan. B 5 / 8 / 15 order menghasilkan 168 / 98 / 49 aturan. FP-Growth menghasilkan itemset yang sama dengan Eclat (172, jumlah order sama).
 
### Rumus
 
- support = jumlah order itemset / jumlah order dasar (A: 96.538, B: 723)
- confidence (X -> Y) = order(X dan Y) / order(X)
- lift = confidence / proporsi Y di data dasar. Lift di atas 1 berarti X lebih sering bertemu Y daripada rata-rata.
- Baseline rating A: rendah 14,11%, netral 8,28%, tinggi 77,61%.
- Baseline rating B: rendah 41,63%, netral 12,03%, tinggi 46,33%.
 
Lift rating di B memakai baseline data B, jadi tidak sebanding dengan lift rating di A.
 
## 5. Dashboard
 
| Halaman | Isi |
|---|---|
| Ringkasan | Total order, persen rating rendah, order multi-kategori, sebaran rating, kategori terbanyak, tabel QC angka |
| Rating per kategori | Persen rating rendah per kategori (garis rata-rata, minimal order), sebaran rendah/netral/tinggi |
| Top itemset | Itemset teratas berdasarkan jumlah order, mode A atau B, filter jenis dan ukuran |
| Aturan Eclat A | Aturan kategori -> rating, urut lift |
| Kombinasi kategori (B) | Pasangan kategori dengan sebaran rating, dan kombinasi -> rating |
 
Filter kategori produk dan rating berlaku di semua halaman:
 
- Kategori kosong = semua kategori. Kalau diisi, hanya order yang memuat kategori itu (di tabel kategori, hanya kategori itu yang tampil).
- Rating mengeluarkan order di luar rating terpilih dari semua angka. Persen rendah dihitung dari order yang tersisa, jadi memilih hanya rating rendah menghasilkan 100%.
- Halaman Top itemset menghitung ulang itemset dari `staging_v1.csv` dengan ambang order tetap. Tanpa filter, hasilnya 172 (A) dan 113 (B), sama dengan Eclat.
- Kalau `hasil_eclat_A.csv` atau `hasil_eclat_B.csv` tidak ada, dashboard memakai hitungan dari staging dan menandainya sementara.
 
## 6. Quality control
 
`qc_checklist.py` menjalankan 29 cek: 12 pada staging, 9 pada hasil A, 8 pada hasil B. Hasil terakhir: 29 lulus, 0 gagal. Cek mencakup jumlah baris, keunikan `order_id`, label dan skor rating, `n_kategori`, angka acuan (96.538, 723, 14,1%, office_furniture 22,8%), hitung ulang n_order, support, confidence, lift, ambang, dan simetri pasangan B.
 
## 7. Keterbatasan
 
- Hasil menunjukkan kaitan, bukan sebab.
- Kategori kecil hasilnya tidak stabil. Dashboard memakai minimal order (default 100) supaya persen tidak menyesatkan.
- Analisis B hanya mencakup 723 order (0,75% dari data), jadi baca sebagai indikasi.
- Order yang tersingkir (2.135) condong berating rendah (sekitar 40,1%, terutama 79,5% pada order tanpa item), sehingga ada risiko bias seleksi.
- Satu order multi-kategori dihitung di tiap kategorinya, jadi jumlah order per kategori tidak dijumlahkan menjadi total order.
- Data historis, diambil sekali (batch), bukan real-time.