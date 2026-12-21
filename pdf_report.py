"""Generator laporan PDF lengkap (5 langkah) untuk SPK MAUT."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
from fpdf import FPDF

from maut import C7_RUBRIC, CODES, CRITERIA, NAME_COL, build_conclusion


MARGIN_X = 14.0
CONTENT_W = 210.0 - 2 * MARGIN_X  # 182 mm pada kertas A4 portrait

HEADER_FILL = (31, 78, 120)       # #1F4E78
HEADER_TEXT = (255, 255, 255)
ZEBRA_FILL = (248, 250, 252)      # #F8FAFC
TOTAL_FILL = (232, 238, 245)      # #E8EEF5
WIN_FILL = (198, 239, 206)        # #C6EFCE
WIN_BORDER = (46, 125, 50)        # #2E7D32
BAR_OTHER = (46, 117, 182)        # #2E75B6
BAR_TRACK = (238, 242, 246)       # #EEF2F6
TEXT_DARK = (17, 17, 17)
TEXT_MUTED = (90, 100, 115)
GRID_COLOR = (205, 213, 224)


def _safe_text(val: object) -> str:
    """Konversi teks ke Latin-1 aman untuk font inti Helvetica fpdf2."""
    text = str(val)
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u201c": '"',
        "\u201d": '"',
        "\u2018": "'",
        "\u2019": "'",
        "\u2265": ">=",
        "\u2264": "<=",
        "\u00b7": "-",
        "\u2212": "-",
        "\u2211": "Sigma",
        "\u207a": "+",
        "\u207b": "-",
        "\u2248": "~",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _shade_rgb(v: float) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """Gradasi putih -> biru untuk nilai normalisasi 0-1 (sama dgn UI)."""
    clamped = max(0.0, min(1.0, float(v)))
    r = int(255 + (46 - 255) * clamped)
    g = int(255 + (117 - 255) * clamped)
    b = int(255 + (182 - 255) * clamped)
    txt = (255, 255, 255) if clamped > 0.6 else TEXT_DARK
    return (r, g, b), txt


class _ReportPDF(FPDF):
    def __init__(self, timestamp: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.timestamp = timestamp
        self.set_margins(MARGIN_X, 15.0, MARGIN_X)
        self.set_auto_page_break(auto=True, margin=16.0)
        self.alias_nb_pages()

    def header(self) -> None:
        if self.page_no() <= 1:
            return
        self.set_font("Helvetica", "B", 8.5)
        self.set_text_color(*HEADER_FILL)
        self.cell(CONTENT_W, 5.0, _safe_text("SPK Lokasi Toko/Cabang Baru (MAUT)"), align="L")
        self.ln(5.5)
        self.set_draw_color(*GRID_COLOR)
        self.set_line_width(0.25)
        self.line(MARGIN_X, self.get_y(), MARGIN_X + CONTENT_W, self.get_y())
        self.ln(4.0)

    def footer(self) -> None:
        self.set_y(-12.0)
        self.set_draw_color(*GRID_COLOR)
        self.set_line_width(0.2)
        self.line(MARGIN_X, self.get_y(), MARGIN_X + CONTENT_W, self.get_y())
        self.ln(1.5)
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(*TEXT_MUTED)
        self.cell(CONTENT_W / 2, 4.5, _safe_text(f"Dicetak: {self.timestamp}"), align="L")
        self.cell(CONTENT_W / 2, 4.5, _safe_text(f"Halaman {self.page_no()}/{{nb}}"), align="R")


def _section_title(pdf: _ReportPDF, text: str, needed_h: float = 28.0) -> None:
    if pdf.get_y() + needed_h > pdf.page_break_trigger:
        pdf.add_page()
    pdf.ln(3.5)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(*HEADER_FILL)
    pdf.cell(CONTENT_W, 6.0, _safe_text(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*HEADER_FILL)
    pdf.set_line_width(0.4)
    pdf.line(MARGIN_X, pdf.get_y(), MARGIN_X + CONTENT_W, pdf.get_y())
    pdf.ln(2.5)


def _formula_note(pdf: _ReportPDF, text: str) -> None:
    pdf.set_font("Helvetica", "I", 8.0)
    pdf.set_text_color(*TEXT_MUTED)
    pdf.multi_cell(CONTENT_W, 4.2, _safe_text(text), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)


def _draw_table(
    pdf: _ReportPDF,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    aligns: list[str],
    row_styles: dict[int, tuple[tuple[int, int, int], tuple[int, int, int], bool]] | None = None,
    cell_styles: dict[tuple[int, int], tuple[tuple[int, int, int], tuple[int, int, int]]] | None = None,
    font_size: float = 8.5,
    line_h: float = 4.6,
) -> None:
    row_styles = row_styles or {}
    cell_styles = cell_styles or {}
    pad_y = 1.2

    def _render_header() -> None:
        pdf.set_font("Helvetica", "B", font_size)
        pdf.set_fill_color(*HEADER_FILL)
        pdf.set_text_color(*HEADER_TEXT)
        pdf.set_draw_color(*GRID_COLOR)
        pdf.set_line_width(0.2)

        y_top = pdf.get_y()
        max_lines = 1
        for h_txt, w in zip(headers, col_widths):
            lines = pdf.multi_cell(w, line_h, _safe_text(h_txt), dry_run=True, output="LINES")
            max_lines = max(max_lines, len(lines))
        row_h = max_lines * line_h + 2 * pad_y

        x = MARGIN_X
        for h_txt, w, al in zip(headers, col_widths, aligns):
            pdf.set_fill_color(*HEADER_FILL)
            pdf.rect(x, y_top, w, row_h, style="DF")
            lines = pdf.multi_cell(w, line_h, _safe_text(h_txt), dry_run=True, output="LINES")
            text_h = len(lines) * line_h
            pdf.set_xy(x, y_top + (row_h - text_h) / 2)
            pdf.multi_cell(w, line_h, _safe_text(h_txt), align=al)
            x += w
        pdf.set_xy(MARGIN_X, y_top + row_h)

    _render_header()

    for r_idx, row in enumerate(rows):
        if r_idx in row_styles:
            row_fill, row_txt, is_bold = row_styles[r_idx]
        else:
            row_fill = ZEBRA_FILL if r_idx % 2 == 1 else (255, 255, 255)
            row_txt = TEXT_DARK
            is_bold = False

        pdf.set_font("Helvetica", "B" if is_bold else "", font_size)
        max_lines = 1
        for val, w in zip(row, col_widths):
            lines = pdf.multi_cell(w, line_h, _safe_text(val), dry_run=True, output="LINES")
            max_lines = max(max_lines, len(lines))
        row_h = max_lines * line_h + 2 * pad_y

        if pdf.get_y() + row_h > pdf.page_break_trigger:
            pdf.add_page()
            _render_header()
            pdf.set_font("Helvetica", "B" if is_bold else "", font_size)

        y_top = pdf.get_y()
        x = MARGIN_X
        pdf.set_draw_color(*GRID_COLOR)
        pdf.set_line_width(0.2)

        for c_idx, (val, w, al) in enumerate(zip(row, col_widths, aligns)):
            c_fill, c_txt = cell_styles.get((r_idx, c_idx), (row_fill, row_txt))
            pdf.set_fill_color(*c_fill)
            pdf.rect(x, y_top, w, row_h, style="DF")
            pdf.set_text_color(*c_txt)
            safe = _safe_text(val)
            lines = pdf.multi_cell(w, line_h, safe, dry_run=True, output="LINES")
            text_h = len(lines) * line_h
            pdf.set_xy(x, y_top + (row_h - text_h) / 2)
            pdf.multi_cell(w, line_h, safe, align=al)
            x += w
        pdf.set_xy(MARGIN_X, y_top + row_h)

    pdf.ln(1.5)


def _draw_bar_chart(pdf: _ReportPDF, hasil: pd.DataFrame) -> None:
    label_w = 72.0
    score_w = 18.0
    bar_max_w = CONTENT_W - label_w - score_w - 4.0
    bar_h = 6.2
    gap_y = 2.6
    row_step = bar_h + gap_y
    chart_h = 10.0 + len(hasil) * row_step + 6.0

    if pdf.get_y() + chart_h > pdf.page_break_trigger:
        pdf.add_page()

    pdf.ln(2.5)
    pdf.set_font("Helvetica", "B", 9.0)
    pdf.set_text_color(*HEADER_FILL)
    pdf.cell(CONTENT_W, 5.5, _safe_text("Grafik Perbandingan Nilai Evaluasi Total V(x)"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.5)

    for _, row in hasil.iterrows():
        y = pdf.get_y()
        name = _safe_text(row[NAME_COL])
        score = max(0.0, min(1.0, float(row["V(x)"])))
        is_best = int(row["Peringkat"]) == 1

        pdf.set_font("Helvetica", "B" if is_best else "", 8.0)
        pdf.set_text_color(*TEXT_DARK)
        display_name = name if len(name) <= 44 else name[:41] + "..."
        pdf.set_xy(MARGIN_X, y)
        pdf.cell(label_w, bar_h, display_name, align="L")

        bar_x = MARGIN_X + label_w + 2.0
        pdf.set_fill_color(*BAR_TRACK)
        pdf.set_draw_color(*GRID_COLOR)
        pdf.set_line_width(0.15)
        pdf.rect(bar_x, y + 0.4, bar_max_w, bar_h - 0.8, style="F")

        fill_w = bar_max_w * score
        if fill_w > 0:
            pdf.set_fill_color(*(WIN_BORDER if is_best else BAR_OTHER))
            pdf.rect(bar_x, y + 0.4, fill_w, bar_h - 0.8, style="F")

        pdf.set_xy(bar_x + bar_max_w + 2.0, y)
        pdf.set_font("Helvetica", "B" if is_best else "", 8.0)
        pdf.set_text_color(*(WIN_BORDER if is_best else TEXT_DARK))
        pdf.cell(score_w, bar_h, f"{float(row['V(x)']):.4f}", align="R")

        pdf.set_xy(MARGIN_X, y + row_step)

    # Skala 0 - 1 di bawah grafik
    bar_x = MARGIN_X + label_w + 2.0
    pdf.set_font("Helvetica", "", 7.0)
    pdf.set_text_color(*TEXT_MUTED)
    pdf.set_xy(bar_x, pdf.get_y())
    pdf.cell(bar_max_w / 2, 3.5, "0.0", align="L")
    pdf.cell(bar_max_w / 2, 3.5, "1.0", align="R")
    pdf.ln(4.0)


def build_pdf_report(
    raw_weights: np.ndarray,
    norm_weights: np.ndarray,
    clean: pd.DataFrame,
    out: dict[str, pd.DataFrame],
) -> bytes:
    """Bangun laporan PDF lengkap (5 langkah MAUT) dan kembalikan sebagai bytes."""
    timestamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    pdf = _ReportPDF(timestamp=timestamp)
    pdf.add_page()

    # ---------- Banner judul ----------
    banner_y = pdf.get_y()
    pdf.set_fill_color(*HEADER_FILL)
    pdf.rect(MARGIN_X, banner_y, CONTENT_W, 20.0, style="F")
    pdf.set_xy(MARGIN_X + 5.0, banner_y + 3.5)
    pdf.set_font("Helvetica", "B", 13.5)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(CONTENT_W - 10.0, 6.5, _safe_text("LAPORAN SISTEM PENDUKUNG KEPUTUSAN (SPK)"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(MARGIN_X + 5.0)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(220, 232, 245)
    pdf.cell(
        CONTENT_W - 10.0,
        5.5,
        _safe_text(f"Penentuan Lokasi Toko/Cabang Baru - Metode MAUT   |   Dicetak: {timestamp}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_xy(MARGIN_X, banner_y + 24.0)

    # ---------- Kotak rekomendasi utama ----------
    hasil = out["hasil"]
    best = hasil.iloc[0]
    tied = hasil[hasil["Peringkat"] == 1][NAME_COL].tolist()
    if len(tied) > 1:
        rec_text = f"Rekomendasi Terbaik (nilai sama): {', '.join(tied)} dengan nilai V(x) = {float(best['V(x)']):.4f}"
    else:
        rec_text = f"Rekomendasi Terbaik: {best[NAME_COL]} dengan nilai V(x) = {float(best['V(x)']):.4f}"

    pdf.set_font("Helvetica", "B", 9.5)
    rec_lines = pdf.multi_cell(CONTENT_W - 8.0, 5.2, _safe_text(rec_text), dry_run=True, output="LINES")
    box_h = max(11.0, len(rec_lines) * 5.2 + 5.0)
    box_y = pdf.get_y()
    pdf.set_fill_color(*WIN_FILL)
    pdf.set_draw_color(*WIN_BORDER)
    pdf.set_line_width(0.45)
    pdf.rect(MARGIN_X, box_y, CONTENT_W, box_h, style="DF")
    pdf.set_text_color(*TEXT_DARK)
    pdf.set_xy(MARGIN_X + 4.0, box_y + (box_h - len(rec_lines) * 5.2) / 2)
    pdf.multi_cell(CONTENT_W - 8.0, 5.2, _safe_text(rec_text), align="L")
    pdf.set_xy(MARGIN_X, box_y + box_h + 2.0)

    # ---------- 1. Kriteria dan Bobot Awal ----------
    _section_title(pdf, "1. Kriteria dan Bobot Awal")
    s1_rows = [
        [c.kode, c.nama, c.tipe, c.satuan, f"{float(raw_weights[i]):g}"]
        for i, c in enumerate(CRITERIA)
    ]
    s1_rows.append(["", "Total", "", "", f"{float(raw_weights.sum()):g}"])
    _draw_table(
        pdf,
        headers=["Kode", "Nama Kriteria", "Tipe", "Satuan", "Bobot Awal"],
        rows=s1_rows,
        col_widths=[14.0, 58.0, 22.0, 62.0, 26.0],
        aligns=["C", "L", "C", "L", "R"],
        row_styles={len(s1_rows) - 1: (TOTAL_FILL, TEXT_DARK, True)},
    )

    # ---------- 2. Normalisasi Bobot ----------
    _section_title(pdf, "2. Normalisasi Bobot")
    _formula_note(
        pdf,
        f"Rumus: W_j = w_j / Total Bobot Awal  (Total Bobot Awal = {float(raw_weights.sum()):g})",
    )
    s2_rows = [
        [c.kode, c.nama, f"{float(raw_weights[i]):g}", f"{float(norm_weights[i]):.2f}"]
        for i, c in enumerate(CRITERIA)
    ]
    s2_rows.append(["", "Total", f"{float(raw_weights.sum()):g}", f"{float(norm_weights.sum()):.2f}"])
    _draw_table(
        pdf,
        headers=["Kode", "Nama Kriteria", "Bobot Awal", "Bobot Ternormalisasi"],
        rows=s2_rows,
        col_widths=[16.0, 98.0, 30.0, 38.0],
        aligns=["C", "L", "R", "R"],
        row_styles={len(s2_rows) - 1: (TOTAL_FILL, TEXT_DARK, True)},
    )

    # ---------- 3. Matriks Keputusan & Nilai Min / Max ----------
    _section_title(pdf, "3. Matriks Keputusan & Nilai Min / Max")
    s3_rows = [
        [str(r[NAME_COL])] + [f"{float(r[c]):g}" for c in CODES]
        for _, r in clean.iterrows()
    ]
    mm_start = len(s3_rows)
    for _, r in out["min_max"].iterrows():
        s3_rows.append([str(r[NAME_COL])] + [f"{float(r[c]):g}" for c in CODES])
    s3_styles = {
        mm_start: (TOTAL_FILL, TEXT_DARK, True),
        mm_start + 1: (TOTAL_FILL, TEXT_DARK, True),
    }
    _draw_table(
        pdf,
        headers=["Alternatif"] + CODES,
        rows=s3_rows,
        col_widths=[70.0] + [16.0] * len(CODES),
        aligns=["L"] + ["R"] * len(CODES),
        row_styles=s3_styles,
        font_size=8.0,
    )

    # ---------- 3b. Panduan & Perhitungan Skala Skor 1-5 ----------
    active_scale = set(out.get("scale_codes") or [])
    mode_label = (
        "Skor Konversi Skala 1-5 (C1-C7)"
        if active_scale
        else "Nilai Asli (Kuantitatif C1-C6 + Skor C7)"
    )
    _section_title(pdf, "3b. Panduan & Perhitungan Skala Skor 1-5", needed_h=34.0)
    _formula_note(
        pdf,
        "Rumus interval kelas (C1-C6): i = (Xmax - Xmin) / 5. Benefit: nilai terkecil = Skor 1, terbesar = Skor 5. "
        "Cost: nilai terkecil = Skor 5 (terbaik), terbesar = Skor 1 (jika dipakai di MAUT, diproses sebagai Benefit).\n"
        f"Mode MAUT aktif: {mode_label}.",
    )
    scale_summary_df: pd.DataFrame = out["scale_summary"]
    s3b_rows = [
        [
            str(r["Kode"]),
            str(r["Nama Kriteria"]),
            str(r["Tipe"]),
            str(r["Min (Xmin)"]),
            str(r["Max (Xmax)"]),
            str(r["Lebar Interval (i)"]),
        ]
        for _, r in scale_summary_df.iterrows()
    ]
    _draw_table(
        pdf,
        headers=["Kode", "Nama Kriteria", "Tipe", "Min", "Max", "Lebar Interval (i)"],
        rows=s3b_rows,
        col_widths=[14.0, 56.0, 18.0, 20.0, 20.0, 54.0],
        aligns=["C", "L", "C", "R", "R", "L"],
        font_size=7.6,
        line_h=4.3,
    )

    pdf.set_font("Helvetica", "B", 8.6)
    pdf.set_text_color(*HEADER_FILL)
    if pdf.get_y() + 26.0 > pdf.page_break_trigger:
        pdf.add_page()
    pdf.cell(CONTENT_W, 5.0, _safe_text("Rincian Rentang Skor 1-5 per Kriteria (C1-C6)"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.0)
    range_rows: list[list[str]] = []
    for info in out["scale_ranges"]:
        by_score = {int(it["skor"]): str(it["rentang"]) for it in info["items"]}
        unit_short = str(info["satuan"]).split("atau")[0].strip()
        range_rows.append(
            [f"{info['kode']} ({info['tipe']})\n{unit_short}"]
            + [by_score.get(s, "-") for s in (1, 2, 3, 4, 5)]
        )
    _draw_table(
        pdf,
        headers=["Kriteria", "Skor 1", "Skor 2", "Skor 3", "Skor 4", "Skor 5"],
        rows=range_rows,
        col_widths=[32.0, 30.0, 30.0, 30.0, 30.0, 30.0],
        aligns=["L", "C", "C", "C", "C", "C"],
        font_size=7.2,
        line_h=4.0,
    )

    pdf.set_font("Helvetica", "B", 8.6)
    pdf.set_text_color(*HEADER_FILL)
    if pdf.get_y() + 24.0 > pdf.page_break_trigger:
        pdf.add_page()
    pdf.cell(CONTENT_W, 5.0, _safe_text("Matriks Konversi Skor 1-5 (C1-C7)"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.0)
    scale_matrix: pd.DataFrame = out["scale_matrix"]
    sm_rows = [
        [str(r[NAME_COL])] + [f"{int(round(float(r[c])))}" for c in CODES]
        for _, r in scale_matrix.iterrows()
    ]
    _draw_table(
        pdf,
        headers=["Alternatif"] + CODES,
        rows=sm_rows,
        col_widths=[70.0] + [16.0] * len(CODES),
        aligns=["L"] + ["C"] * len(CODES),
        font_size=8.0,
    )

    pdf.set_font("Helvetica", "B", 8.6)
    pdf.set_text_color(*HEADER_FILL)
    if pdf.get_y() + 26.0 > pdf.page_break_trigger:
        pdf.add_page()
    pdf.cell(CONTENT_W, 5.0, _safe_text("Rubrik Penilaian Kualitatif C7 (Keamanan & Risiko Lingkungan)"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1.0)
    c7_rows = [
        [
            str(it["Skor"]),
            str(it["Kategori Kecocokan"]),
            str(it["Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)"]),
        ]
        for it in C7_RUBRIC
    ]
    _draw_table(
        pdf,
        headers=["Skor", "Kategori", "Indikator Penilaian Lapangan (Keamanan & Risiko Banjir)"],
        rows=c7_rows,
        col_widths=[14.0, 32.0, 136.0],
        aligns=["C", "L", "L"],
        font_size=7.6,
        line_h=4.2,
    )

    # ---------- 4. Normalisasi Matriks Keputusan ----------
    _section_title(pdf, "4. Normalisasi Matriks Keputusan")
    norm_note = (
        "Benefit: U(x) = (x - min) / (max - min)   |   Cost: U(x) = (max - x) / (max - min)   |   Jika max = min, U(x) = 0"
    )
    if active_scale:
        norm_note += (
            "\nMode aktif: Skor Konversi Skala 1-5 (C1-C7) - seluruh kriteria diproses sebagai Benefit "
            "karena Cost sudah dibalik menjadi 5 = terbaik."
        )
    _formula_note(pdf, norm_note)
    norm_df = out["normalisasi"]
    s4_rows: list[list[str]] = []
    s4_cell_styles: dict[tuple[int, int], tuple[tuple[int, int, int], tuple[int, int, int]]] = {}
    for r_idx, (_, r) in enumerate(norm_df.iterrows()):
        row_vals = [str(r[NAME_COL])]
        for c_offset, c in enumerate(CODES):
            v = float(r[c])
            row_vals.append(f"{v:.3f}")
            s4_cell_styles[(r_idx, c_offset + 1)] = _shade_rgb(v)
        s4_rows.append(row_vals)
    _draw_table(
        pdf,
        headers=["Alternatif"] + CODES,
        rows=s4_rows,
        col_widths=[70.0] + [16.0] * len(CODES),
        aligns=["L"] + ["R"] * len(CODES),
        cell_styles=s4_cell_styles,
        font_size=8.0,
    )

    # ---------- 4b. Kontribusi Berbobot ----------
    _section_title(pdf, "4b. Kontribusi Berbobot (W_j x U_ij)")
    _formula_note(pdf, "Nilai normalisasi dikalikan bobot ternormalisasi. Jumlah satu baris = V(x).")
    kon = out["kontribusi"].copy()
    kon["V(x)"] = kon[CODES].sum(axis=1)
    s4b_rows = [
        [str(r[NAME_COL])] + [f"{float(r[c]):.4f}" for c in CODES] + [f"{float(r['V(x)']):.4f}"]
        for _, r in kon.iterrows()
    ]
    _draw_table(
        pdf,
        headers=["Alternatif"] + CODES + ["V(x)"],
        rows=s4b_rows,
        col_widths=[56.0] + [15.5] * len(CODES) + [17.5],
        aligns=["L"] + ["R"] * (len(CODES) + 1),
        font_size=7.4,
        line_h=4.3,
    )

    # ---------- 5. Evaluasi Total V(x) & Peringkat ----------
    _section_title(pdf, "5. Evaluasi Total V(x) & Peringkat", needed_h=40.0)
    _formula_note(pdf, "Rumus: V(x) = Sigma (W_j x U_ij)")
    s5_rows = [
        [str(int(r["Peringkat"])), str(r[NAME_COL]), f"{float(r['V(x)']):.4f}"]
        for _, r in hasil.iterrows()
    ]
    s5_styles = {
        idx: (WIN_FILL, TEXT_DARK, True)
        for idx, (_, r) in enumerate(hasil.iterrows())
        if int(r["Peringkat"]) == 1
    }
    _draw_table(
        pdf,
        headers=["Peringkat", "Alternatif", "Nilai Evaluasi Total V(x)"],
        rows=s5_rows,
        col_widths=[24.0, 118.0, 40.0],
        aligns=["C", "L", "R"],
        row_styles=s5_styles,
    )

    _draw_bar_chart(pdf, hasil)

    # ---------- 6. Kesimpulan ----------
    kesimpulan = build_conclusion(norm_weights, out)
    ringkasan = _safe_text(kesimpulan["ringkasan"])
    poin_list = [_safe_text(f"- {p}") for p in kesimpulan["poin"]]

    inner_w = CONTENT_W - 8.0
    line_h = 4.6
    pdf.set_font("Helvetica", "B", 8.8)
    sum_lines = pdf.multi_cell(inner_w, line_h, ringkasan, dry_run=True, output="LINES")
    pdf.set_font("Helvetica", "", 8.3)
    bullet_lines_total = 0
    for item in poin_list:
        b_lines = pdf.multi_cell(inner_w - 2.0, line_h, item, dry_run=True, output="LINES")
        bullet_lines_total += len(b_lines)

    box_h = 3.5 + len(sum_lines) * line_h + 2.0 + bullet_lines_total * line_h + max(0, len(poin_list) - 1) * 1.0 + 3.5
    needed_h = 14.0 + box_h
    if pdf.get_y() + needed_h > pdf.page_break_trigger:
        pdf.add_page()

    _section_title(pdf, "6. Kesimpulan", needed_h=needed_h)
    box_y = pdf.get_y()
    pdf.set_fill_color(*ZEBRA_FILL)
    pdf.set_draw_color(*HEADER_FILL)
    pdf.set_line_width(0.3)
    pdf.rect(MARGIN_X, box_y, CONTENT_W, box_h, style="DF")

    pdf.set_text_color(*TEXT_DARK)
    pdf.set_font("Helvetica", "B", 8.8)
    pdf.set_xy(MARGIN_X + 4.0, box_y + 3.5)
    pdf.multi_cell(inner_w, line_h, ringkasan, align="L")

    pdf.set_font("Helvetica", "", 8.3)
    y_cur = pdf.get_y() + 2.0
    for item in poin_list:
        pdf.set_xy(MARGIN_X + 6.0, y_cur)
        pdf.multi_cell(inner_w - 2.0, line_h, item, align="L")
        y_cur = pdf.get_y() + 1.0

    pdf.set_xy(MARGIN_X, box_y + box_h + 2.0)

    return bytes(pdf.output())
