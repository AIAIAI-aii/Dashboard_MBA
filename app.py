"""Dashboard Market Basket Analysis: kategori produk x rating ulasan (Olist).

Jalankan:  streamlit run app.py
Data     : folder data/  ->  staging_v1.csv, hasil_eclat_A.csv, hasil_eclat_B.csv
"""
import io
import itertools
from collections import Counter
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Rating & Kategori Produk", page_icon="📊", layout="wide")

DATA_DIR = Path(__file__).parent / "data"
RATINGS = ["rendah", "netral", "tinggi"]
COLORS = {"rendah": "#c2410c", "netral": "#9ca3af", "tinggi": "#0f766e"}
THRESHOLD_A = 50  # minimal order per kategori (Eclat A)
THRESHOLD_B = 8   # minimal order per pasangan (Eclat B)


# ----------------------------------------------------------------- helper
def idn(x, d=0):
    """Format angka gaya Indonesia: 96.538 dan 14,1."""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def clean_rating(s):
    return s.astype(str).str.replace("rating_", "", regex=False).str.strip().str.lower()


@st.cache_data(show_spinner=False)
def read_csv(src):
    if isinstance(src, bytes):
        return pd.read_csv(io.BytesIO(src))
    return pd.read_csv(src)


def get_source(upload, filename):
    """Prioritas: file yang diunggah, lalu data/<filename>. None kalau tidak ada."""
    if upload is not None:
        return upload.getvalue()
    p = DATA_DIR / filename
    return str(p) if p.exists() else None


@st.cache_data(show_spinner=False)
def prep_staging(raw):
    df = raw.copy()
    df["rating_kategori"] = clean_rating(df["rating_kategori"])
    df["cats"] = df["kategori"].astype(str).str.split("|")
    ex = df[["order_id", "cats", "rating_kategori"]].explode("cats").rename(columns={"cats": "kategori"})
    ex["kategori"] = ex["kategori"].str.strip()
    return df, ex


@st.cache_data(show_spinner=False)
def hitung_A(ex, total):
    """Cadangan bila hasil_eclat_A.csv belum ada: support/confidence/lift langsung dari staging."""
    n_kat = ex.groupby("kategori").order_id.nunique().rename("n_kategori")
    n_r = ex.groupby("rating_kategori").order_id.nunique() / total
    t = ex.groupby(["kategori", "rating_kategori"]).order_id.nunique().rename("n_order").reset_index()
    t = t.join(n_kat, on="kategori")
    t = t[t.n_kategori >= THRESHOLD_A]
    t["support"] = t.n_order / total
    t["confidence"] = t.n_order / t.n_kategori
    t["lift"] = t.confidence / t.rating_kategori.map(n_r)
    return t.rename(columns={"kategori": "antecedent", "rating_kategori": "consequent"})


@st.cache_data(show_spinner=False)
def pasangan_dari_staging(ex, n_kategori_by_order):
    """Hitung semua pasangan kategori pada order multi-kategori, lengkap dengan sebaran rating."""
    multi = ex[ex.order_id.isin(n_kategori_by_order[n_kategori_by_order >= 2].index)]
    rows = []
    for _, g in multi.groupby("order_id"):
        cats = sorted(set(g.kategori))
        rating = g.rating_kategori.iloc[0]
        for a, b in itertools.combinations(cats, 2):
            rows.append((a, b, rating))
    p = pd.DataFrame(rows, columns=["kategori_1", "kategori_2", "rating"])
    t = p.groupby(["kategori_1", "kategori_2", "rating"]).size().unstack(fill_value=0)
    for r in RATINGS:
        if r not in t:
            t[r] = 0
    t = t[RATINGS].reset_index()
    t["n_order"] = t[RATINGS].sum(axis=1)
    return t


@st.cache_data(show_spinner=False)
def hitung_itemset(_df, sig, rat, mode):
    """Itemset frequent (setara Eclat) dari staging.
    Mode A: semua order, maks. 2 item, min. 50 order.  Mode B: order multi-kategori, maks. 3 item, min. 8 order.
    Keranjang = kategori produk + 1 label rating. Rating yang tidak dipilih dikeluarkan dari order."""
    d = _df[_df.rating_kategori.isin(rat)]
    if mode == "B":
        d, max_k, min_n = d[d.n_kategori >= 2], 3, THRESHOLD_B
    else:
        max_k, min_n = 2, THRESHOLD_A
    c = Counter()
    for cats, r in zip(d.cats, d.rating_kategori):
        items = sorted(set(cats)) + ["rating_" + r]
        for k in range(1, max_k + 1):
            c.update(itertools.combinations(items, k))
    rows = [(" & ".join(k), k, n) for k, n in c.items() if n >= min_n]
    out = pd.DataFrame(rows, columns=["itemset", "items", "n_order"])
    out["ukuran"] = out["items"].str.len()
    out["n_rating"] = out["items"].apply(lambda t: sum(i.startswith("rating_") for i in t))
    out["n_kat"] = out["ukuran"] - out["n_rating"]
    return out.sort_values("n_order", ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------- sidebar
st.sidebar.title("Rating & Kategori")
page = st.sidebar.radio(
    "Halaman",
    ["Dashboard", "Rating per kategori", "Top itemset", "Aturan Eclat A", "Kombinasi kategori (B)"],
    label_visibility="collapsed",
)

with st.sidebar.expander("Ganti file data (opsional)"):
    up_stg = st.file_uploader("staging_v1.csv", type="csv", key="u1")
    up_a = st.file_uploader("hasil_eclat_A.csv", type="csv", key="u2")
    up_b = st.file_uploader("hasil_eclat_B.csv", type="csv", key="u3")

src_stg = get_source(up_stg, "staging_v1.csv")
if src_stg is None:
    st.error("File `data/staging_v1.csv` tidak ditemukan. Taruh file itu di folder `data/` lalu muat ulang.")
    st.stop()

df, ex = prep_staging(read_csv(src_stg))
TOTAL = df.order_id.nunique()
n_kat_by_order = df.set_index("order_id")["n_kategori"]

src_a, src_b = get_source(up_a, "hasil_eclat_A.csv"), get_source(up_b, "hasil_eclat_B.csv")

st.sidebar.divider()
st.sidebar.subheader("Filter")
all_cats = sorted(ex.kategori.unique())
sel_cats = st.sidebar.multiselect("Kategori produk", all_cats, placeholder="Semua kategori")
sel_rat = st.sidebar.multiselect("Rating", RATINGS, default=RATINGS)
if not sel_rat:
    st.sidebar.warning("Pilih minimal satu rating.")
    sel_rat = RATINGS  # kosong dianggap semua, supaya halaman tidak kosong

st.sidebar.divider()
st.sidebar.caption("Rendah = skor 1-2, netral = 3, tinggi = 4-5. Satu order dianggap satu keranjang.")

# order yang lolos kedua filter
ids_cat = ex[ex.kategori.isin(sel_cats)].order_id.unique() if sel_cats else df.order_id.values
f_orders = df[df.order_id.isin(ids_cat) & df.rating_kategori.isin(sel_rat)]
f_ex = ex[ex.order_id.isin(f_orders.order_id)]
if sel_cats:
    f_ex = f_ex[f_ex.kategori.isin(sel_cats)]  # tampilkan hanya kategori yang dipilih


def filter_note():
    parts = []
    parts.append(f"kategori: {', '.join(sel_cats)}" if sel_cats else "semua kategori")
    parts.append("rating: " + ", ".join(sel_rat))
    st.caption("Filter aktif - " + "; ".join(parts))


# ----------------------------------------------------------------- Ringkasan
if page == "Dashboard":
    st.title("Dashboard")
    filter_note()
    n = len(f_orders)
    pct_low = (f_orders.rating_kategori == "rendah").mean() * 100 if n else 0
    multi = int((f_orders.n_kategori >= 2).sum())
    c = st.columns(4)
    c[0].metric("Total order", idn(n))
    c[1].metric("Rating rendah", idn(pct_low, 1) + "%")
    c[2].metric("Order 2 kategori atau lebih", idn(multi))
    c[3].metric("Jumlah kategori", idn(f_ex.kategori.nunique()))

    left, right = st.columns(2)
    with left:
        st.subheader("Sebaran rating")
        dist = f_orders.rating_kategori.value_counts().reindex(RATINGS).fillna(0)
        fig = go.Figure(go.Bar(
            x=dist.index, y=dist.values, marker_color=[COLORS[r] for r in dist.index],
            text=[f"{idn(v)}<br>{idn(v / n * 100, 1) if n else 0}%" for v in dist.values],
            textposition="outside", hovertemplate="%{x}: %{y:,} order<extra></extra>"))
        fig.update_layout(height=360, margin=dict(t=20, b=10), yaxis_title="Jumlah order",
                          yaxis_range=[0, max(dist.max() * 1.18, 1)])
        st.plotly_chart(fig, width="stretch")
    with right:
        st.subheader("Kategori terbanyak (10 teratas)")
        top = f_ex.groupby("kategori").order_id.nunique().nlargest(10).sort_values()
        fig = go.Figure(go.Bar(x=top.values, y=top.index, orientation="h", marker_color="#0f766e",
                               hovertemplate="%{y}: %{x:,} order<extra></extra>"))
        fig.update_layout(height=360, margin=dict(t=20, b=10), xaxis_title="Jumlah order")
        st.plotly_chart(fig, width="stretch")

# ----------------------------------------------------------------- Rating per kategori
elif page == "Rating per kategori":
    st.title("Rating rendah per kategori")
    filter_note()
    min_n = st.slider("Minimal jumlah order per kategori", 1, 1000, 100, step=10,
                      help="Kategori kecil bisa menyesatkan: 1 dari 3 order rendah sudah 33%.")
    avg = (df[df.rating_kategori.isin(sel_rat)].rating_kategori == "rendah").mean() * 100

    t = f_ex.groupby("kategori").agg(order=("order_id", "nunique"),
                                     rendah=("rating_kategori", lambda s: (s == "rendah").sum()))
    t["pct"] = t.rendah / t.order * 100
    t = t[t.order >= min_n].sort_values("pct")

    if "rendah" not in sel_rat:
        st.info("Rating rendah tidak dipilih, jadi persen rendah = 0%. Aktifkan lagi di filter Rating.")
    if t.empty:
        st.warning("Tidak ada kategori yang memenuhi filter dan minimal order ini. Turunkan minimal order.")
    else:
        dist = (f_ex[f_ex.kategori.isin(t.index)].groupby(["kategori", "rating_kategori"]).order_id.nunique()
                .unstack(fill_value=0).reindex(columns=RATINGS, fill_value=0).loc[t.index])
        tab1, tab2 = st.tabs(["% rating rendah", "Sebaran rendah / netral / tinggi"])
        with tab1:
            colors = [COLORS["rendah"] if v > avg else "#9ca3af" for v in t.pct]
            fig = go.Figure(go.Bar(
                x=t.pct, y=t.index, orientation="h", marker_color=colors,
                customdata=t[["order", "rendah"]].values,
                text=[f"{idn(v, 1)}%" for v in t.pct], textposition="outside",
                hovertemplate="%{y}<br>%{x:.1f}% rendah (%{customdata[1]:,} dari %{customdata[0]:,} order)<extra></extra>"))
            fig.add_vline(x=avg, line_dash="dash", line_color="#111827",
                          annotation_text=f"Rata-rata {idn(avg, 1)}%", annotation_position="top")
            fig.update_layout(height=max(320, 24 * len(t) + 120), margin=dict(t=40, b=10),
                              xaxis_title="Persen order rating rendah",
                              xaxis_range=[0, max(t.pct.max() * 1.15, avg * 1.3)])
            st.plotly_chart(fig, width="stretch")
            st.caption("Merah = di atas rata-rata. Persen dihitung dari order yang lolos filter rating; "
                       "satu order multi-kategori dihitung di tiap kategorinya.")
        with tab2:
            share = dist.div(dist.sum(axis=1), axis=0) * 100
            fig2 = go.Figure([
                go.Bar(name=r, y=share.index, x=share[r], orientation="h", marker_color=COLORS[r],
                       customdata=dist[r].values,
                       hovertemplate="%{y}<br>" + r + ": %{x:.1f}% (%{customdata:,} order)<extra></extra>")
                for r in RATINGS if r in sel_rat])
            fig2.update_layout(barmode="stack", height=max(320, 24 * len(t) + 120), margin=dict(t=30, b=10),
                               xaxis_title="Persen order", xaxis_range=[0, 100],
                               legend=dict(orientation="h", y=1.04, x=0, traceorder="normal"))
            st.plotly_chart(fig2, width="stretch")
            st.caption("Urutan kategori sama dengan grafik persen rendah (rendah di atas).")
        out = t.join(dist[[r for r in ["netral", "tinggi"] if r in dist]], rsuffix="_n").sort_values("pct", ascending=False)
        out = out.reset_index().rename(columns={
            "kategori": "Kategori", "order": "Jumlah order", "rendah": "Order rendah", "pct": "% rendah",
            "netral": "Order netral", "tinggi": "Order tinggi"})
        out["Selisih vs rata-rata (poin)"] = out["% rendah"] - avg
        st.dataframe(out, hide_index=True, width="stretch", column_config={
            "% rendah": st.column_config.NumberColumn(format="%.1f%%"),
            "Selisih vs rata-rata (poin)": st.column_config.NumberColumn(format="%+.1f"),
        })

# ----------------------------------------------------------------- Top itemset
elif page == "Top itemset":
    st.title("Top itemset")
    filter_note()
    pilih = st.radio("Data", ["Semua order (A: minimal 50 order, maksimal 2 item)",
                              "Order multi-kategori (B: minimal 8 order, maksimal 3 item)"], horizontal=True)
    mode = "A" if pilih.startswith("Semua") else "B"
    base_n = TOTAL if mode == "A" else int((df.n_kategori >= 2).sum())
    sig = (len(df), int(pd.util.hash_pandas_object(df.order_id).sum()))
    I = hitung_itemset(df, sig, tuple(sel_rat), mode)

    c1, c2, c3 = st.columns(3)
    jenis = c1.radio("Jenis itemset", ["Semua", "Kategori saja", "Kategori + rating"])
    ukuran = c2.multiselect("Ukuran itemset", sorted(I.ukuran.unique()), default=sorted(I.ukuran.unique()))
    top_n = c3.slider("Jumlah baris di grafik", 5, 30, 15)

    V = I[I.n_kat >= 1]  # label rating tunggal tidak informatif
    if jenis == "Kategori saja":
        V = V[V.n_rating == 0]
    elif jenis == "Kategori + rating":
        V = V[V.n_rating >= 1]
    V = V[V.ukuran.isin(ukuran)]
    if sel_cats:
        V = V[V["items"].apply(lambda t: any(i in sel_cats for i in t))]

    m = st.columns(3)
    m[0].metric("Itemset lolos ambang", idn(len(I)), help="Termasuk 3 label rating tunggal. Tanpa filter: A = 172, B = 113.")
    m[1].metric("Ditampilkan", idn(len(V)))
    m[2].metric("Order dasar", idn(base_n))

    if V.empty:
        st.warning("Tidak ada itemset yang cocok dengan filter ini. Longgarkan filter atau ubah jenis dan ukuran.")
    else:
        top = V.head(top_n).iloc[::-1]
        warna = [COLORS[next(i for i in t if i.startswith("rating_")).replace("rating_", "")]
                 if any(i.startswith("rating_") for i in t) else "#2563eb" for t in top["items"]]
        fig = go.Figure(go.Bar(
            x=top.n_order, y=top.itemset, orientation="h", marker_color=warna,
            text=[idn(v) for v in top.n_order], textposition="outside",
            hovertemplate="%{y}<br>%{x:,} order<extra></extra>"))
        fig.update_layout(height=max(320, 26 * len(top) + 100), margin=dict(t=20, b=10, l=10),
                          xaxis_title="Jumlah order", xaxis_range=[0, top.n_order.max() * 1.15])
        st.plotly_chart(fig, width="stretch")
        st.caption("Biru = hanya kategori. Merah / abu / hijau = itemset yang memuat rating rendah / netral / tinggi.")
        show = V[["itemset", "ukuran", "n_order"]].copy()
        show["support"] = show.n_order / base_n * 100
        st.dataframe(show, hide_index=True, width="stretch", column_config={
            "itemset": "Itemset", "ukuran": "Ukuran", "n_order": "Jumlah order",
            "support": st.column_config.NumberColumn("Support", format="%.2f%%")})
    st.caption("Itemset = kumpulan kategori (dan label rating) yang muncul bersama dalam satu order.")

# ----------------------------------------------------------------- Eclat A
elif page == "Aturan Eclat A":
    st.title("Aturan Eclat A: kategori dan rating")
    filter_note()
    if src_a:
        A = read_csv(src_a).copy()
    else:
        st.info("hasil_eclat_A.csv belum ada, tabel ini dihitung langsung dari staging_v1.csv (sementara).")
        A = hitung_A(ex, TOTAL)
    A["consequent"] = clean_rating(A["consequent"])
    A = A[A.consequent.isin(sel_rat)]
    A = A[A.antecedent.isin(sel_cats)] if sel_cats else A

    c1, c2 = st.columns(2)
    min_lift = c1.slider("Minimal lift", 0.0, 2.0, 1.0, step=0.05,
                         help="Lift > 1: kategori ini lebih sering bertemu rating tersebut dibanding rata-rata.")
    min_n = c2.slider("Minimal jumlah order aturan", 0, 500, 0, step=10)
    A = A[(A.lift >= min_lift) & (A.n_order >= min_n)].sort_values("lift", ascending=False)

    if A.empty:
        st.warning("Tidak ada aturan yang cocok dengan filter. Longgarkan filter atau turunkan minimal lift.")
    else:
        top = A.head(15).iloc[::-1]
        fig = go.Figure(go.Bar(
            x=top.lift, y=top.antecedent + " → " + top.consequent, orientation="h",
            marker_color=[COLORS[r] for r in top.consequent],
            text=[f"{v:.2f}" for v in top.lift], textposition="outside",
            customdata=top[["n_order", "confidence"]].values,
            hovertemplate="%{y}<br>lift %{x:.2f}, %{customdata[0]} order, confidence %{customdata[1]:.1%}<extra></extra>"))
        fig.add_vline(x=1, line_dash="dash", line_color="#111827")
        fig.update_layout(height=max(300, 26 * len(top) + 100), margin=dict(t=20, b=10),
                          xaxis_title="Lift (garis putus-putus = 1)")
        st.plotly_chart(fig, width="stretch")
        st.caption("Warna: merah = rating rendah, abu = netral, hijau = tinggi. Menampilkan 15 lift tertinggi.")

        show = A[["antecedent", "consequent", "n_kategori", "n_order", "support", "confidence", "lift"]].copy()
        show[["support", "confidence"]] *= 100
        st.dataframe(show, hide_index=True, width="stretch", column_config={
            "antecedent": "Kategori", "consequent": "Rating",
            "n_kategori": "Order kategori", "n_order": "Order aturan",
            "support": st.column_config.NumberColumn("Support", format="%.2f%%"),
            "confidence": st.column_config.NumberColumn("Confidence", format="%.1f%%"),
            "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
        })

# ----------------------------------------------------------------- Eclat B
else:
    st.title("Kombinasi kategori (B)")
    filter_note()
    st.caption("Hanya order dengan 2 kategori atau lebih (723 order). Jumlahnya kecil, jadi baca sebagai indikasi.")
    pairs_live = pasangan_dari_staging(ex, n_kat_by_order)
    pairs_live["n_dipilih"] = pairs_live[sel_rat].sum(axis=1)
    pairs_live["pct_rendah"] = pairs_live["rendah"] / pairs_live["n_order"] * 100

    B = read_csv(src_b).copy() if src_b else None
    if B is None:
        st.info("hasil_eclat_B.csv belum ada, support dihitung dari staging (sementara); confidence dan lift belum tersedia.")

    st.subheader("Pasangan kategori")
    if B is not None:
        B["consequent"] = B["consequent"].astype(str)
        P = B[~B.consequent.str.startswith("rating_") & ~B.antecedent.str.contains("&")].copy()
        P["kategori_1"] = P[["antecedent", "consequent"]].min(axis=1)
        P["kategori_2"] = P[["antecedent", "consequent"]].max(axis=1)
        fw = P[P.antecedent == P.kategori_1].rename(columns={"confidence": "conf_1_ke_2"})
        bw = P[P.antecedent == P.kategori_2][["kategori_1", "kategori_2", "confidence"]].rename(
            columns={"confidence": "conf_2_ke_1"})
        P = fw.merge(bw, on=["kategori_1", "kategori_2"], how="left")[
            ["kategori_1", "kategori_2", "n_order", "support", "lift", "conf_1_ke_2", "conf_2_ke_1"]]
        P = P.merge(pairs_live[["kategori_1", "kategori_2", "n_dipilih", "pct_rendah"] + RATINGS],
                    on=["kategori_1", "kategori_2"], how="left")
    else:
        P = pairs_live[pairs_live.n_order >= THRESHOLD_B].copy()
        P["support"] = P.n_order / max((df.n_kategori >= 2).sum(), 1)
        P["lift"] = pd.NA
        P["conf_1_ke_2"] = pd.NA
        P["conf_2_ke_1"] = pd.NA
        P = P[["kategori_1", "kategori_2", "n_order", "support", "lift", "conf_1_ke_2", "conf_2_ke_1",
               "n_dipilih", "pct_rendah"] + RATINGS]

    if sel_cats:
        P = P[P.kategori_1.isin(sel_cats) | P.kategori_2.isin(sel_cats)]
    P = P[P.n_dipilih > 0]
    P = P.sort_values("n_order" if B is None else "lift", ascending=False)

    if P.empty:
        st.warning("Tidak ada pasangan yang cocok dengan filter ini.")
    else:
        top = P.head(15).iloc[::-1]
        fig = go.Figure(go.Bar(
            x=top.n_dipilih, y=top.kategori_1 + " + " + top.kategori_2, orientation="h",
            marker_color="#0f766e", text=top.n_dipilih.astype(int), textposition="outside",
            hovertemplate="%{y}: %{x} order<extra></extra>"))
        fig.update_layout(height=max(300, 26 * len(top) + 100), margin=dict(t=20, b=10),
                          xaxis_title="Jumlah order (rating terpilih)")
        st.plotly_chart(fig, width="stretch")
        show = P.copy()
        for col in ["support", "conf_1_ke_2", "conf_2_ke_1"]:
            show[col] = pd.to_numeric(show[col]) * 100
        show["lift"] = pd.to_numeric(show["lift"])
        st.dataframe(show, hide_index=True, width="stretch", column_config={
            "kategori_1": "Kategori 1", "kategori_2": "Kategori 2",
            "n_order": "Order pasangan", "n_dipilih": "Order (rating terpilih)",
            "support": st.column_config.NumberColumn("Support", format="%.2f%%"),
            "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
            "conf_1_ke_2": st.column_config.NumberColumn("Conf 1→2", format="%.1f%%"),
            "conf_2_ke_1": st.column_config.NumberColumn("Conf 2→1", format="%.1f%%"),
            "pct_rendah": st.column_config.NumberColumn("% rendah", format="%.1f%%"),
            "rendah": "Order rendah", "netral": "Order netral", "tinggi": "Order tinggi",
        })

    if B is not None:
        st.subheader("Kombinasi kategori dan rating")
        R = B[B.consequent.str.startswith("rating_")].copy()
        R["consequent"] = clean_rating(R["consequent"])
        R = R[R.consequent.isin(sel_rat)]
        if sel_cats:
            R = R[R.antecedent.apply(lambda s: any(k.strip() in sel_cats for k in s.split("&")))]
        R = R.sort_values("lift", ascending=False)
        if R.empty:
            st.warning("Tidak ada kombinasi yang cocok dengan filter ini.")
        else:
            show = R[["antecedent", "consequent", "n_order", "support", "confidence", "lift"]].copy()
            show[["support", "confidence"]] *= 100
            st.dataframe(show, hide_index=True, width="stretch", column_config={
                "antecedent": "Kategori / kombinasi", "consequent": "Rating", "n_order": "Order",
                "support": st.column_config.NumberColumn("Support", format="%.2f%%"),
                "confidence": st.column_config.NumberColumn("Confidence", format="%.1f%%"),
                "lift": st.column_config.NumberColumn("Lift", format="%.2f"),
            })