# 📍 SPK Penentuan Lokasi Toko/Cabang Baru (MAUT)

Aplikasi web berbasis **Streamlit** untuk Sistem Pendukung Keputusan (SPK) penentuan lokasi toko atau cabang baru menggunakan metode **Multi-Attribute Utility Theory (MAUT)**.

Kriteria dan bobot sudah terkunci. Pengguna hanya perlu memasukkan alternatif lokasi beserta nilainya, lalu peringkat dihitung otomatis.

## Fitur

- Tabel alternatif yang bisa diedit (tambah, hapus, dan ubah baris) dengan data demo bawaan
- Tombol **Reset ke data demo** dan **Kosongkan tabel**
- Bobot kriteria dihitung otomatis dengan **Rank Order Centroid (ROC)**
- Validasi input: nilai kosong, di luar rentang, nama ganda, dan minimal 2 alternatif
- Hasil peringkat, rekomendasi terbaik, dan bar chart V(x)
- Detail perhitungan: normalisasi, kontribusi berbobot, dan rumus
- Unduh hasil dalam format CSV

## Kriteria dan Bobot

| Kode | Kriteria | Tipe | Satuan | Bobot ROC |
|------|----------|------|--------|-----------|
| C1 | Potensi Pasar & Keramaian | Benefit | jiwa/km² | 0,3704 |
| C2 | Aksesibilitas & Lalu Lintas | Benefit | kendaraan/jam | 0,2276 |
| C3 | Biaya Sewa & Operasional | Cost | juta Rp/tahun | 0,1561 |
| C4 | Kelayakan, Luas & Fasilitas | Benefit | m² | 0,1085 |
| C5 | Kedekatan Fasilitas Umum | Cost | km | 0,0728 |
| C6 | Jumlah Kompetitor | Cost | unit usaha | 0,0442 |
| C7 | Keamanan & Risiko Lingkungan | Benefit | skor 1–5 | 0,0204 |

Urutan kriteria di atas adalah urutan prioritas (C1 paling penting).

## Metode

**Bobot (ROC)**, untuk kriteria peringkat *k* dari *m* kriteria:

```
W_k = (1/m) × Σ (1/i), i = k … m
```

**Normalisasi (utilitas linear)**:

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
├── app.py             # Tampilan Streamlit
├── maut.py            # Logika perhitungan (kriteria, bobot ROC, normalisasi, V(x))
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

## Mengubah Kriteria atau Bobot

Semua kriteria dan bobot didefinisikan di `maut.py`:

- Ubah, tambah, atau hapus kriteria pada tuple `CRITERIA`. Urutannya menentukan prioritas ROC.
- Jika ingin bobot manual, ganti `WEIGHTS`, misalnya `np.array([5, 4, 3, 3, 2, 2, 1]) / 20`. Jumlah bobot harus 1.
- Data demo ada di `DEMO_DATA`.

## Catatan Penggunaan

- Pakai satu jenis satuan per kolom. Jangan mencampur, misalnya jiwa/km² dan skor 1–5 pada C1.
- Metode ini memakai normalisasi min-max, jadi hasilnya bersifat relatif terhadap alternatif yang dibandingkan. Menambah atau menghapus alternatif bisa mengubah nilai utilitas dan peringkat.

## Lisensi

Tambahkan lisensi sesuai kebutuhan (misalnya MIT).