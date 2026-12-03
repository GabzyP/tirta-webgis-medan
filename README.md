# TIRTA — Transformasi, Integrasi, dan Referensi Terpadu Air Bersih Kota Medan

**WebGIS SDG 6 (Air Bersih dan Sanitasi Layak) — Jaringan Air Bersih Kota Medan**

Proyek SIG Web untuk mata kuliah Sistem Informasi Geografis.

## Menjawab soal proyek

> Jaringan air bersih Kota Medan menyimpan data pipa lama berdatum **ID74** (warisan era 1990-an) yang harus dipakai bersama pengukuran GPS modern berdatum **WGS 84**, di wilayah dengan topografi yang bervariasi dan kebutuhan pemetaan ketinggian yang akurat. Bagaimana strategi integrasi data dan pemetaan jaringan air bersih yang akurat untuk mendukung SDG 6 di Medan?

Jawaban TIRTA, ringkasnya:

1. **Satu kerangka acuan untuk semua data** — seluruh layer ditransformasikan ke WGS 84 dan dianalisis dalam **EPSG:32647 (UTM Zona 47N)**; tidak ada jarak atau luas yang dihitung dalam satuan derajat.
2. **Datum lama tidak dibuang, tetapi ditransformasikan secara resmi** — data "arsip" ID74 dibawa ke WGS 84 dengan transformasi **Helmert 7-parameter BIG (EPSG:1833)**, sehingga pipa lama dan hasil GPS modern dapat ditampilkan dan dianalisis dalam satu peta.
3. **Ketinggian diperlakukan dengan benar** — tinggi elipsoid GPS dikoreksi menjadi tinggi ortometrik dengan **H = h − N** (undulasi geoid InaGeoid/EGM2008), karena tekanan air mengikuti tinggi ortometrik, bukan tinggi elipsoid.
4. **Setiap angka kualitas dihitung, bukan diklaim** — kelengkapan, keunikan, konsistensi topologi, konsistensi datum dan elevasi, serta akurasi klasifikasi (OA, PA, UA, Kappa) terhadap referensi independen dihitung oleh skrip dan ditulis ke satu file `data/hasil_kualitas.json`; halaman web dan README ini membaca file yang sama. Hasil yang tidak mencapai ambang dilaporkan apa adanya beserta tindakannya (lihat *Evaluasi kualitas*).

## Live demo

_(tautan GitHub Pages ditambahkan setelah repo dibuat)_

## Cara menjalankan lokal

Repo ini adalah situs statis (HTML/CSS/JS + GeoJSON), tidak butuh proses build.

- **Di GitHub Pages** aplikasi langsung berfungsi — tidak perlu langkah tambahan apa pun.
- **Di komputer lokal (Windows):** klik dua kali **`MULAI.bat`** di root repo ini. Berkas itu menyalakan server lokal dan membuka <http://localhost:8000/web/> di peramban secara otomatis.
- **Secara manual:** halaman web memuat data dengan `fetch()` dari folder `data/`, jadi buka lewat server statis sederhana:

```bash
# dari root repo ini
python -m http.server 8000
```

Membuka `web/index.html` langsung dengan klik dua kali **tidak bisa dipakai**: peramban memblokir pemuatan data pada protokol `file://` sebagai aturan keamanan peramban — itu bukan kerusakan aplikasi.

Lalu buka di peramban:

- Aplikasi WebGIS: <http://localhost:8000/web/>
- Berkas data dapat diperiksa langsung, misalnya <http://localhost:8000/data/fasilitas_air.geojson>

Aplikasi web berada di `web/index.html` dan memuat data melalui jalur relatif `../data/...`, sehingga struktur folder di bawah ini harus dipertahankan apa adanya.

## Struktur repo

| Path | Isi |
|---|---|
| `MULAI.bat` | Peluncur lokal Windows: menyalakan server lokal dan membuka aplikasi di peramban |
| `web/index.html`, `web/css/style.css`, `web/js/app.js` | Halaman Peta WebGIS Leaflet (peta fasilitas air, jalur pemodelan, slider geser datum ID74 → WGS 84, profil elevasi, ringkasan evaluasi kualitas) |
| `web/evaluasi.html`, `web/js/evaluasi.js` | Halaman Evaluasi Kualitas & Lab Kualitas |
| `web/dokumentasi.html`, `web/js/dokumentasi.js` | Halaman Data & Dokumentasi (katalog dataset, unduhan, geodesi) |
| `data/fasilitas_air.geojson` | 558 titik fasilitas air bersih Medan metropolitan dari OpenStreetMap (setiap fitur menyimpan `osm_id` aslinya) |
| `data/jalur_pemodelan.geojson` | 4 segmen jalur pemodelan antar-fasilitas mengikuti jaringan jalan (OSRM) — **bukan** data pipa resmi PDAM |
| `data/batas_kota.geojson` | Poligon batas administrasi Kota Medan (1 fitur, OpenStreetMap) |
| `data/kecamatan.geojson` | 21 poligon kecamatan Kota Medan (OpenStreetMap) |
| `data/kecamatan_big.geojson` | 39 poligon kecamatan resmi BIG via ArcGIS REST (21 Kota Medan + 18 Deli Serdang yang terpotong envelope kajian) |
| `data/sungai.geojson` | 122 segmen sungai bernama di Kota Medan (31 nama sungai, OpenStreetMap) |
| `data/tutupan_lahan.geojson` | 1.350 poligon tutupan lahan OpenStreetMap terpetakan ke 3 kelas (Vegetasi 277, Terbangun 289, Badan Air & Terbuka 784) — layer konteks |
| `data/register_data.csv` | Register data: dataset, sumber, tanggal perolehan, datum/CRS asli, resolusi/skala, cakupan, catatan |
| `data/mentah/` | Hasil unduhan mentah apa adanya (respons Overpass API, OSRM, dan layanan REST BIG) untuk ketertelusuran |
| `data/fasilitas_id74.geojson` | Salinan fasilitas dalam datum ID74 (hasil transformasi balik terdokumentasi) untuk slider geser datum |
| `data/uji_posisi.csv` | Uji konsistensi round-trip transformasi datum per titik (pergeseran 2D + residu) |
| `data/titik_validasi.geojson` | 75 titik uji klasifikasi: label prediksi (OSM) dan label referensi (ESA WorldCover 2021) |
| `data/profil_elevasi.json` | Profil elevasi rute pemodelan terpanjang (25 sampel, Copernicus DEM via Open-Meteo) |
| `data/hasil_kualitas.json` | Hasil perhitungan kualitas oleh `scripts/hitung_kualitas.py` — satu-satunya sumber angka hasil di proyek ini |
| `qgis/tirta.qgz` | Proyek QGIS proyek ini (8 layer), lengkap dengan berkas gaya `.qml` |
| `scripts/ambil_data.py` | Skrip penarikan data awal (Overpass API + OSRM) — membangun ulang dataset secara reproducible |
| `scripts/perkaya_data.py`, `scripts/perkaya_lanjutan.py` | Skrip pengayaan dataset: perluasan ke bbox metropolitan Medan + layer konteks (batas kota, kecamatan, sungai, tutupan lahan) |
| `scripts/transformasi_id74.py` | Transformasi datum Helmert 7-parameter (EPSG:1833) WGS 84 ↔ ID74 + uji round-trip |
| `scripts/tambah_elevasi.py` | Pengambilan elevasi fasilitas & profil rute dari Copernicus DEM via Open-Meteo |
| `scripts/hitung_kualitas.py` | Skrip perhitungan metrik kualitas dari berkas titik uji → `data/hasil_kualitas.json` |
| `scripts/perbarui_qgis.py` | Skrip pembaruan proyek QGIS `qgis/tirta.qgz` (layer & gaya) mengikuti dataset terkini |
| `DOKUMENTASI.md` | Dokumentasi proyek: identifikasi masalah, pertanyaan spasial, katalog dataset, dan matriks kualitas |
| `DATA-SOURCE.md` | Catatan sumber dan cara perolehan setiap dataset, termasuk status DEMNAS dan layanan WMS |

## Sumber data

Dataset proyek ini berasal dari **lebih dari tiga sumber berbeda**:

| # | Sumber | Yang dipakai | Cara perolehan |
|---|---|---|---|
| 1 | **OpenStreetMap** (Overpass API) | Fasilitas air bersih Medan metropolitan (558 fitur: `man_made=water_works` 1, `water_tower` 5, `reservoir_covered` 4, `storage_tank` 500, `office=water_utility` 1, `amenity=drinking_water` 3, `natural=water` bernama 44); batas kota, kecamatan, sungai, dan tutupan lahan | Ditarik oleh `scripts/ambil_data.py`, diperluas oleh `scripts/perkaya_data.py` dan `scripts/perkaya_lanjutan.py`; respons mentah tersimpan di `data/mentah/` |
| 2 | **OSRM** (Open Source Routing Machine) | Geometri jalur antar-fasilitas yang mengikuti jaringan jalan, untuk jalur pemodelan | Ditarik otomatis oleh `scripts/ambil_data.py` |
| 3 | **Badan Informasi Geospasial (BIG)** | Parameter transformasi datum **EPSG:1833** (Helmert 7-parameter ID74 ↔ WGS 84) dan model geoid **InaGeoid**; **RBI** (batas administrasi, hidrografi, jalan) dan **DEMNAS** sebagai data spasial resmi pendamping | Parameter & model geoid: acuan resmi BIG. Data spasial BIG **diperoleh via ArcGIS REST publik** (geoservices.big.go.id): poligon **kecamatan RBI** (`data/kecamatan_big.geojson`, 39 fitur: 21 Kota Medan + 18 Deli Serdang); batas administrasi Kota Medan sendiri berupa **layanan WMS Pemko Medan** (bukan berkas unduhan — batas di peta sementara memakai cadangan OpenStreetMap). Layanan REST sungai & jalan RBI 25K bernama nasional **tidak ditemukan** di server BIG (hanya paket regional provinsi lain), jadi hidrografi/jalan tetap dari OSM/OSRM. **Berkas DEMNAS masih belum** diperoleh (unduhan portal bergate login); elevasi memakai Copernicus DEM + pembanding SRTM |
| 4 | **Copernicus DEM** (via Open-Meteo Elevation API) | Elevasi permukaan di titik fasilitas (558 dari 558 terisi) dan profil elevasi rute — sumber elevasi yang dipakai proyek ini selama berkas DEMNAS belum tersedia | API publik, dipanggil oleh `scripts/tambah_elevasi.py` |
| 5 | **SRTM90** (via OpenTopodata API) | Elevasi pembanding independen untuk uji konsistensi vertikal antar-sumber DEM | API publik, dipanggil oleh `scripts/hitung_kualitas.py` |
| 6 | **ESA WorldCover 2021** (bucket S3 publik ESA, petak N03E096) | Referensi independen uji akurasi klasifikasi tutupan lahan (OA/Kappa) | GeoTIFF (COG) dibaca per rentang (range-read) oleh `scripts/hitung_kualitas.py`, tanpa mengunduh berkas utuh |

## Metode geodesi

- **Datum sumber lama:** ID74 (Indonesian Datum 1974, EPSG:4238) — datum arsip pipa era 1990-an.
- **Datum target:** WGS 84 (penyimpanan EPSG:4326), selaras dengan pengukuran GPS modern dan SRGI2013 untuk keperluan praktis pemetaan ini.
- **Transformasi:** Helmert 7-parameter resmi BIG, **EPSG:1833** (3 translasi, 3 rotasi, 1 faktor skala), diterapkan pada koordinat ID74 → WGS 84. Seluruh perhitungan jarak/luas dilakukan setelah proyeksi ke **EPSG:32647**.
- **Ketinggian:** tinggi ortometrik dihitung dengan **H = h − N**, dengan h = tinggi elipsoid GPS dan N = undulasi geoid (InaGeoid; EGM2008 sebagai pembanding global). Profil elevasi jalur dibaca dari Copernicus DEM (berkas DEMNAS belum tersedia; SRTM90 dipakai sebagai pembanding konsistensi vertikal).
- **Layer "arsip ID74" dibuat secara transparan:** proyek ini **tidak** memiliki data pipa PDAM asli berdatum ID74. Untuk mendemonstrasikan integrasinya, layer ID74 di folder data adalah hasil **transformasi balik** (WGS 84 → ID74) dari titik fasilitas, dibuat dengan parameter yang sama dan didokumentasikan di register data. Ia mensimulasikan arsip lama agar proses integrasi (transformasi, pergeseran posisi, uji bias) dapat ditunjukkan end-to-end — dan selalu dilabeli sebagai simulasi terdokumentasi, bukan data PDAM asli.
- **Jalur pipa adalah pemodelan:** geometri jalur mengikuti jaringan jalan dari OSRM di antara fasilitas utama. Ia mewakili *cara* jaringan divisualkan dan diuji datumnya, bukan posisi pipa bawah tanah yang sebenarnya.
- **Diagnosis bias (Materi 13–14):** galat posisi sebelum transformasi diperiksa polanya — bila |mean error| mendekati RMSE, galat didominasi bias sistematis (khas kesalahan datum) dan harus **dikoreksi** dengan transformasi, bukan dirata-rata. Panel sebelum/sesudah di aplikasi web menampilkan perbandingan ini dari berkas titik uji.

### Hasil geodesi (terhitung, bukan klaim)

Angka berikut dihitung oleh `scripts/transformasi_id74.py` dan `scripts/tambah_elevasi.py`, dan dapat diperiksa di `data/uji_posisi.csv` serta `data/profil_elevasi.json`:

- **Pergeseran datum ID74 ↔ WGS 84 di wilayah kajian: rata-rata 28,447 m** (rentang 28,377–28,486 m pada 558 titik fasilitas). Pergeseran yang besar dan hampir seragam ini adalah wujud bias sistematis datum: data arsip ID74 yang langsung ditumpuk dengan GPS WGS 84 tanpa transformasi akan meleset sekitar **28,4 m** — jauh melampaui toleransi pemetaan jaringan.
- **Residu uji round-trip maksimum 0,000004 m** (ID74 → WGS 84 → ID74): implementasi transformasi bolak-balik konsisten secara numerik. Ini adalah uji konsistensi transformasi, **bukan** akurasi posisi terhadap titik kontrol lapangan (lihat status akurasi posisi independen di *Evaluasi kualitas*).
- **Elevasi fasilitas air: 0–141 m dpl** (Copernicus DEM via Open-Meteo; terisi pada 558 dari 558 fasilitas) — rentang yang relevan untuk analisis tekanan gravitasi jaringan.
- **Profil rute pemodelan terpanjang: 31,143 km** (rute OSRM IPA PDAM Tirtasari Binjai → Menara air; jarak segmen menurut OSRM 31,132 km) dengan 25 sampel elevasi (24–39 m dpl di sepanjang rute), tersimpan di `data/profil_elevasi.json` dan divisualkan di aplikasi web.

## Evaluasi kualitas

Seluruh metrik di bawah ini **dihitung** oleh `scripts/hitung_kualitas.py` dan ditulis ke `data/hasil_kualitas.json`; tab **Evaluasi Kualitas** di aplikasi web membaca file yang sama. Tidak ada angka hasil yang ditulis tangan — bila sebuah angka tidak ada di `hasil_kualitas.json`, angka itu bukan hasil proyek ini.

### Hasil terhitung

**1. Kelengkapan — LULUS.** Properti wajib (`osm_id`, `kategori`, `lon`, `lat`) terisi **100%** pada 558 fitur fasilitas (ambang ≥ 95%). Atribut `name` hanya terisi **9,14% (51 dari 558)** — ini karakteristik data komunitas OpenStreetMap, bukan kesalahan penarikan: 500 dari 558 fitur adalah `storage_tank` (tangki penyimpanan air) yang di OSM memang mayoritas dipetakan tanpa nama, dan fitur `reservoir_covered` pun umumnya tidak bernama. Kekosongan itu dicatat apa adanya, tidak diisi karangan; konsekuensinya dibahas sebagai cacat (a) pada Dokumen Tahap 1.

**2. Keunikan — LULUS.** 558 `osm_id` unik, **0 duplikat**.

**3. Konsistensi & topologi — 1 TEMUAN (ambang harfiah tidak lulus).** Dari 558 titik fasilitas, **1 titik berada di luar bbox wilayah kajian**: titik pusat relation/8593713 (Sei Wampu) — geometri sungainya sendiri masuk ke wilayah kajian, tetapi titik pusat relation-nya jatuh tepat di sebelah barat bbox (lon 98,335; bbox kajian mulai 98,40). Sementara itu **1.567 segmen rute diperiksa dan 0 segmen rusak/nol**. Karena ambang materi adalah error topologi = 0, hitungan ini tercatat **error topologi = 1** dan dinyatakan apa adanya. Temuan ini adalah artefak kriteria uji (titik pusat vs bbox), bukan geometri yang rusak; mitigasinya: pada pengolahan berikutnya kriteria titik-di-dalam-bbox untuk fitur relation diganti dengan uji irisan geometri terhadap bbox.

**4. Konsistensi datum — TERHITUNG.** Pergeseran ID74 ↔ WGS 84 rata-rata **28,447 m** dengan residu round-trip maksimum **0,000004 m** (rincian di *Hasil geodesi*). **Akurasi posisi independen (RMSE/CE90 terhadap titik kontrol/citra) berstatus belum tersedia**: proyek ini belum memiliki titik kontrol independen, sehingga RMSE/CE90 posisi tidak diklaim dan tidak dikarang.

**5. Konsistensi vertikal antar-sumber DEM — TERHITUNG.** Elevasi Copernicus DEM (via Open-Meteo) dibandingkan dengan SRTM90 (via OpenTopodata) pada 558 titik yang sama: **selisih rata-rata +0,143 m, RMSE selisih 1,866 m**, selisih mutlak maksimum 14,0 m. Ini adalah uji *konsistensi antar-sumber*, bukan akurasi absolut terhadap titik kontrol lapangan.

**6. Akurasi klasifikasi tutupan lahan — TIDAK LULUS ambang.** Uji ini menilai keandalan poligon tutupan lahan OpenStreetMap (prediksi — poligon yang sama yang kini menjadi layer `data/tutupan_lahan.geojson`, 1.350 poligon) terhadap referensi independen **ESA WorldCover 2021** pada 75 titik uji acak terstratifikasi (25 titik per kelas; titik dan label tersimpan di `data/titik_validasi.geojson`).

Matriks konfusi (baris = prediksi OSM, kolom = referensi WorldCover):

| Prediksi \ Referensi | Vegetasi | Terbangun | Badan Air & Terbuka | Total |
|---|---|---|---|---|
| Vegetasi | 22 | 3 | 0 | 25 |
| Terbangun | 8 | 17 | 0 | 25 |
| Badan Air & Terbuka | 13 | 0 | 12 | 25 |
| **Total** | **43** | **20** | **12** | **75** |

| Kelas | Producer's Accuracy | User's Accuracy |
|---|---|---|
| Vegetasi | 0,51 | 0,88 |
| Terbangun | 0,85 | 0,68 |
| Badan Air & Terbuka | 1,00 | 0,48 |

**Overall Accuracy = 68,0%** (ambang ≥ 85%) dan **Cohen's Kappa = 0,52** (ambang ≥ 0,80; kategori Landis & Koch: *sedang*) — **gerbang klasifikasi TIDAK lulus**. Lihat *Interpretasi & Tindakan* di bawah; hasil ini dilaporkan apa adanya dan tidak diubah.

**7. Audit 7 dimensi.** Skor total **95,42 / 100** (kategori *Sangat Baik* pada rentang materi: 85–100 Sangat Baik; 70–84 Baik; 55–69 Cukup; <55 Kurang), dihitung dari hasil-hasil di atas dengan aturan penskoran eksplisit di kepala `scripts/hitung_kualitas.py`: akurasi 68,0 (dari OA), presisi 100, kelengkapan 100, konsistensi 99,95, validitas 100, ketepatan waktu 100, keunikan 100. Perlu dibaca jujur: skor total yang tinggi ini **tidak** membatalkan kegagalan gerbang klasifikasi pada butir 6 maupun temuan topologi pada butir 3 — semuanya dilaporkan berdampingan.

### Interpretasi & Tindakan

**(a) Apa yang sebenarnya gagal — dan apa yang tidak.** Uji klasifikasi pada butir 6 menilai *keandalan tutupan lahan OpenStreetMap terhadap ESA WorldCover 2021*. Ia **bukan** uji atas dataset inti proyek ini. Dataset inti TIRTA — titik fasilitas air dan jalur pemodelan — **lulus** gerbang yang relevan untuknya: kelengkapan properti wajib 100%, keunikan bersih, konsistensi datum terverifikasi (residu round-trip 0,000004 m), dan konsistensi vertikal antar-DEM RMSE 1,866 m; satu-satunya temuan topologinya adalah artefak kriteria bbox pada titik pusat satu relation (butir 3), dengan 0 segmen rute rusak. Kegagalan berada pada layer tutupan lahan pihak ketiga yang semula dipertimbangkan sebagai konteks analisis, bukan pada data jaringan airnya.

**(b) Pola kesalahan dan penyebab yang masuk akal.** Kesalahan terkonsentrasi pada kelas Vegetasi: 13 titik yang diprediksi OSM sebagai "Badan Air & Terbuka" ternyata berlabel Vegetasi di WorldCover, dan Producer's Accuracy Vegetasi hanya 0,51 (22 dari 43 titik referensi Vegetasi tertangkap prediksi). Penyebab yang masuk akal: (i) poligon `landuse`/`natural` OSM digambar kasar dan tidak selalu mutakhir; (ii) perbedaan tahun — referensi WorldCover 2021 dibandingkan dengan OSM perolehan 2026, sehingga perubahan tutupan lahan nyata ikut terbaca sebagai ketidaksepakatan; (iii) kelas mangrove dan vegetasi pesisir Medan yang pada poligon OSM kerap tercatat sebagai lahan terbuka/badan air, sedangkan WorldCover membacanya sebagai vegetasi. WorldCover sendiri adalah produk klasifikasi global 10 m — independen dari OSM, tetapi bukan survei lapangan.

**(c) Tindakan yang diambil.** Sesuai prinsip, hasil di bawah ambang **didiagnosis dan ditindaklanjuti, bukan diutak-atik**:

1. Tutupan lahan OSM **diturunkan statusnya menjadi layer konteks saja** di aplikasi web — ia tidak dipakai sebagai dasar analisis apa pun dalam proyek ini, dan statusnya dinyatakan terbuka di README ini.
2. Temuan ini **dilaporkan apa adanya** — matriks konfusi, OA, PA, UA, dan Kappa di atas adalah angka hasil perhitungan pertama dan satu-satunya.
3. **Titik uji dan label tidak diubah setelah hasil diketahui.** Tidak ada titik yang digeser, dibuang, atau dilabeli ulang untuk menaikkan OA/Kappa; `data/titik_validasi.geojson` dan `data/hasil_kualitas.json` adalah berkas asli hasil perhitungan.
4. Perbaikan yang benar — bila dikerjakan — adalah mengganti sumber tutupan lahan (mis. klasifikasi terbimbing dari citra dengan sampel lapangan) sebagai pekerjaan terpisah dengan uji baru, bukan menyunting uji yang sudah berjalan.

## Cara mereproduksi

```bash
# 1) Bangun ulang dataset dari sumbernya (butuh koneksi internet; API publik, tanpa akun)
python scripts/ambil_data.py

# 2) Perluas dataset ke bbox metropolitan + layer konteks (batas kota, kecamatan, sungai, tutupan lahan)
python scripts/perkaya_data.py
python scripts/perkaya_lanjutan.py

# 3) Transformasi datum + uji round-trip, lalu ambil elevasi & profil rute
python scripts/transformasi_id74.py
python scripts/tambah_elevasi.py

# 4) Hitung metrik kualitas (termasuk membuat titik validasi & membaca ESA WorldCover)
python scripts/hitung_kualitas.py
#    → menulis data/hasil_kualitas.json

# 5) Perbarui proyek QGIS mengikuti dataset terkini
python scripts/perbarui_qgis.py

# 6) Jalankan aplikasi web
python -m http.server 8000
#    → http://localhost:8000/web/
```

Proyek QGIS dapat dibuka dari `qgis/tirta.qgz` untuk memeriksa layer dan gaya yang sama dengan yang ditampilkan di web.

## Publikasi

Proyek ini diterbitkan sebagai repositori GitHub publik bernama **`tirta-webgis-medan`** dengan demo tayang di GitHub Pages. Langkah penerbitannya:

1. Buat repositori kosong bernama `tirta-webgis-medan` (Public, tanpa README/.gitignore/license awal — folder proyek ini sudah berisi README dan seluruh berkasnya).
2. Dari root folder proyek ini, inisialisasi dan unggah seluruh isinya:

   ```bash
   git init -b main
   git add .
   git commit -m "TIRTA: WebGIS SDG 6 jaringan air bersih Kota Medan (dataset, proyek QGIS, aplikasi web, evaluasi kualitas)"
   git remote add origin https://github.com/GabzyP/tirta-webgis-medan.git
   git push -u origin main
   ```

3. Aktifkan GitHub Pages di **Settings → Pages**: sumber *Deploy from a branch*, branch `main`, folder `/(root)`.
4. Aplikasi tayang di **`https://gabzyp.github.io/tirta-webgis-medan/web/`** — Pages disajikan dari root repo karena `web/index.html` memuat data melalui jalur relatif `../data/...`; alamat tanpa `/web/` akan menampilkan README repo (perilaku bawaan GitHub Pages).
5. Setelah URL demo terkonfirmasi dapat dibuka, tautan pada bagian *Live demo* di atas diisi dengan URL tersebut.

## Keterbatasan (dinyatakan terbuka)

- **Jalur pipa adalah pemodelan** mengikuti jaringan jalan (OSRM), **bukan data resmi PDAM Tirtanadi**; proyek ini tidak mengklaim posisi pipa bawah tanah yang sebenarnya.
- **Layer ID74 adalah simulasi terdokumentasi** (transformasi balik dari geometri WGS 84), bukan arsip pipa asli era 1990-an.
- **Belum ada uji akurasi posisi independen.** Konsistensi transformasi datum dibuktikan lewat uji round-trip (residu maksimum 0,000004 m), tetapi RMSE/CE90 posisi terhadap titik kontrol atau citra referensi **belum tersedia** — tidak ada pengukuran GNSS geodetik maupun titik kontrol independen dalam proyek ini, dan angka itu tidak dikarang. Referensi uji klasifikasi adalah ESA WorldCover 2021 (produk klasifikasi global 10 m), **bukan survei lapangan**.
- **Cakupan fasilitas mengikuti kelengkapan OpenStreetMap** untuk Medan metropolitan — fasilitas air yang belum dipetakan di OSM tidak akan muncul, dan kelengkapan atribut OSM berbeda-beda antar-fitur (paling terasa pada atribut `name`: hanya 51 dari 558 fitur yang bernama, karena mayoritas fitur adalah tangki penyimpanan yang dipetakan komunitas tanpa nama).
- **Data BIG diperoleh via ArcGIS REST publik** (kecamatan RBI: `data/kecamatan_big.geojson`) + **layanan WMS batas Kota Medan (Pemko Medan)**; **berkas DEMNAS masih belum** diperoleh (gerbang login portal), sehingga elevasi memakai Copernicus DEM + SRTM, dan batas kota di peta sementara memakai cadangan OpenStreetMap.

## Checklist pemenuhan rubrik

Status di bawah ini adalah hasil pemeriksaan berkas repo — item yang buktinya belum ada file-nya dinyatakan belum, bukan dianggap ada.

### Pemenuhan WebGIS

| Kriteria (bobot) | Syarat | Bukti di repo | Status |
|---|---|---|---|
| Peta tampil & stabil (20%) | Basemap termuat, peta Leaflet tanpa error | `web/index.html`, `web/css/style.css`, `web/js/app.js` | Terpenuhi — peta Leaflet & 4 basemap termuat |
| Data spasial terikat (25%) | Data GeoJSON + atribut, marker/popup sesuai data | `data/fasilitas_air.geojson` (558 fitur), `data/jalur_pemodelan.geojson`, layer konteks (`batas_kota`, `kecamatan`, `kecamatan_big`, `sungai`, `tutupan_lahan`), `data/mentah/`, `data/register_data.csv` | Terpenuhi — file data dan data mentahnya ada |
| Interaktivitas (25%) | Layer control, event, geolocation/ukur, interaksi tambahan | `web/index.html`, `web/js/app.js` (kontrol layer, pencarian, filter kategori, ukur jarak, geolokasi, fokus fasilitas) | Terpenuhi — fitur interaktif berjalan |
| Desain & aksesibilitas (15%) | Responsif, atribusi, kontras, legenda | `web/css/style.css`, `web/css/halaman.css`, `web/index.html` | Terpenuhi — antarmuka terang responsif |
| Dokumentasi & publikasi (15%) | README jelas, live demo GitHub Pages | README ini; tautan demo masih placeholder | **Sebagian** — README ada, GitHub Pages belum diaktifkan (lihat bagian *Publikasi*) |

### Pemenuhan Evaluasi Kualitas Data

| Kriteria (bobot) | Syarat | Bukti di repo | Status |
|---|---|---|---|
| Desain uji kualitas (20%) | Metrik, sampel, toleransi terdokumentasi | Bagian *Evaluasi kualitas* README ini + `DOKUMENTASI.md` + `data/titik_validasi.geojson` | Terpenuhi — desain uji terdokumentasi dan berkas titik ujinya ada |
| Perhitungan metrik (25%) | OA, PA, UA, Kappa, RMSE, CE90 terhitung benar | `scripts/hitung_kualitas.py` → `data/hasil_kualitas.json` | Terpenuhi untuk metrik yang terhitung — OA/PA/UA/Kappa, kelengkapan, topologi, konsistensi datum & vertikal terhitung dari data; RMSE/CE90 posisi independen **belum tersedia** (belum ada titik kontrol independen — dinyatakan terbuka, bukan dikarang) |
| Interpretasi & tindakan (25%) | Kesimpulan kualitas + rekomendasi perbaikan | Subbagian *Interpretasi & Tindakan* di README ini dan `web/evaluasi.html` | Terpenuhi — termasuk pelaporan jujur gerbang klasifikasi yang tidak lulus (OA 68,0%, Kappa 0,52) beserta tindakannya |
| Visualisasi hasil (15%) | Tabel, grafik, peta sebaran error | Halaman `web/evaluasi.html` & `web/js/evaluasi.js` (membaca `hasil_kualitas.json` & `fasilitas_id74.geojson`) | Terpenuhi — KPI, sebaran ΔE/ΔN, matriks konfusi, grafik PA/UA, audit 7 dimensi, dan Lab Kualitas |
| Dokumentasi & publikasi (15%) | README, laporan uji, live demo | README ini; laporan uji = `data/hasil_kualitas.json` | **Sebagian** — README dan laporan uji ada; live demo belum (GitHub Pages menunggu penerbitan repo, lihat bagian *Publikasi*) |

### Bukti pendukung lain

| Syarat | Bukti | Status |
|---|---|---|
| Dataset dari ≥ 3 sumber berbeda | Tabel *Sumber data* di atas; `data/register_data.csv`; `data/mentah/` | Terpenuhi — OSM, OSRM, BIG (parameter/geoid + kecamatan RBI via ArcGIS REST), Copernicus DEM; berkas DEMNAS masih belum diperoleh (gerbang login portal) |
| Perangkat mata kuliah: QGIS | `qgis/tirta.qgz`, `qgis/tirta.qgs` | Terpenuhi — proyek QGIS ada dan kini memuat **8 layer** (fasilitas air, jalur pemodelan, titik validasi, sungai, tutupan lahan, kecamatan, batas kota, dan basemap OpenStreetMap); berkas gaya `.qml` saat ini tersedia untuk layer fasilitas (`qgis/fasilitas_air.qml`), belum per layer, dan tangkapan layar QGIS belum disertakan |

---
