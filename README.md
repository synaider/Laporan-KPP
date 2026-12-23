# Pemantauan KPP

Dashboard Streamlit untuk memantau Kredit Program Perumahan dari dua Excel: **Portofolio** dan **Booking KPP**.

## Cara menjalankan

Butuh Python 3.12 atau lebih baru.

**Windows:** klik dua kali `jalankan.bat`. Pertama kali akan memasang pustaka dulu, berikutnya langsung terbuka.

**Manual:**

```
pip install -r requirements.txt
streamlit run app.py
```

Aplikasi terbuka di http://localhost:8501.

## Alur pakai

1. **Upload & Cek Data.** Pilih **Satu file gabungan** (satu Excel berisi sheet Portofolio dan Booking KPP) atau **Dua file terpisah**. Sheet pivot dilewati otomatis. Cek isinya di tabel, lalu cocokkan "Total per bulan" dengan Grand Total di pivot.
2. **Pilih posisi dan filter** di panel kiri. Semua halaman ikut berubah. **Posisi data** = bulan yang dilihat. **Rentang grafik tren** = seberapa jauh ke belakang grafik ditampilkan (6 sampai 36 bulan, tahun berjalan, semua, atau pilih bulan awal sendiri).
3. **Isi kuota dan batas pantau** di panel kiri, bagian "Kuota & batas pantau". Kuota diisi sekali per tahun dan tersimpan di `kuota_tersimpan.json`.
4. **Baca analisisnya**, lalu unduh laporan Excel di halaman Ringkasan.

## Isi halaman dan kaitannya dengan papan tulis

| Halaman | Papan tulis |
|---|---|
| Ringkasan | Q1, Q2, Q3 |
| Tentang KPP | 1. Regulasi, 2. Definisi, 3. Efektif |
| Monitoring | Regional, area, dan outlet mana yang NPF, Kol 2, DPD lebih dari 30, FAR, serta siapa yang turun kolektibilitas |
| Penyaluran | 4. Total penyaluran, top 3 regional, top 5 area, utilisasi kuota, sektor, profil nasabah, plafond |
| Portofolio | 5. Tren OS, kualitas, MoM, snapshot, nasional dan per RO |
| Roll Rate | 6. Kol 1→2, 2A→2B, 2B→2C, 2C→NPF |
| Ticket Size vs Kualitas | 7. NoA, Cair, OS, Kol 2, NPF, DPD lebih dari 30 |
| Booking vs Kualitas | Sebaran dan matriks: regional, area, atau outlet mana yang booking-nya tinggi tetapi kualitasnya memburuk |
| Pertumbuhan | MTD, MoM, QTD, 3 bulan, YTD, YoY per regional, area, outlet, plafond, nasabah, sektor |
| Pivot Bebas | Susun pivot sendiri, dengan grafik tren yang bisa memuat semua regional |

## Rumus

| Ukuran | Cara hitung |
|---|---|
| Kol 2, NPF, FAR, DPD lebih dari 30 (%) | OS kelompok itu ÷ total OS. NPF = Kol 3, 4, 5 (gross) |
| Booking MTD, QTD, YTD | Jumlah `Cair_M` bulan, triwulan, dan tahun berjalan |
| Booking MoM, YoY | Bulan ini dibanding bulan lalu, atau bulan yang sama tahun lalu. Kalau bulan belum penuh dan datanya harian, pembandingnya dipotong di tanggal yang sama |
| OS MoM (= MTD) | Dibanding posisi akhir bulan lalu |
| OS YTD, YoY | Dibanding posisi akhir Desember tahun lalu, atau bulan yang sama tahun lalu |
| Roll rate | OS yang turun ke bucket tujuan di bulan n ÷ OS bucket asal di bulan n-1, dibaca dari `KolCIF_BulanLalu` ke `KolCIF` |
| Persen di Monitoring bagian 1 | Nilai bermasalah ÷ total OS (atau akun) unit itu sendiri |
| Persen di Monitoring bagian 2 | Nilai yang berpindah ÷ saldo asalnya di unit itu bulan sebelumnya |
| Booking vs Kualitas: memburuk | FAR (atau Kol 2, NPF, DPD lebih dari 30) akhir periode dikurangi posisi sebelum periode. Mode Angka asli memakai nominal, mode Persen memakai rasio. Perubahan sampai Rp 5 juta atau 0,005 poin dianggap tetap |
| Booking vs Kualitas: booking tinggi | Booking selama periode di atas rata-rata unit yang booking, atau masuk 25% teratas |
| Utilisasi kuota | Booking nasional sejak Januari ÷ kuota tahun itu |

Portofolio adalah saldo. Kalau satu bulan punya beberapa tanggal posisi, yang dipakai tanggal terakhir.

## Kolom yang dibaca

Urutan kolom bebas, judulnya harus sama dengan Excel SQL.

- **Portofolio:** FicMisDate, Nama_Outlet_BSI, Area_BSI, Regional_BSI, Segmen_BSI, Produk_BSI, Produk_BSI_Detail, KolCIF, KolCIF_BulanLalu, Flag FAR, Keterangan_Mutasi, ket_mutasi2, Flag_DPD, Kelompok Sektor Ekonomi (Format LSMK), Ket._Nasabah, Kelompok_Pencairan, Acct, OSPSAK_M, CKPN_M
- **Booking KPP:** FicMisDate, Acct, Nama_Outlet_BSI, Area_BSI, Regional_BSI, Segmen_BSI, Produk_BSI, Produk_BSI_Detail, Flag_UMKM, Kelompok_Pencairan, Ket._Nasabah, Kelompok Sektor Ekonomi (Format LSMK), Cair_M

Kalau nama kolom berubah, sesuaikan di `SKEMA` dalam `kpp_data.py`.

## Data contoh

Isi folder `contoh_data` adalah **simulasi**. Barisnya acak; total per RO, plafond, sektor, nasabah, dan bulan dibuat sama dengan pivot supaya hitungan aplikasi bisa dicocokkan. Jangan dikutip untuk laporan.

## Arti warna

| Warna | Artinya |
|---|---|
| Hijau | Nilai utama di semua grafik. Di peta warna, makin pekat makin tinggi |
| Emas | Seri kedua dalam satu grafik (mis. New to Bank), menu aktif, dan tanda Waspada |
| Merah | Nilai yang turun terhadap pembanding, tanda Perlu tindakan, dan kelompok booking tinggi yang memburuk |

Kode warna grafik ada di bagian atas `kpp_grafik.py`.

## Memindahkan ke PPT

Klik **Untuk PPT** di kanan atas grafik atau tabel. Yang muncul hanya grafik atau tabel itu, pas selayar.

- **Salin gambar** lalu Ctrl+V di PPT, atau **Unduh PNG**. **Salin sebagai tabel** menyalin isinya sebagai tabel, bukan gambar.
- Tabel panjang: atur **baris per gambar**, lalu ganti bagiannya. Tabel lebar: **Pilih kolom** yang perlu saja supaya hurufnya besar.
- **Layar penuh** (atau klik gambarnya) kalau mau screenshot sendiri. Tekan Esc untuk kembali.

## Keamanan data

Aplikasi berjalan di komputer sendiri dan hanya bisa dibuka dari komputer itu. Jangan menaruh aplikasi berisi data nasabah di Streamlit Community Cloud atau layanan publik lain tanpa izin kantor.

## Susunan file

`app.py` menu · `halaman.py` isi halaman · `tampilan.py` filter dan komponen · `kpp_data.py` pembaca Excel · `kpp_analisis.py` rumus · `kpp_narasi.py` kalimat interpretasi · `kpp_grafik.py` grafik · `kpp_laporan.py` laporan Excel · `kpp_ppt.py`, `ppt.js`, `ppt.css` tabel dan tampilan PPT · `gaya.css`, `skrip.js`, `.streamlit/config.toml` warna dan tampilan · `static` font Plus Jakarta Sans (lisensi OFL)
