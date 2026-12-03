# DOKUMENTASI PROYEK SIG — TIRTA
## Identifikasi Masalah, Metode Spasial &amp; Evaluasi Kualitas Dataset

**Proyek:** TIRTA — *Transformasi, Integrasi, dan Referensi Terpadu Air Bersih Kota Medan*

---

## 1. Identitas

| Unsur | Isi |
|---|---|
| **Nama proyek** | TIRTA — Transformasi, Integrasi, dan Referensi Terpadu Air Bersih Kota Medan |
| **Penyusun** | Gabriel Glenn Peter Pardede — NIM 241712041 |
| **Mata kuliah** | Sistem Informasi Geografis (SIG) |
| **Dosen pengampu** | Dr. Syahriol Sitorus, M.IT |
| **Track SDG** | **SDG 6 — Air Bersih dan Sanitasi Layak** |
| **Target utama** | akses universal dan merata terhadap air minum yang aman dan terjangkau untuk semua |
| **Target pendukung** | mendukung dan memperkuat partisipasi masyarakat lokal dalam memperbaiki pengelolaan air dan sanitasi (data fasilitas yang terbuka dan dapat diverifikasi publik menjadi prasyarat partisipasi itu) |
| **Wilayah studi** | Kota Medan dan lingkar metropolitan Sunggal–Delitua (Deli Serdang), Sumatera Utara |
| **Perangkat** | QGIS (proyek `qgis/tirta.qgz`), WebGIS Leaflet, skrip Python yang dapat direproduksi |

---

## 2. Latar Belakang & Masalah

### Gejala yang teramati

1. Peta jaringan pipa lama **tidak cocok dengan posisi GPS di lapangan** — ada selisih posisi yang besar dan berpola seragam antara posisi pada peta arsip dan posisi hasil pengukuran modern.
2. Sebagian wilayah layanan **sulit dipetakan ketinggiannya secara andal**, padahal tekanan air gravitasi sangat ditentukan oleh beda tinggi antara instalasi, menara air, dan pelanggan.
3. Data fasilitas air **tersebar di berbagai sumber dengan datum dan format yang berbeda-beda** (arsip instansi, peta komunitas, model elevasi global), tanpa dokumentasi integrasi yang dapat diperiksa ulang.

### Masalah inti

> Data jaringan air bersih Kota Medan berasal dari dua era kerangka acuan yang berbeda — arsip berdatum **ID74 (era 1990-an)** dan pengukuran modern berdatum **WGS 84** — tanpa integrasi yang terdokumentasi, sehingga posisi dan ketinggian fasilitas **tidak dapat digabungkan secara andal** untuk perencanaan dan pemantauan layanan air bersih (SDG 6, Target 6.1).

### Bukti terukur dari proyek ini

Gejala di atas bukan sekadar dugaan. Dengan parameter transformasi resmi BIG (Helmert 7-parameter, EPSG:1833), pergeseran posisi antara datum ID74 dan WGS 84 pada 558 titik fasilitas air di wilayah kajian terhitung **rata-rata 28,447 m** (rentang 28,377–28,486 m; tercatat di `data/uji_posisi.csv`). Artinya: data arsip ID74 yang langsung ditumpuk dengan data GPS WGS 84 tanpa transformasi akan **meleset sekitar 28,4 m secara sistematis** — cukup untuk menempatkan pipa dan fasilitas di sisi jalan yang salah. Uji bolak-balik (round-trip) transformasinya sendiri konsisten secara numerik (residu maksimum 0,000004 m), sehingga pergeseran ini murni perbedaan datum, bukan kesalahan hitung.

### Pihak terdampak

| Pihak | Dampak bila masalah tidak ditangani |
|---|---|
| Pelanggan / penduduk wilayah layanan PDAM Tirtanadi | Perencanaan perluasan dan pemerataan akses air minum (Target 6.1) bertumpu pada peta yang meleset |
| Operator jaringan (PDAM Tirtanadi) | Lokasi aset dan perencanaan tekanan/gravitasi jaringan tidak dapat diverifikasi dari peta |
| Pemerintah Kota Medan | Kebijakan layanan air bersih dan pelaporan capaian SDG 6 memakai basis data spasial yang tidak konsisten datumnya |

### Dimensi spasial — 5W + 1H + Where

| Unsur | Uraian |
|---|---|
| **What** | Ketidakkonsistenan posisi (±28,4 m) dan ketinggian data fasilitas & jaringan air bersih akibat campuran datum ID74 dan WGS 84 tanpa integrasi terdokumentasi |
| **Who** | Pelanggan PDAM Tirtanadi, operator jaringan, Pemerintah Kota Medan (lihat tabel terdampak) |
| **Where** | Kota Medan, diperluas ke lingkar metropolitan **Sunggal–Delitua (Deli Serdang)** tempat instalasi pengolahan air utama berada |
| **When** | Arsip jaringan era **1990-an** (datum ID74) berhadapan dengan data modern **2021–2026** (ESA WorldCover 2021; data OSM & DEM terkini) |
| **Why** | Perbedaan datum geodetik dan ellipsoid acuan: ID74 memakai ellipsoid Indonesian 1974, sedangkan GPS modern memakai WGS 84 — tanpa transformasi, kedua kerangka itu berbeda puluhan meter di wilayah Medan |
| **How** | Integrasi dilakukan dengan **transformasi Helmert 7-parameter resmi BIG (EPSG:1833)**, harmonisasi seluruh layer ke WGS 84 / analisis UTM Zona 47N (EPSG:32647), dan koreksi tinggi ortometrik **H = h − N** (geoid InaGeoid), disertai uji kualitas terhitung pada setiap dataset |

---

## 3. Pertanyaan Penelitian Spasial

Empat pertanyaan berikut dirumuskan agar **dapat dijawab oleh data yang benar-benar tersedia dan operasi SIG yang dinyatakan pada Bagian 5**:

| # | Pertanyaan | Cara menjawabnya |
|---|---|---|
| **Q1** | Seberapa besar pergeseran posisi antara datum ID74 dan WGS 84 di wilayah layanan, dan bagaimana polanya (acak atau sistematis)? | Transformasi Helmert EPSG:1833 pada titik fasilitas; statistik pergeseran per titik (`data/uji_posisi.csv`) — hasil tahap ini: rata-rata 28,447 m, rentang sempit 28,377–28,486 m pada 558 titik → pola **sistematis** (bias datum), bukan galat acak |
| **Q2** | Bagaimana sebaran fasilitas air bersih terhadap sungai dan tutupan lahan di sekitarnya? | Overlay/intersect titik fasilitas × layer sungai × layer tutupan lahan (dengan status tutupan lahan OSM sebagai layer konteks — lihat mitigasi Bagian 7) |
| **Q3** | Wilayah mana saja yang terjangkau jalur distribusi dalam radius layanan tertentu dari fasilitas dan jalur utama? | Analisis buffer & proximity pada titik fasilitas dan jalur pemodelan mengikuti jaringan jalan (OSRM) |
| **Q4** | Bagaimana profil elevasi jalur utama memengaruhi potensi tekanan gravitasi jaringan? | Analisis jaringan + pembacaan DEM di sepanjang jalur — hasil tahap ini: elevasi fasilitas 0–141 m dpl (558 titik terisi penuh); profil rute terpanjang 31,143 km dengan 25 sampel elevasi 24–39 m dpl (`data/profil_elevasi.json`) |

---

## 4. Wilayah & Unit Analisis

| Unsur | Penetapan | Alasan |
|---|---|---|
| **Lokasi** | Kota Medan, diperluas ke lingkar metropolitan Sunggal–Delitua (Deli Serdang) | Instalasi pengolahan air utama yang melayani Medan berada di lingkar metro ini; membatasi wilayah hanya pada batas kota akan memutus jaringan dari sumbernya |
| **Unit analisis** | **Kelurahan**, dengan konteks agregasi **kecamatan** | Kelurahan adalah unit administrasi terkecil yang relevan untuk pemerataan akses layanan (Target 6.1); kecamatan dipakai sebagai konteks tampilan dan agregasi |
| **Skala peta induk** | **1:50.000** | Cakupan seluruh kota + lingkar metro pada satu lembar/panel |
| **Skala panel detail** | **1:25.000** | Detail per fasilitas dan segmen jalur untuk pemeriksaan posisi hasil transformasi |

---

## 5. Rencana Metode

| Metode | Operasi | Menjawab | Masukan utama |
|---|---|---|---|
| **Transformasi datum** | Helmert 7-parameter BIG **EPSG:1833** (ID74 ↔ WGS 84); koreksi tinggi ortometrik H = h − N (InaGeoid); analisis dalam EPSG:32647 | **Q1** | Parameter resmi BIG; titik fasilitas |
| **Overlay / Intersect** | Tumpuk susun titik fasilitas × sungai × tutupan lahan; intersect untuk membaca lingkungan setiap fasilitas | **Q2** | Fasilitas OSM, sungai OSM, tutupan lahan (konteks) |
| **Buffer & Proximity** | Buffer radius layanan pada fasilitas & jalur; jarak terdekat fasilitas–sungai dan fasilitas–permukiman | **Q3** | Fasilitas, jalur pemodelan OSRM |
| **Analisis jaringan & DEM** | Jalur mengikuti jaringan jalan (OSRM); profil elevasi dari DEM di sepanjang rute; statistik beda tinggi antar-simpul | **Q4** | Jalur OSRM, Copernicus DEM (berkas DEMNAS belum diperoleh — gerbang login portal), geoid |

Setiap metode hanya memakai dataset yang lulus gerbang kualitas pada Bagian 7; dataset yang tidak lulus diturunkan statusnya dan tidak menjadi dasar analisis.

---

## 6. Dataset & Sumber (Prioritas)

Skor prioritas 1–5: **5 = kritis** (proyek tidak berjalan tanpanya), **1 = pelengkap**.

| # | Dataset | Penyedia | Format | Tahun | Skor | Alasan singkat |
|---|---|---|---|---|---|---|
| 1 | Fasilitas air bersih — 558 fitur (tangki penyimpanan 500, badan air bernama 44, menara air 5, reservoir tertutup 4, titik air minum 3, instalasi pengolahan air 1, kantor utilitas air 1) | OpenStreetMap via Overpass API | GeoJSON (titik, `osm_id` asli per fitur) | 2026 | **5** | Dataset inti proyek — posisi fasilitas yang ditransformasikan dan diuji; ditarik dari bbox Kota Medan lalu diperluas ke bbox metropolitan (Sunggal–Delitua) |
| 2 | Parameter transformasi datum ID74 ↔ WGS 84 + model geoid | BIG — EPSG:1833; InaGeoid | Parameter Helmert 7 (dX −1,977; dY −13,060; dZ −9,993 m; Rx −0,364″; Ry −0,254″; Rz −0,689″; dS −1,037 ppm) | Acuan resmi BIG | **5** | Jantung geodesi proyek — tanpanya integrasi dua datum tidak dapat dilakukan secara resmi |
| 3 | Jalur antar-fasilitas mengikuti jaringan jalan (4 segmen; terpanjang 31,132 km dari IPA PDAM Tirtasari Binjai) | OSRM (jaringan jalan berbasis OSM) | GeoJSON (garis rute) | 2026 | **4** | Membentuk jalur pemodelan untuk buffer, jaringan, dan profil elevasi — dinyatakan terbuka sebagai pemodelan, bukan data pipa resmi PDAM |
| 4 | Elevasi permukaan di titik fasilitas & sepanjang rute | Copernicus DEM via Open-Meteo Elevation API | Nilai elevasi per titik (resolusi DEM ±30 m) | 2026 | **4** | Dasar analisis ketinggian & tekanan gravitasi (Q4); terisi pada 558 dari 558 fasilitas, rentang terukur 0–141 m dpl |
| 5 | Elevasi pembanding independen | SRTM90 via OpenTopodata API | Nilai elevasi per titik | 2026 | **3** | Pembanding silang antar-sumber DEM untuk uji konsistensi vertikal |
| 6 | Referensi klasifikasi tutupan lahan | ESA WorldCover 2021 v200 (COG, bucket S3 publik ESA) | GeoTIFF 10 m (kode kelas raster) | 2021 | **3** | Referensi **independen** untuk uji akurasi klasifikasi (OA/Kappa) — bukan survei lapangan |
| 7 | Tutupan lahan (poligon) — 1.350 poligon (Vegetasi 277, Terbangun 289, Badan Air & Terbuka 784) | OpenStreetMap (`landuse`/`natural`/`leisure`) | GeoJSON (poligon, 3 kelas) | 2026 | **2** | Layer konteks untuk overlay Q2 — **diturunkan statusnya** setelah gagal gerbang akurasi (Bagian 7); poligonnya juga menjadi sumber label prediksi uji klasifikasi |
| 8 | Batas administrasi Kota Medan | BIG / Pemko Medan via Ina-Geoportal (layanan WMS “ADMINISTRASI KOTA MEDAN”, https://geoportal.medan.go.id/geoserver/palapa/wms?service=WMS) | Layanan WMS | — | **2** | Layer teridentifikasi sebagai **layanan WMS** (bukan berkas unduhan); batas kota di peta sementara memakai cadangan OSM dan dicatat di register data. Poligon **kecamatan** resmi BIG sudah diperoleh via ArcGIS REST — lihat baris 9 |
| 9 | RBI & DEMNAS Kota Medan | BIG via ArcGIS REST publik (geoservices.big.go.id) / portal DEMNAS | GeoJSON (hasil query REST) / GeoTIFF | Edisi Juni 2026 (geodatabase batas wilayah) | **3** | **Sebagian diperoleh**: batas kecamatan RBI via ArcGIS REST (`data/kecamatan_big.geojson`, 39 fitur: 21 Kota Medan + 18 Deli Serdang). Layanan REST sungai & jalan RBI 25K bernama nasional **tidak ditemukan** di server BIG (hanya paket regional provinsi lain) — hidrografi/jalan tetap OSM/OSRM. **Berkas DEMNAS belum tersedia** (unduhan portal bergate login); selama belum tersedia, elevasi memakai Copernicus DEM dengan pembanding SRTM90 |
| 10 | Layer konteks wilayah: batas kota (1 poligon), kecamatan (21 poligon), sungai (122 segmen, 31 nama sungai) | OpenStreetMap via Overpass API | GeoJSON (poligon & garis) | 2026 | **3** | Kerangka wilayah untuk overlay Q2 dan tampilan peta; batas & kecamatan OSM menjadi cadangan selama batas kota resmi hanya tersedia sebagai layanan WMS (baris 8), dan sungai OSM mengisi ketiadaan layanan sungai RBI untuk wilayah ini (baris 9) |

Seluruh dataset dan status perolehannya tercatat di `data/register_data.csv`; respons mentah penarikan API tersimpan di `data/mentah/` untuk ketertelusuran.

---

## 7. Matriks Kualitas & Mitigasi

### 7.1 Hasil terukur per dimensi kualitas

Dihitung oleh `scripts/hitung_kualitas.py` dan tersimpan di `data/hasil_kualitas.json`. Skor total audit 7 dimensi: **95,42 / 100** — dicantumkan dengan catatan bahwa skor tinggi ini **tidak** membatalkan kegagalan gerbang klasifikasi pada dimensi akurasi maupun temuan topologi pada dimensi konsistensi.

| Dimensi | Hasil terukur proyek ini | Keterangan |
|---|---|---|
| **Akurasi** | Skor 68,0 — dari uji klasifikasi: **OA 68,0%**, **Kappa 0,52** (ambang: OA ≥ 85%, Kappa ≥ 0,80 → **tidak lulus**) | Uji tutupan lahan OSM vs ESA WorldCover 2021, 75 titik uji terstratifikasi (25/kelas); PA per kelas: Vegetasi 0,51 · Terbangun 0,85 · Badan Air & Terbuka 1,00; UA: 0,88 · 0,68 · 0,48. Akurasi **posisi** independen (RMSE/CE90) belum tersedia — lihat cacat (c) |
| **Presisi** | Skor 100 — median 7 desimal pada koordinat fasilitas | Konsisten dengan ketelitian koordinat hasil penarikan API |
| **Kelengkapan** | Skor 100 — properti wajib (`osm_id`, `kategori`, `lon`, `lat`) terisi **100%** pada 558 fitur (ambang ≥ 95% → lulus); atribut `name` terisi **9,14%** (51/558) | Komposisi dataset: 500 tangki penyimpanan, 44 badan air bernama, 5 menara air, 4 reservoir tertutup, 3 titik air minum, 1 instalasi pengolahan air, 1 kantor utilitas air — rendahnya `name` adalah karakteristik data komunitas, lihat cacat (a) |
| **Konsistensi** | Skor 99,95 — **error topologi = 1**: titik pusat relation Sei Wampu jatuh tepat di barat bbox kajian (lon 98,335 < 98,40) walaupun geometri sungainya masuk wilayah kajian; 1.567 segmen rute diperiksa, **0 rusak**; konsistensi datum terverifikasi: residu round-trip maksimum 0,000004 m; konsistensi vertikal antar-DEM: selisih rata-rata +0,143 m, RMSE 1,866 m, maks mutlak 14,0 m | Terhadap ambang harfiah error = 0, temuan tunggal ini tercatat tidak lulus; sifatnya artefak kriteria titik-pusat vs bbox — lihat cacat (f). Konsistensi vertikal adalah uji antar-sumber, bukan akurasi absolut |
| **Validitas** | Skor 100 — seluruh fitur lolos aturan bentuk (geometri sah, koordinat dalam rentang, kategori dikenal, rute utuh) | Aturan validasi tertulis eksplisit di kepala skrip perhitungan |
| **Ketepatan waktu** | Skor 100 — dataset fasilitas mutakhir saat dihitung | Perbedaan tahun **antar-sumber** tetap menjadi batasan — lihat cacat (e) |
| **Keunikan** | Skor 100 — 558 `osm_id` unik, **0 duplikat** | Setiap fitur tertelusur ke elemen OSM aslinya |

### 7.2 Cacat yang ditemukan → dampak → rencana mitigasi

| # | Cacat yang ditemukan | Dampak | Rencana mitigasi |
|---|---|---|---|
| (a) | Atribut `name` kosong pada **90,86%** fitur (507 dari 558) — 500 tangki penyimpanan (`storage_tank`) dan sebagian besar fitur komunitas lain memang dipetakan tanpa nama di OSM; hanya 51 fitur yang bernama | Fasilitas tampil tanpa nama pada peta dan daftar; menyulitkan verifikasi identitas aset | Ini karakteristik data komunitas, dicatat apa adanya — bukan disembunyikan. Verifikasi lapangan / konfirmasi ke PDAM Tirtanadi pada tahap berikutnya. Selama belum terverifikasi, nama **dibiarkan kosong** — tidak diisi karangan |
| (b) | Tutupan lahan OSM **gagal gerbang akurasi** terhadap ESA WorldCover 2021: OA 68,0% (< 85%), Kappa 0,52 (< 0,80); kesalahan terbesar: 13 titik prediksi “Badan Air & Terbuka” berlabel Vegetasi pada referensi, PA Vegetasi hanya 0,51 | Tutupan lahan OSM tidak dapat dipercaya sebagai dasar analisis | **Diturunkan statusnya menjadi layer konteks saja** (untuk overlay Q2 bersifat indikatif, dinyatakan terbuka di README); tidak dipakai sebagai dasar analisis; titik uji & label **tidak diubah** setelah hasil diketahui; perbaikan yang benar adalah sumber/klasifikasi baru sebagai pekerjaan terpisah dengan uji baru |
| (c) | Akurasi posisi **independen** (RMSE/CE90 terhadap titik kontrol) **belum tersedia** — yang ada baru uji konsistensi round-trip transformasi (residu maks 0,000004 m), yang bukan akurasi posisi | Klaim ketelitian posisi terhadap lapangan belum dapat dibuat; CE90 belum dapat dibandingkan dengan toleransi skala peta keluaran | Rencana: pengukuran titik kontrol (GCP) dengan GNSS dan/atau interpretasi citra resolusi tinggi yang terverifikasi, lalu hitung RMSE & CE90 = 1,5175 × RMSE_2D. Sampai itu ada, status dinyatakan terbuka sebagai “belum tersedia” |
| (d) | Cakupan fasilitas **inti bernama** tetap tipis — penarikan sudah diperluas ke bbox metropolitan sehingga total fitur menjadi 558, tetapi yang bernama hanya 51; instalasi pengolahan air yang terpetakan hanya 1 (Pusat Pengolahan Air Minum PDAM Tirtasari Binjai) dan tidak ada stasiun pompa berlabel di OSM wilayah kajian | Peta belum mewakili seluruh aset jaringan air bersih Medan; analisis layanan bersifat parsial | Data resmi aset PDAM Tirtanadi sebagai pengembangan utama tahap berikutnya; selama itu belum ada, cakupan dinyatakan apa adanya |
| (e) | **Perbedaan tahun antar-sumber**: referensi WorldCover 2021 dibandingkan dengan data OSM perolehan 2026 | Sebagian “ketidaksepakatan” pada uji klasifikasi dapat berasal dari perubahan tutupan lahan nyata, bukan kesalahan data | Dicatat sebagai **batasan temporal** pada setiap pelaporan hasil uji; interpretasi OA/Kappa selalu menyebut rentang tahun kedua sumber |
| (f) | **Satu titik di luar bbox kajian**: titik pusat relation/8593713 (Sei Wampu) jatuh pada lon 98,335 — tepat di barat bbox (98,40) — walaupun geometri sungai itu sendiri masuk ke wilayah kajian; tercatat sebagai error topologi = 1 | Terhadap ambang harfiah error topologi = 0, uji konsistensi tercatat tidak lulus, padahal tidak ada geometri yang rusak (0 dari 1.567 segmen rute rusak) | Pada pengolahan berikutnya, kriteria titik-di-dalam-bbox untuk fitur relation diganti dengan **uji irisan geometri** terhadap bbox, agar pusat relation yang berada di luar kotak tidak lagi terhitung sebagai error; temuan saat ini dilaporkan apa adanya dan tidak disunting dari hasil hitung |

---

## 8. Lingkup Proyek

- Identifikasi dan perumusan masalah spasial beserta bukti terukurnya (pergeseran datum rata-rata 28,447 m pada 558 titik).
- Empat pertanyaan penelitian spasial (Q1–Q4) dan rencana metode yang menjawabnya.
- Penarikan dan registrasi dataset dari ≥ 3 sumber berbeda (OSM, OSRM, BIG, Copernicus DEM, SRTM, ESA WorldCover) — tercatat di `data/register_data.csv`.
- Transformasi datum Helmert EPSG:1833 dan pembuatan layer arsip ID74 sebagai simulasi terdokumentasi.
- Evaluasi kualitas dataset secara terhitung: kelengkapan, keunikan, topologi, konsistensi datum & vertikal, dan akurasi klasifikasi terhadap referensi independen — tersimpan di `data/hasil_kualitas.json`.
- Proyek QGIS (`qgis/tirta.qgz`) berisi 8 layer hasil harmonisasi.
- Aplikasi WebGIS Leaflet 3 halaman di `web/` (peta interaktif & direktori fasilitas, halaman evaluasi kualitas & Lab Kualitas, serta halaman katalog data & dokumentasi).
- Pengembangan lanjutan (di luar cakupan rilis saat ini): publikasi ke GitHub Pages, integrasi berkas DEMNAS dan batas administrasi kota resmi, serta pengukuran GCP untuk uji akurasi posisi independen (RMSE/CE90).

### Batasan yang dinyatakan jujur

- **Jalur adalah pemodelan** mengikuti jaringan jalan (OSRM) — **bukan data pipa resmi PDAM Tirtanadi**, dan tidak mengklaim posisi pipa bawah tanah yang sebenarnya.
- **Layer ID74 adalah simulasi terdokumentasi** (transformasi balik dari geometri WGS 84 dengan parameter BIG yang sama), bukan arsip pipa asli era 1990-an.
- **Referensi uji adalah produk global** (ESA WorldCover 2021, resolusi 10 m) — independen dari OSM, tetapi **bukan survei lapangan**; seluruh interpretasi kualitas dibaca dalam batas itu.
- Cakupan fasilitas mengikuti kelengkapan pemetaan komunitas OpenStreetMap untuk Medan dan lingkar metronya.

---
