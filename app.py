import altair as alt
import pandas as pd
import streamlit as st

from maut import (
    C7_RUBRIC,
    CODES,
    CRITERIA,
    DEFAULT_RAW_WEIGHTS,
    DEMO_DATA,
    NAME_COL,
    QUANT_CODES,
    build_conclusion,
    clean_input,
    clean_weights,
    compute_scale_info,
    criteria_table,
    empty_table,
    evaluate,
    normalize_weights,
    weight_normalization_table,
)
from pdf_report import build_pdf_report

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


def _highlight_last_row(df: pd.DataFrame) -> pd.DataFrame:
    """Beri sorotan abu-abu lembut dan tebal pada baris terakhir (Total)."""
    styles = pd.DataFrame("", index=df.index, columns=df.columns)
    styles.iloc[-1, :] = "background-color: #E8EEF5; color: #111111; font-weight: bold"
    return styles


# ---------- Session state ----------
if "criteria_base" not in st.session_state:
    st.session_state.criteria_base = criteria_table()
    st.session_state.weight_v = 0

if "base" not in st.session_state:
    st.session_state.base = DEMO_DATA.copy()
    st.session_state.editor_v = 0

# ---------- Header ----------
st.title("📍 SPK Penentuan Lokasi Toko/Cabang Baru")
st.write(
    "Metode **Multi-Attribute Utility Theory (MAUT)** dengan alur perhitungan bertahap "
    "mengikuti template Excel: **Bobot Awal → Normalisasi Bobot → Matriks Keputusan (Min/Max) → "
    "Normalisasi Matriks → Evaluasi Total V(x) & Peringkat**."
)

# ---------- Langkah 1: Kriteria & Bobot Awal ----------
st.subheader("1. Kriteria dan Bobot")
w_btn, _ = st.columns([2, 5])
if w_btn.button("↺ Reset bobot awal"):
    st.session_state.criteria_base = criteria_table(DEFAULT_RAW_WEIGHTS)
    st.session_state.weight_v += 1

edited_criteria = st.data_editor(
    st.session_state.criteria_base,
    disabled=["Kode", "Nama Kriteria", "Tipe", "Satuan"],
    hide_index=True,
    width="stretch",
    key=f"weight_editor_{st.session_state.weight_v}",
    column_config={
        "Bobot Awal": st.column_config.NumberColumn(
            "Bobot Awal",
            help="Ubah bobot awal tiap kriteria (≥ 0). Akan dinormalisasi otomatis pada langkah 2.",
            min_value=0.0,
            step=1.0,
            format="%g",
        )
    },
)

raw_w, w_errors = clean_weights(edited_criteria)
if w_errors:
    st.warning("Perbaiki dulu bobot berikut:\n\n" + "\n".join(f"- {e}" for e in w_errors))
    st.stop()

norm_w = normalize_weights(raw_w)
st.caption(f"Total Bobot Awal: **{raw_w.sum():g}**")

# ---------- Sidebar: ringkasan alur & bobot aktif ----------
with st.sidebar:
    st.header("Alur Perhitungan")
    st.markdown(
        "1. Kriteria dan Bobot Awal\n"
        "2. Normalisasi Bobot\n"
        "3. Matriks Keputusan & Min/Max\n"
        "3b. Skala Skor 1–5 & Rubrik C7\n"
        "4. Normalisasi Matriks Keputusan\n"
        "5. Evaluasi Total V(x) & Peringkat\n"
        "6. Kesimpulan"
    )
    st.divider()
    st.subheader("Bobot Aktif")
    bobot_df = pd.DataFrame(
        {
            "Kode": CODES,
            "Tipe": [c.tipe for c in CRITERIA],
            "Bobot": norm_w,
        }
    )
    st.dataframe(
        bobot_df,
        hide_index=True,
        width="stretch",
        column_config={
            "Bobot": st.column_config.ProgressColumn(
                "Bobot",
                format="percent",
                min_value=0.0,
                max_value=float(norm_w.max()),
            )
        },
    )
    st.caption(f"Total bobot ternormalisasi: {norm_w.sum():.2f}")
    st.divider()
    sidebar_pdf = st.empty()

# ---------- Langkah 2: Normalisasi Bobot ----------
st.subheader("2. Normalisasi Bobot")
w_left, w_right = st.columns([1.6, 1])
with w_left:
    w_df = weight_normalization_table(raw_w)
    total_row = pd.DataFrame(
        [
            {
                "Kode": "",
                "Nama Kriteria": "Total",
                "Bobot Awal": float(raw_w.sum()),
                "Bobot Ternormalisasi": float(norm_w.sum()),
            }
        ]
    )
    w_display = pd.concat([w_df, total_row], ignore_index=True)
    w_styled = w_display.style.format(
        {"Bobot Awal": "{:g}", "Bobot Ternormalisasi": "{:.2f}"}
    ).apply(_highlight_last_row, axis=None)
    st.dataframe(w_styled, hide_index=True, width="stretch")

with w_right:
    with st.container(border=True):
        st.markdown("**Rumus Normalisasi Bobot**")
        st.latex(r"W_j = \frac{w_j}{\sum_{i=1}^{n} w_i}")
        st.caption(
            "Setiap bobot awal dibagi dengan total seluruh bobot awal "
            f"({raw_w.sum():g}) sehingga jumlah bobot ternormalisasi tepat 1,00."
        )

# ---------- Langkah 3: Matriks Keputusan & Nilai Min / Max ----------
st.subheader("3. Matriks Keputusan")
c1, c2, _ = st.columns([2, 2, 4])
if c1.button("↺ Reset ke data demo"):
    st.session_state.base = DEMO_DATA.copy()
    st.session_state.editor_v += 1
if c2.button("🗑 Kosongkan tabel"):
    st.session_state.base = empty_table()
    st.session_state.editor_v += 1

col_cfg = {NAME_COL: st.column_config.TextColumn("Alternatif", help="Nama/lokasi alternatif", width="medium")}
for c in CRITERIA:
    rng = {"min_value": c.min_val}
    if c.max_val is not None:
        rng["max_value"] = c.max_val
    col_cfg[c.kode] = st.column_config.NumberColumn(
        f"{c.kode} ({c.tipe})",
        help=f"{c.nama} — {c.tipe}: {'semakin besar semakin baik' if c.tipe == 'Benefit' else 'semakin kecil semakin baik'}. Satuan: {c.satuan}.",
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

# Validasi & hitung
clean, errors = clean_input(edited)
if errors:
    st.warning("Perbaiki dulu data berikut:\n\n" + "\n".join(f"- {e}" for e in errors))
    st.stop()

scale_info = compute_scale_info(clean)

st.markdown("**Nilai Min & Nilai Max**")
mm_fmt = {c: "{:g}" for c in CODES}
mm_styled = scale_info["min_max"].style.format(mm_fmt).apply(
    lambda _: ["background-color: #E8EEF5; color: #111111; font-weight: bold" for _ in scale_info["min_max"].columns],
    axis=1,
)
st.dataframe(mm_styled, hide_index=True, width="stretch")

# ---------- Langkah 3b: Perhitungan Skala Skor 1–5 & Rubrik C7 ----------
st.subheader("3b. Perhitungan Skala Skor 1–5 & Rubrik Penilaian")
with st.container(border=True):
    st.latex(r"i = \frac{X_{\max} - X_{\min}}{5}")
    st.caption(
        "**Benefit (C1, C2, C4):** nilai terkecil = Skor 1 (Sangat Buruk), terbesar = Skor 5 (Sangat Bagus). "
        "**Cost (C3, C5, C6):** nilai terkecil = Skor 5 (terbaik), terbesar = Skor 1 (terburuk). "
        "Jika sebuah kriteria Cost dicentang memakai **Skor 1–5**, normalisasi MAUT otomatis memprosesnya "
        "sebagai **Benefit** agar tidak terbalik dua kali. **C7** menggunakan rubrik kualitatif."
    )

mode_skala = st.radio(
    "Mode nilai untuk perhitungan MAUT:",
    options=["Nilai Asli (Kuantitatif C1–C6 + Skor C7)", "Skor Konversi Skala 1–5 (C1–C7)"],
    horizontal=True,
    key="mode_skala",
)
use_scale_all = mode_skala.startswith("Skor Konversi")
active_scale = QUANT_CODES if use_scale_all else []

st.dataframe(scale_info["scale_summary"], hide_index=True, width="stretch")

out = evaluate(clean, norm_w, active_scale)
pdf_bytes = build_pdf_report(raw_w, norm_w, clean, out)
sidebar_pdf.download_button(
    "📄 Cetak / Unduh Laporan PDF",
    data=pdf_bytes,
    file_name="laporan_spk_maut.pdf",
    mime="application/pdf",
    type="primary",
    width="stretch",
    key="download_pdf_sidebar",
)

with st.expander("Lihat rincian rentang Skor 1–5 per kriteria (C1–C6)"):
    r_cols = st.columns(2)
    for idx, info in enumerate(out["scale_ranges"]):
        with r_cols[idx % 2]:
            with st.container(border=True):
                st.markdown(f"**{info['kode']} — {info['nama']}**  \n`{info['tipe']} | i = {info['interval_label'].split('=')[-1].strip() if '=' in info['interval_label'] else info['interval_label']}`")
                lines = [
                    f"- **Skor {it['skor']}** ({it['kategori']}): {it['rentang']} {info['satuan'].split('atau')[0].strip()}"
                    for it in info["items"]
                ]
                st.markdown("\n".join(lines))

with st.expander("Lihat matriks hasil konversi Skor 1–5 (C1–C7)", expanded=use_scale_all):
    st.caption("Nilai kuantitatif C1–C6 hasil konversi otomatis ke skala 1–5 (C7 menggunakan skor rubrik asli).")
    sm_fmt = {c: "{:.0f}" for c in CODES}
    st.dataframe(out["scale_matrix"].style.format(sm_fmt), hide_index=True, width="stretch")

with st.expander("Lihat rubrik penilaian kualitatif C7 (Keamanan & Risiko Lingkungan)"):
    st.dataframe(pd.DataFrame(C7_RUBRIC), hide_index=True, width="stretch")

# ---------- Langkah 4: Normalisasi Matriks Keputusan ----------
st.subheader("4. Normalisasi Matriks Keputusan")
if use_scale_all:
    st.info(
        "Mode aktif: **Skor Konversi Skala 1–5 (C1–C7)** — seluruh kriteria diproses sebagai Benefit "
        "karena kriteria Cost (C3, C5, C6) sudah dibalik menjadi 5 = terbaik."
    )
with st.container(border=True):
    st.latex(r"U(x)=\frac{x-x^-}{x^+-x^-}\quad(\text{Benefit}),\qquad U(x)=\frac{x^+-x}{x^+-x^-}\quad(\text{Cost})")
    st.caption(
        "Nilai utilitas 0–1 per kriteria. Jika semua alternatif bernilai sama pada satu kriteria "
        "(x⁺ = x⁻), utilitas kriteria tersebut dianggap 0."
    )

norm_fmt = {c: "{:.3f}" for c in CODES}
st.dataframe(
    out["normalisasi"].style.format(norm_fmt).apply(_shade, subset=CODES),
    hide_index=True,
    width="stretch",
)

with st.expander("Lihat rincian kontribusi berbobot (Wⱼ × Uᵢⱼ)"):
    st.caption("Nilai normalisasi × bobot ternormalisasi. Jumlah satu baris = V(x).")
    kon = out["kontribusi"].copy()
    kon["V(x)"] = kon[CODES].sum(axis=1)
    kon_fmt = {c: "{:.4f}" for c in CODES}
    st.dataframe(kon.style.format({**kon_fmt, "V(x)": "{:.4f}"}), hide_index=True, width="stretch")

# ---------- Langkah 5: Evaluasi Total V(x) & Peringkat ----------
st.subheader("5. Evaluasi Total V(x) & Peringkat")
with st.container(border=True):
    st.latex(r"V(x)=\sum_{j=1}^{n}W_j\cdot U_{ij}")

hasil = out["hasil"]
best = hasil.iloc[0]
tied = hasil[hasil["Peringkat"] == 1][NAME_COL].tolist()
if len(tied) > 1:
    st.success(f"Rekomendasi (nilai sama): **{', '.join(tied)}** dengan V(x) = {best['V(x)']:.4f}")
else:
    st.success(f"Rekomendasi terbaik: **{best[NAME_COL]}** dengan V(x) = {best['V(x)']:.4f}")

left, right = st.columns([1.1, 1.3])
with left:
    hasil_display = hasil.rename(columns={"V(x)": "Nilai Evaluasi Total V(x)"})
    styled = hasil_display.style.format({"Nilai Evaluasi Total V(x)": "{:.4f}"}).apply(
        lambda r: ["background-color: #C6EFCE; color: #111111; font-weight: bold" if r["Peringkat"] == 1 else "" for _ in r],
        axis=1,
    )
    st.dataframe(styled, hide_index=True, width="stretch")
    b1, b2 = st.columns(2)
    b1.download_button(
        "📄 Cetak / Unduh PDF",
        data=pdf_bytes,
        file_name="laporan_spk_maut.pdf",
        mime="application/pdf",
        type="primary",
        width="stretch",
        key="download_pdf_main",
    )
    b2.download_button(
        "⬇ Unduh hasil (CSV)",
        data=hasil_display.to_csv(index=False).encode("utf-8"),
        file_name="hasil_maut.csv",
        mime="text/csv",
        width="stretch",
        key="download_csv_main",
    )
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

# ---------- Langkah 6: Kesimpulan ----------
st.subheader("6. Kesimpulan")
kesimpulan = build_conclusion(norm_w, out)
with st.container(border=True):
    st.write(kesimpulan["ringkasan"])
    st.markdown("\n".join(f"- {p}" for p in kesimpulan["poin"]))
