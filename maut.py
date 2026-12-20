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
NAME_COL = "Alternatif"
DEFAULT_RAW_WEIGHTS = np.array([c.bobot_awal for c in CRITERIA], dtype=float)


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


def evaluate(clean: pd.DataFrame, weights: np.ndarray | None = None) -> dict[str, pd.DataFrame]:
    """Hitung min/max, normalisasi, kontribusi berbobot, V(x), dan peringkat (data harus sudah valid)."""
    w = WEIGHTS if weights is None else np.asarray(weights, dtype=float)
    X = clean[CODES].to_numpy(float)
    mn, mx = X.min(axis=0), X.max(axis=0)
    span = mx - mn
    is_cost = np.array([c.tipe == "Cost" for c in CRITERIA])

    safe = np.where(span == 0, 1.0, span)            # hindari pembagian nol
    benefit = (X - mn) / safe
    cost = (mx - X) / safe
    N = np.where(is_cost, cost, benefit)
    N[:, span == 0] = 0.0                            # kolom konstan -> 0 (sama dgn template Excel)

    contrib = N * w
    V = contrib.sum(axis=1)
    rank = pd.Series(V).rank(ascending=False, method="min").astype(int).to_numpy()

    names = clean[NAME_COL].to_numpy()
    min_max_df = pd.DataFrame(
        [
            ["Nilai Min", *mn.tolist()],
            ["Nilai Max", *mx.tolist()],
        ],
        columns=[NAME_COL] + CODES,
    )
    norm_df = pd.DataFrame(N, columns=CODES).assign(**{NAME_COL: names})[[NAME_COL] + CODES]
    contrib_df = pd.DataFrame(contrib, columns=CODES).assign(**{NAME_COL: names})[[NAME_COL] + CODES]
    result = pd.DataFrame({NAME_COL: names, "V(x)": V, "Peringkat": rank})
    result = result.sort_values(["Peringkat", NAME_COL]).reset_index(drop=True)
    return {"min_max": min_max_df, "normalisasi": norm_df, "kontribusi": contrib_df, "hasil": result}
