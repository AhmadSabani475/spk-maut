import altair as alt
import pandas as pd
import streamlit as st

from maut import CODES, CRITERIA, DEMO_DATA, NAME_COL, WEIGHTS, clean_input, empty_table, evaluate

st.set_page_config(page_title="SPK Lokasi Toko/Cabang Baru (MAUT)", page_icon="📍", layout="wide")


def _shade(col: pd.Series) -> list[str]:
    """Gradasi putih -> biru untuk nilai 0-1 (tanpa matplotlib)."""
    out = []
    for v in col:
        r = int(255 + (46 - 255) * v)
        g = int(255 + (117 - 255) * v)
        b = int(255 + (182 - 255) * v)
        txt = "#FFFFFF" if v > 0.6 else "#111111"
        out.append(f"background-color: rgb({r},{g},{b}); color: {txt}")
    return out

# ---------- Sidebar: kriteria & bobot (terkunci) ----------
with st.sidebar:
    st.header("Kriteria & Bobot")
    st.caption("Terkunci. Bobot dihitung dengan Rank Order Centroid (ROC) berdasarkan urutan prioritas.")
    bobot_df = pd.DataFrame(
        {
            "Kode": CODES,
            "Kriteria": [c.nama for c in CRITERIA],
            "Tipe": [c.tipe for c in CRITERIA],
            "Bobot": WEIGHTS,
        }
    )
    st.dataframe(
        bobot_df,
        hide_index=True,
        width="stretch",
        column_config={"Bobot": st.column_config.ProgressColumn("Bobot", format="percent", min_value=0, max_value=float(WEIGHTS.max()))},
    )
    st.caption(f"Total bobot: {WEIGHTS.sum():.2f}")

# ---------- Header ----------
st.title("📍 SPK Penentuan Lokasi Toko/Cabang Baru")
st.write("Metode **Multi-Attribute Utility Theory (MAUT)**. Isi nilai tiap alternatif lokasi pada tabel di bawah, hasil peringkat langsung diperbarui.")

# ---------- State tabel ----------
if "base" not in st.session_state:
    st.session_state.base = DEMO_DATA.copy()
    st.session_state.editor_v = 0

c1, c2, _ = st.columns([1.2, 1.2, 5])
if c1.button("↺ Reset ke data demo"):
    st.session_state.base = DEMO_DATA.copy()
    st.session_state.editor_v += 1
if c2.button("🗑 Kosongkan tabel"):
    st.session_state.base = empty_table()
    st.session_state.editor_v += 1

# ---------- Editor ----------
st.subheader("1. Data alternatif")
col_cfg = {NAME_COL: st.column_config.TextColumn("Alternatif", help="Nama/lokasi alternatif", width="medium")}
for c in CRITERIA:
    rng = {"min_value": c.min_val}
    if c.max_val is not None:
        rng["max_value"] = c.max_val
    col_cfg[c.kode] = st.column_config.NumberColumn(
        f"{c.kode} {c.nama} ({c.satuan}) · {c.tipe}",
        help=f"{c.tipe}: {'semakin besar semakin baik' if c.tipe == 'Benefit' else 'semakin kecil semakin baik'}. Satuan: {c.satuan}.",
        format="%.3f",
        step=0.001,
        **rng,
    )

edited = st.data_editor(
    st.session_state.base,
    column_config=col_cfg,
    num_rows="dynamic",
    width="stretch",
    hide_index=True,
    key=f"editor_{st.session_state.editor_v}",
)
st.caption("Klik baris kosong paling bawah untuk menambah alternatif. Pilih baris lalu tekan Delete untuk menghapus. Gunakan satu jenis satuan per kolom.")

# ---------- Validasi & hitung ----------
clean, errors = clean_input(edited)
if errors:
    st.warning("Perbaiki dulu data berikut:\n\n" + "\n".join(f"- {e}" for e in errors))
    st.stop()

out = evaluate(clean)
hasil = out["hasil"]
best = hasil.iloc[0]

# ---------- Hasil ----------
st.subheader("2. Hasil peringkat")
tied = hasil[hasil["Peringkat"] == 1][NAME_COL].tolist()
if len(tied) > 1:
    st.success(f"Rekomendasi (nilai sama): **{', '.join(tied)}** dengan V(x) = {best['V(x)']:.4f}")
else:
    st.success(f"Rekomendasi terbaik: **{best[NAME_COL]}** dengan V(x) = {best['V(x)']:.4f}")

left, right = st.columns([1, 1.4])
with left:
    styled = hasil.style.format({"V(x)": "{:.4f}"}).apply(
        lambda r: ["background-color: #C6EFCE; font-weight: bold" if r["Peringkat"] == 1 else "" for _ in r], axis=1
    )
    st.dataframe(styled, hide_index=True, width="stretch")
    st.download_button("⬇ Unduh hasil (CSV)", hasil.to_csv(index=False).encode("utf-8"), "hasil_maut.csv", "text/csv")
with right:
    chart_df = hasil.assign(Terbaik=hasil["Peringkat"] == 1)
    chart = (
        alt.Chart(chart_df)
        .mark_bar()
        .encode(
            x=alt.X("V(x):Q", title="Nilai evaluasi total V(x)", scale=alt.Scale(domain=[0, 1])),
            y=alt.Y(f"{NAME_COL}:N", sort="-x", title=None),
            color=alt.condition(alt.datum.Terbaik, alt.value("#2E7D32"), alt.value("#2E75B6")),
            tooltip=[NAME_COL, alt.Tooltip("V(x):Q", format=".4f"), "Peringkat"],
        )
        .properties(height=max(120, 40 * len(chart_df)))
    )
    st.altair_chart(chart, width="stretch")

# ---------- Detail ----------
st.subheader("3. Detail perhitungan")
t1, t2, t3 = st.tabs(["Normalisasi", "Kontribusi berbobot", "Rumus"])
fmt = {c: "{:.4f}" for c in CODES}
with t1:
    st.caption("Nilai utilitas 0–1 per kriteria. Benefit: (x − min)/(max − min). Cost: (max − x)/(max − min).")
    st.dataframe(out["normalisasi"].style.format(fmt).apply(_shade, subset=CODES),
                 hide_index=True, width="stretch")
with t2:
    st.caption("Nilai normalisasi × bobot. Jumlah satu baris = V(x).")
    kon = out["kontribusi"].copy()
    kon["V(x)"] = kon[CODES].sum(axis=1)
    st.dataframe(kon.style.format({**fmt, "V(x)": "{:.4f}"}), hide_index=True, width="stretch")
with t3:
    st.latex(r"W_k = \frac{1}{m}\sum_{i=k}^{m}\frac{1}{i}")
    st.latex(r"U(x)=\frac{x-x^-}{x^+-x^-}\quad(\text{Benefit}),\qquad U(x)=\frac{x^+-x}{x^+-x^-}\quad(\text{Cost})")
    st.latex(r"V(x)=\sum_{j=1}^{n}W_j\cdot U_{ij}")
    st.caption("Jika semua alternatif bernilai sama pada satu kriteria (x⁺ = x⁻), utilitas kriteria itu dianggap 0.")