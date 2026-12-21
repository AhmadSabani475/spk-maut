# 📍 SPK Penentuan Lokasi Toko/Cabang Baru (MAUT)

Aplikasi web berbasis **Streamlit** untuk Sistem Pendukung Keputusan (SPK) penentuan lokasi toko atau cabang baru menggunakan metode **Multi-Attribute Utility Theory (MAUT)** dengan alur perhitungan bertahap yang mengikuti template Excel.

## Fitur

Alur perhitungan dibagi menjadi 6 langkah berurutan:

1. **Kriteria dan Bobot Awal** — tabel kriteria dengan `Bobot Awal` yang bisa diubah langsung + tombol **Reset bobot awal**
2. **Normalisasi Bobot** — menghitung `W_j = w_j / Σ w_i` beserta baris **Total** dan rumus
3. **Matriks Keputusan & Nilai Min/Max** — tabel alternatif yang bisa diedit (tambah, hapus, ubah baris), tombol **Reset ke data demo** dan **Kosongkan tabel**, serta ringkasan **Nilai Min & Nilai Max**
3b. **Perhitungan Skala Skor 1–5 & Rubrik Penilaian** — rumus interval kelas `i = (Xmax − Xmin) / 5`, tombol pilihan mode hitung (**Nilai Asli** vs **Skor Konversi Skala 1–5**), rincian rentang kelas, matriks hasil konversi 1–5, dan rubrik kualitatif `C7` (ikut dicetak ke PDF)
4. **Normalisasi Matriks Keputusan** — tabel utilitas 0–1 (3 desimal dengan gradasi warna), rumus Benefit/Cost, serta expander rincian kontribusi berbobot (`W_j × U_ij`)
5. **Evaluasi Total V(x) & Peringkat** — rumus, rekomendasi terbaik, tabel peringkat, bar chart `V(x)`, cetak/unduh laporan **PDF** lengkap 6 langkah, dan unduh hasil CSV
6. **Kesimpulan** — ringkasan rekomendasi utama, faktor keunggulan, pembanding, dan saran tindak lanjut (tampil di aplikasi & PDF)

Dilengkapi validasi input (bobot kosong/negatif/total 0, nilai alternatif kosong, di luar rentang, nama ganda, dan minimal 2 alternatif).

## Kriteria dan Bobot

| Kode | Kriteria | Tipe | Satuan | Bobot Awal | Bobot Ternormalisasi |
|------|----------|------|--------|------------|----------------------|
| C1 | Potensi Pasar & Keramaian | Benefit | Jiwa/km² atau skor 1–5 | 5 | 0,25 |
| C2 | Aksesibilitas & Lalu Lintas | Benefit | Kendaraan/jam atau skor 1–5 | 4 | 0,20 |
| C3 | Biaya Sewa & Operasional | Cost | juta Rp/tahun | 3 | 0,15 |
| C4 | Kelayakan, Luas & Fasilitas | Benefit | m² atau skor 1–5 | 3 | 0,15 |
| C5 | Kedekatan Fasilitas Umum | Cost | km | 2 | 0,10 |
| C6 | Jumlah Kompetitor | Cost | Unit usaha | 2 | 0,10 |
| C7 | Keamanan & Risiko Lingkungan | Benefit | Skor 1–5 | 1 | 0,05 |

Total bobot awal = **20**, total bobot ternormalisasi = **1,00**.

## Metode

**Normalisasi bobot**:

```
W_j = w_j / Σ w_i, i = 1 … n
```

**Normalisasi matriks keputusan (utilitas linear)**:

```
Benefit: U(x) = (x − x⁻) / (x⁺ − x⁻)
Cost   : U(x) = (x⁺ − x) / (x⁺ − x⁻)
```

dengan x⁻ nilai minimum dan x⁺ nilai maksimum pada kolom kriteria. Jika semua alternatif bernilai sama pada satu kriteria, utilitas kriteria itu dianggap 0.

**Nilai evaluasi total**:

```
V(x) = Σ W_j × U_ij
```

Alternatif dengan V(x) tertinggi adalah rekomendasi terbaik.

## Struktur Proyek

```
.
├── app.py             # Tampilan Streamlit (alur 6 langkah)
├── maut.py            # Logika perhitungan (bobot, normalisasi, min/max, V(x), kesimpulan)
├── pdf_report.py      # Generator laporan PDF lengkap 6 langkah
├── requirements.txt
├── .gitignore
└── README.md
```

## Menjalankan Secara Lokal

Prasyarat: Python 3.9 atau lebih baru.

```bash
git clone https://github.com/<username>/<nama-repo>.git
cd <nama-repo>

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Aplikasi terbuka di `http://localhost:8501`.

## Deploy ke Streamlit Community Cloud

1. Push proyek ini ke repositori GitHub.
2. Buka [share.streamlit.io](https://share.streamlit.io) dan login dengan akun GitHub.
3. Pilih **Create app**, lalu pilih repositori dan branch.
4. Isi **Main file path** dengan `app.py`, lalu klik **Deploy**.

## Mengubah Kriteria atau Data Demo

Semua kriteria, bobot awal default, dan data demo didefinisikan di `maut.py`:

- Ubah nilai `bobot_awal` pada tuple `CRITERIA` untuk mengganti bobot default.
- Bobot awal juga bisa diubah langsung di **Langkah 1** pada aplikasi Streamlit.
- Data demo ada di `DEMO_DATA`.

## Catatan Penggunaan

- Pakai satu jenis satuan per kolom. Jangan mencampur, misalnya jiwa/km² dan skor 1–5 pada C1.
- Metode ini memakai normalisasi min-max, jadi hasilnya bersifat relatif terhadap alternatif yang dibandingkan. Menambah atau menghapus alternatif bisa mengubah nilai utilitas dan peringkat.

## Lisensi

Tambahkan lisensi sesuai kebutuhan (misalnya MIT).
