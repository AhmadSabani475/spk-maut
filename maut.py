"""Logika perhitungan MAUT (tanpa Streamlit) agar mudah dites.

Alur perhitungan mengikuti template Excel:
1. Kriteria dan Bobot Awal (dapat diubah dari antarmuka Streamlit)
2. Normalisasi Bobot: W_j = w_j / sum(w_i)
3. Matriks Keputusan & Nilai Min / Max
4. Normalisasi Matriks Keputusan (utilitas linear 0–1)
5. Evaluasi Total V(x) & Peringkat
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Criterion:
    kode: str
    nama: str
    tipe: str          # "Benefit" atau "Cost"
    satuan: str
    bobot_awal: float
    min_val: float = 0.0
    max_val: float | None = None


CRITERIA: tuple[Criterion, ...] = (
    Criterion("C1", "Potensi Pasar & Keramaian", "Benefit", "Jiwa/km² atau skor 1–5", 5.0),
    Criterion("C2", "Aksesibilitas & Lalu Lintas", "Benefit", "Kendaraan/jam atau skor 1–5", 4.0),
    Criterion("C3", "Biaya Sewa & Operasional", "Cost", "juta Rp/tahun", 3.0),
    Criterion("C4", "Kelayakan, Luas & Fasilitas", "Benefit", "m² atau skor 1–5", 3.0),
    Criterion("C5", "Kedekatan Fasilitas Umum", "Cost", "km", 2.0),
    Criterion("C6", "Jumlah Kompetitor", "Cost", "Unit usaha", 2.0),
    Criterion("C7", "Keamanan & Risiko Lingkungan", "Benefit", "Skor 1–5", 1.0, 1.0, 5.0),
)

CODES = [c.kode for c in CRITERIA]
QUANT_CODES = [c.kode for c in CRITERIA if c.kode != "C7"]
NAME_COL = "Alternatif"
DEFAULT_RAW_WEIGHTS = np.array([c.bobot_awal for c in CRITERIA], dtype=float)

# Label kategori skor 1..5 (indeks 0 = Skor 1, indeks 4 = Skor 5)
SCORE_LABELS: dict[str, tuple[str, str, str, str, str]] = {
    "C1": ("Sangat Buruk", "Buruk", "Sedang", "Bagus", "Sangat Bagus"),
    "C2": ("Sangat Buruk", "Buruk", "Sedang", "Bagus", "Sangat Bagus"),
    "C3": ("Sangat Mahal", "Mahal", "Sedang", "Murah", "Sangat Murah"),
    "C4": ("Sangat Buruk", "Buruk", "Sedang", "Bagus", "Sangat Bagus"),
    "C5": ("Sangat Jauh", "Jauh", "Sedang", "Dekat", "Sangat Dekat"),
    "C6": ("Sangat Banyak", "Banyak", "Sedang", "Sedikit", "Sangat Sedikit"),
}

# Rubrik penilaian kualitatif C7 (Keamanan & Risiko Lingkungan)
C7_RUBRIC: list[dict[str, object]] = [
    {
        "Skor": 5,
        "Kategori Kecocokan": "Sangat Bagus",
        "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)": (
            "Lingkungan sangat aman (tersedia pengamanan/CCTV, minim kriminalitas) dan bebas banjir."
        ),
    },
    {
        "Skor": 4,
        "Kategori Kecocokan": "Bagus",
        "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)": (
            "Lingkungan aman dan tidak pernah mengalami banjir."
        ),
    },
    {
        "Skor": 3,
        "Kategori Kecocokan": "Sedang",
        "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)": (
            "Keamanan cukup terjaga, sesekali terjadi genangan air ringan saat hujan deras."
        ),
    },
    {
        "Skor": 2,
        "Kategori Kecocokan": "Buruk",
        "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)": (
            "Lingkungan kurang aman atau cukup sering tergenang banjir."
        ),
    },
    {
        "Skor": 1,
        "Kategori Kecocokan": "Sangat Buruk",
        "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)": (
            "Lingkungan rawan gangguan keamanan dan sering terdampak banjir."
        ),
    },
]


def _fmt_num(val: float) -> str:
    """Format angka ringkas (tanpa nol berlebih dan tanpa galat float)."""
    if abs(val) < 1e-12:
        return "0"
    if abs(val - round(val)) < 1e-9:
        return f"{int(round(val))}"
    s = f"{val:.4f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def normalize_weights(raw_weights: np.ndarray | list[float]) -> np.ndarray:
    """Normalisasi bobot awal sehingga total tepat 1."""
    w = np.asarray(raw_weights, dtype=float)
    total = float(w.sum())
    if total <= 0:
        raise ValueError("Total bobot awal harus lebih dari 0.")
    return w / total


WEIGHTS = normalize_weights(DEFAULT_RAW_WEIGHTS)


def criteria_table(raw_weights: np.ndarray | list[float] | None = None) -> pd.DataFrame:
    """Tabel kriteria & bobot awal (Langkah 1)."""
    w = DEFAULT_RAW_WEIGHTS if raw_weights is None else np.asarray(raw_weights, dtype=float)
    return pd.DataFrame(
        {
            "Kode": CODES,
            "Nama Kriteria": [c.nama for c in CRITERIA],
            "Tipe": [c.tipe for c in CRITERIA],
            "Satuan": [c.satuan for c in CRITERIA],
            "Bobot Awal": w,
        }
    )


def clean_weights(df: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Validasi kolom Bobot Awal dari editor Streamlit."""
    errors: list[str] = []
    vals = pd.to_numeric(df["Bobot Awal"], errors="coerce").to_numpy(dtype=float)

    for i, c in enumerate(CRITERIA):
        if np.isnan(vals[i]):
            errors.append(f"Bobot awal {c.kode} belum diisi.")
        elif vals[i] < 0:
            errors.append(f"Bobot awal {c.kode} tidak boleh negatif.")

    if not errors and float(vals.sum()) <= 0:
        errors.append("Total bobot awal harus lebih dari 0.")

    return vals, errors


def weight_normalization_table(raw_weights: np.ndarray | list[float] | None = None) -> pd.DataFrame:
    """Tabel normalisasi bobot (Langkah 2)."""
    w = DEFAULT_RAW_WEIGHTS if raw_weights is None else np.asarray(raw_weights, dtype=float)
    norm = normalize_weights(w)
    return pd.DataFrame(
        {
            "Kode": CODES,
            "Nama Kriteria": [c.nama for c in CRITERIA],
            "Bobot Awal": w,
            "Bobot Ternormalisasi": norm,
        }
    )


# Data demo (5 alternatif kawasan Purwakarta dari template Excel). C3 dalam juta rupiah per tahun.
DEMO_DATA = pd.DataFrame(
    [
        ["Kawasan Jl. Veteran (Ciseureh)",                4200, 1450, 85, 160, 0.5, 4, 4],
        ["Kawasan Jl. RE Martadinata (Nagri Tengah)",     3800, 1200, 65, 140, 0.8, 3, 5],
        ["Kawasan Jl. Ibrahim Singadilaga (Nagri Kaler)", 4800, 1600, 55,  90, 0.3, 6, 3],
        ["Kawasan Jl. Raya Bungursari",                   3100,  950, 45, 180, 1.5, 2, 4],
        ["Kawasan Jl. Raya Sadang (Ciwareng)",            4500, 1350, 75, 150, 0.4, 2, 5],
    ],
    columns=[NAME_COL] + CODES,
).astype({c: float for c in CODES})


def empty_table() -> pd.DataFrame:
    df = pd.DataFrame({NAME_COL: pd.Series(dtype="object")})
    for c in CODES:
        df[c] = pd.Series(dtype="float64")
    return df


def clean_input(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Buang baris kosong total, lalu validasi. Mengembalikan (data_bersih, daftar_error)."""
    errors: list[str] = []
    d = df.copy()
    d[NAME_COL] = d[NAME_COL].astype("object").where(d[NAME_COL].notna(), "").astype(str).str.strip()
    for c in CODES:
        d[c] = pd.to_numeric(d[c], errors="coerce")

    blank = (d[NAME_COL] == "") & d[CODES].isna().all(axis=1)
    d = d[~blank].reset_index(drop=True)

    for i, row in d.iterrows():
        label = row[NAME_COL] or f"baris ke-{i + 1}"
        if row[NAME_COL] == "":
            errors.append(f"Baris ke-{i + 1}: nama alternatif belum diisi.")
        missing = [c for c in CODES if pd.isna(row[c])]
        if missing:
            errors.append(f"{label}: nilai {', '.join(missing)} belum diisi.")
        for crit in CRITERIA:
            v = row[crit.kode]
            if pd.isna(v):
                continue
            if v < crit.min_val or (crit.max_val is not None and v > crit.max_val):
                rng = f"{crit.min_val:g}–{crit.max_val:g}" if crit.max_val is not None else f"≥ {crit.min_val:g}"
                errors.append(f"{label}: {crit.kode} harus dalam rentang {rng}.")

    dup = d[NAME_COL][d[NAME_COL] != ""]
    for name in dup[dup.duplicated()].unique():
        errors.append(f"Nama alternatif ganda: “{name}”.")
    if len(d) < 2:
        errors.append("Minimal 2 alternatif diperlukan untuk perbandingan.")
    return d, errors


def compute_scale_info(clean: pd.DataFrame) -> dict[str, object]:
    """Hitung min/max, interval (Xmax - Xmin)/5, rentang skor 1–5, dan matriks konversi C1–C7."""
    X = clean[CODES].to_numpy(float)
    mn_all, mx_all = X.min(axis=0), X.max(axis=0)
    min_max_df = pd.DataFrame(
        [
            ["Nilai Min", *mn_all.tolist()],
            ["Nilai Max", *mx_all.tolist()],
        ],
        columns=[NAME_COL] + CODES,
    )

    summary_rows: list[dict[str, object]] = []
    scale_ranges: list[dict[str, object]] = []
    scale_matrix = pd.DataFrame({NAME_COL: clean[NAME_COL].to_numpy()})

    for j, c in enumerate(CRITERIA):
        col_vals = X[:, j]
        if c.kode not in QUANT_CODES:
            scale_matrix[c.kode] = col_vals
            continue

        mn = float(mn_all[j])
        mx = float(mx_all[j])
        span = mx - mn
        interval = span / 5.0
        is_cost = c.tipe == "Cost"
        labels = SCORE_LABELS[c.kode]

        all_int = bool(np.all(np.isclose(col_vals, np.round(col_vals), atol=1e-9)))
        is_discrete_five = all_int and abs(span - 4.0) < 1e-9

        if abs(span) < 1e-12:
            interval_label = "0 (semua nilai sama)"
        elif is_discrete_five:
            interval_label = f"({_fmt_num(mx)} - {_fmt_num(mn)})/5 = {_fmt_num(interval)} ≈ 1"
        else:
            interval_label = f"({_fmt_num(mx)} - {_fmt_num(mn)})/5 = {_fmt_num(interval)}"

        summary_rows.append(
            {
                "Kode": c.kode,
                "Nama Kriteria": c.nama,
                "Tipe": c.tipe,
                "Satuan": c.satuan,
                "Min (Xmin)": _fmt_num(mn),
                "Max (Xmax)": _fmt_num(mx),
                "Lebar Interval (i)": interval_label,
            }
        )

        # Susun 5 rentang skor 1..5
        items: list[dict[str, object]] = []
        if abs(span) < 1e-12:
            for skor in ([5, 4, 3, 2, 1] if is_cost else [1, 2, 3, 4, 5]):
                items.append(
                    {
                        "skor": skor,
                        "kategori": labels[skor - 1],
                        "rentang": f"{_fmt_num(mn)} (konstan)" if skor == 3 else "-",
                    }
                )
        elif is_discrete_five:
            for k in range(5):
                skor = (5 - k) if is_cost else (k + 1)
                val_k = mn + k
                items.append(
                    {
                        "skor": skor,
                        "kategori": labels[skor - 1],
                        "rentang": f"{_fmt_num(val_k)}",
                    }
                )
        else:
            for k in range(5):
                skor = (5 - k) if is_cost else (k + 1)
                lo = mn + k * interval
                hi = mn + (k + 1) * interval
                rentang = f"{_fmt_num(lo)} – {_fmt_num(hi)}" if k == 0 else f"> {_fmt_num(lo)} – {_fmt_num(hi)}"
                items.append(
                    {
                        "skor": skor,
                        "kategori": labels[skor - 1],
                        "rentang": rentang,
                    }
                )

        scale_ranges.append(
            {
                "kode": c.kode,
                "nama": c.nama,
                "tipe": c.tipe,
                "satuan": c.satuan,
                "interval": interval,
                "interval_label": interval_label,
                "items": items,
            }
        )

        # Konversi setiap nilai alternatif ke skor 1..5
        scores: list[int] = []
        tol = 1e-12 * max(1.0, abs(mx))
        for v in col_vals:
            if abs(span) < 1e-12:
                scores.append(3)
                continue
            if is_discrete_five:
                k_bin = int(np.clip(round(float(v) - mn), 0, 4))
            else:
                k_bin = 4
                for k in range(4):
                    if float(v) <= mn + (k + 1) * interval + tol:
                        k_bin = k
                        break
            scores.append((5 - k_bin) if is_cost else (k_bin + 1))

        scale_matrix[c.kode] = np.array(scores, dtype=int)

    scale_summary_df = pd.DataFrame(summary_rows)
    return {
        "min_max": min_max_df,
        "scale_summary": scale_summary_df,
        "scale_ranges": scale_ranges,
        "scale_matrix": scale_matrix,
    }


def evaluate(
    clean: pd.DataFrame,
    weights: np.ndarray | None = None,
    scale_codes: set[str] | list[str] | None = None,
) -> dict[str, object]:
    """Hitung min/max, skala 1–5, normalisasi, kontribusi berbobot, V(x), dan peringkat."""
    w = WEIGHTS if weights is None else np.asarray(weights, dtype=float)
    scale_info = compute_scale_info(clean)
    scale_matrix: pd.DataFrame = scale_info["scale_matrix"]  # type: ignore[assignment]
    active_scale = sorted(set(scale_codes or ()) & set(QUANT_CODES))
    active_set = set(active_scale)

    X_eval = np.zeros((len(clean), len(CODES)), dtype=float)
    effective_is_cost = np.zeros(len(CODES), dtype=bool)
    for j, c in enumerate(CRITERIA):
        if c.kode in active_set:
            # Cost yang sudah dikonversi ke skala kecocokan (5 = terbaik) diproses sebagai Benefit.
            X_eval[:, j] = scale_matrix[c.kode].to_numpy(float)
            effective_is_cost[j] = False
        else:
            X_eval[:, j] = clean[c.kode].to_numpy(float)
            effective_is_cost[j] = c.tipe == "Cost"

    mn, mx = X_eval.min(axis=0), X_eval.max(axis=0)
    span = mx - mn

    safe = np.where(span == 0, 1.0, span)            # hindari pembagian nol
    benefit = (X_eval - mn) / safe
    cost = (mx - X_eval) / safe
    N = np.where(effective_is_cost, cost, benefit)
    N[:, span == 0] = 0.0                            # kolom konstan -> 0 (sama dgn template Excel)

    contrib = N * w
    V = contrib.sum(axis=1)
    rank = pd.Series(V).rank(ascending=False, method="min").astype(int).to_numpy()

    names = clean[NAME_COL].to_numpy()
    norm_df = pd.DataFrame(N, columns=CODES).assign(**{NAME_COL: names})[[NAME_COL] + CODES]
    contrib_df = pd.DataFrame(contrib, columns=CODES).assign(**{NAME_COL: names})[[NAME_COL] + CODES]
    result = pd.DataFrame({NAME_COL: names, "V(x)": V, "Peringkat": rank})
    result = result.sort_values(["Peringkat", NAME_COL]).reset_index(drop=True)
    return {
        "min_max": scale_info["min_max"],
        "scale_summary": scale_info["scale_summary"],
        "scale_ranges": scale_info["scale_ranges"],
        "scale_matrix": scale_matrix,
        "scale_codes": active_scale,
        "normalisasi": norm_df,
        "kontribusi": contrib_df,
        "hasil": result,
    }


def build_conclusion(norm_weights: np.ndarray, out: dict[str, pd.DataFrame]) -> dict[str, object]:
    """Susun kesimpulan dinamis berdasarkan hasil peringkat, bobot, dan kontribusi kriteria."""
    hasil = out["hasil"]
    kontribusi = out["kontribusi"]
    n_alt = len(hasil)
    best = hasil.iloc[0]
    best_name = str(best[NAME_COL])
    best_v = float(best["V(x)"])
    tied = hasil[hasil["Peringkat"] == 1][NAME_COL].astype(str).tolist()
    worst = hasil.iloc[-1]

    if len(tied) > 1:
        ringkasan = (
            f"Berdasarkan metode MAUT terhadap {n_alt} alternatif lokasi dan {len(CRITERIA)} kriteria, "
            f"terdapat {len(tied)} alternatif dengan nilai tertinggi sama pada Peringkat 1 "
            f"({', '.join(tied)}) dengan V(x) = {best_v:.4f}."
        )
    else:
        second = hasil.iloc[1]
        second_name = str(second[NAME_COL])
        second_v = float(second["V(x)"])
        gap = best_v - second_v
        ringkasan = (
            f"Berdasarkan metode MAUT terhadap {n_alt} alternatif lokasi dan {len(CRITERIA)} kriteria, "
            f"{best_name} merupakan lokasi paling direkomendasikan dengan nilai evaluasi total tertinggi "
            f"V(x) = {best_v:.4f} (Peringkat 1), unggul {gap:.4f} poin dari Peringkat 2 ({second_name}, "
            f"V(x) = {second_v:.4f})."
        )

    poin: list[str] = []

    # 1. Kriteria paling berpengaruh berdasarkan bobot ternormalisasi
    w_arr = np.asarray(norm_weights, dtype=float)
    top_w_idx = np.argsort(w_arr)[::-1][:2]
    top_w_text = " dan ".join(
        f"{CRITERIA[i].kode} {CRITERIA[i].nama} ({w_arr[i] * 100:.1f}%)" for i in top_w_idx
    )
    poin.append(f"Kriteria paling berpengaruh: {top_w_text}.")

    # 2. Keunggulan utama alternatif terpilih dari kontribusi berbobot
    best_row = kontribusi[kontribusi[NAME_COL] == best_name].iloc[0]
    contrib_items = sorted(
        [(c.kode, c.nama, float(best_row[c.kode])) for c in CRITERIA],
        key=lambda x: x[2],
        reverse=True,
    )
    positive_top = [item for item in contrib_items if item[2] > 0][:3]
    if positive_top:
        contrib_text = ", ".join(f"{kode} {nama} ({val:.4f})" for kode, nama, val in positive_top)
        poin.append(f"Keunggulan utama {best_name}: kontribusi terbesar berasal dari {contrib_text}.")
    else:
        poin.append("Keunggulan utama: seluruh alternatif memiliki nilai utilitas sama (0.0000) pada semua kriteria.")

    # 3. Perbandingan peringkat terendah
    if int(worst["Peringkat"]) != 1:
        poin.append(
            f"Perbandingan peringkat terendah: {worst[NAME_COL]} memperoleh nilai terendah "
            f"dengan V(x) = {float(worst['V(x)']):.4f} (Peringkat {int(worst['Peringkat'])})."
        )

    # 4. Rekomendasi tindak lanjut
    if len(tied) > 1:
        poin.append(
            "Rekomendasi tindak lanjut: lakukan survei lapangan dan pertimbangkan faktor non-teknis "
            f"untuk menentukan pilihan akhir di antara {', '.join(tied)}."
        )
    else:
        second_name = str(hasil.iloc[1][NAME_COL])
        poin.append(
            f"Rekomendasi tindak lanjut: prioritaskan {best_name} untuk validasi lapangan, "
            f"dengan {second_name} (Peringkat 2) sebagai alternatif cadangan utama."
        )

    scale_codes = out.get("scale_codes") or []
    if set(scale_codes) == set(QUANT_CODES):
        poin.append(
            "Mode perhitungan aktif: menggunakan Skor Konversi Skala 1–5 untuk seluruh kriteria (C1–C7); "
            "kriteria Cost yang sudah dibalik (5 = terbaik) diproses sebagai Benefit pada normalisasi MAUT."
        )
    elif scale_codes:
        poin.append(
            f"Mode skala aktif: kriteria {', '.join(scale_codes)} menggunakan skor konversi skala 1–5 "
            "(kriteria Cost yang sudah dibalik diproses sebagai Benefit pada normalisasi MAUT)."
        )

    return {"ringkasan": ringkasan, "poin": poin}
