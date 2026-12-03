# CATATAN PEROLEHAN DATA — TIRTA

Catatan ini merangkum sumber dan cara perolehan setiap dataset yang dipakai proyek TIRTA, Rincian teknis per dataset (datum/CRS asli, resolusi/skala, cakupan) tercatat di `data/register_data.csv`; respons mentah setiap penarikan tersimpan di `data/mentah/` agar asal-usul data dapat ditelusuri kembali.

## Dataset yang diperoleh lewat API publik

| Dataset | Sumber | Cara perolehan | Status |
|---|---|---|---|
| Fasilitas air bersih (558 fitur) | OpenStreetMap | Query Overpass API: bbox Kota Medan, lalu diperluas ke bbox metropolitan (lat 3,30–3,85, lon 98,40–99,00); tag `man_made` (water_works, water_tower, reservoir_covered, pumping_station, water_well, storage_tank), `amenity=drinking_water`, `office=water_utility`, `natural=water` bernama; deduplikasi per `osm_id`. Skrip: `scripts/ambil_data.py`, `scripts/perkaya_data.py` | Diperoleh |
| Batas kota (1 poligon), kecamatan (21), sungai (122 segmen, 31 nama), tutupan lahan (1.350 poligon) | OpenStreetMap | Query Overpass API untuk relation batas administrasi, way sungai bernama, dan poligon `landuse`/`natural`/`leisure`; kecamatan disaring secara geometris agar hanya yang berada di dalam poligon Kota Medan. Skrip: `scripts/perkaya_data.py`, `scripts/perkaya_lanjutan.py` | Diperoleh |
| Jalur pemodelan (4 segmen) | OSRM (jaringan jalan berbasis OpenStreetMap) | Rute berkendara antar fasilitas utama bernama; geometri mengikuti jaringan jalan. Jalur ini adalah pemodelan untuk studi datum — bukan data pipa resmi PDAM Tirtanadi | Diperoleh |
| Elevasi fasilitas & profil rute | Copernicus DEM via Open-Meteo Elevation API | Nilai elevasi dibaca pada koordinat setiap fasilitas (558 dari 558 berhasil) dan pada 25 titik sampel di sepanjang rute terpanjang. Skrip: `scripts/tambah_elevasi.py` | Diperoleh |
| Elevasi pembanding (SRTM90) | OpenTopodata API | Nilai elevasi pada titik yang sama dengan Copernicus DEM, untuk uji konsistensi vertikal antar-sumber (RMSE selisih 1,866 m). Dipanggil oleh `scripts/hitung_kualitas.py` | Diperoleh |
| Referensi klasifikasi (ESA WorldCover 2021) | ESA — bucket S3 publik, petak N03E096 | GeoTIFF (COG) dibaca per rentang (range-read) pada 75 titik uji, tanpa mengunduh berkas utuh; kode raster dipetakan ke 3 kelas tutupan lahan. Dipanggil oleh `scripts/hitung_kualitas.py` | Diperoleh |

## Dataset dari Badan Informasi Geospasial (BIG)

| Dataset | Cara perolehan | Status |
|---|---|---|
| Parameter transformasi ID74 ↔ WGS 84 (EPSG:1833) + model geoid InaGeoid | Acuan resmi BIG, dipakai sebagai konstanta terdokumentasi pada `scripts/transformasi_id74.py` | Dipakai |
| Batas kecamatan RBI (39 fitur: 21 Kota Medan + 18 Deli Serdang) | Query ArcGIS REST publik BIG (geoservices.big.go.id, layanan BATASWILAYAH/BATAS_KECAMATAN_AR) dengan envelope bbox Medan; hasil: `data/kecamatan_big.geojson`, mentah: `data/mentah/rest_big_kecamatan.json` | Diperoleh |
| Batas administrasi Kota Medan | Dataset Kota Medan pada Ina-Geoportal ternyata hanya tersedia sebagai **layanan peta WMS** Pemerintah Kota Medan (layer “ADMINISTRASI KOTA MEDAN”, https://geoportal.medan.go.id/geoserver/palapa/wms?service=WMS), bukan berkas unduhan SHP | Dicatat sebagai layanan rujukan; batas kota pada peta memakai poligon OpenStreetMap |
| Sungai & jalan RBI skala 25K | Layanan bernama HIDROGRAFI/Sungai_25K dan TRANSPORTASI/Jalan_25K **tidak ditemukan** pada server ArcGIS REST BIG (folder layanannya hanya berisi paket regional provinsi lain; respons error tersimpan di `data/mentah/rest_big_sungai.json` dan `rest_big_jalan.json`) | Tidak tersedia lewat jalur ini; sungai dan jalan pada proyek ini memakai data OpenStreetMap/OSRM |
| DEMNAS (model elevasi nasional BIG) | Unduhan DEMNAS kini berada di dalam Ina-Geoportal (halaman Unduh Data → Demnas) dan **bergate login**; alamat lama di tides.big.go.id sudah tidak dapat dijangkau. Lembar DEMNAS berupa berkas GeoTIFF berkode nomor lembar | Delapan lembar DEMNAS seri 0619 (0619-24, 0619-33, 0619-34, 0619-52, 0619-54, 0619-61, 0619-62, 0619-63) telah diperoleh dari Ina-Geoportal dan tersimpan sebagai arsip data penyusun; berkas rasternya (masing-masing ±42 MB) tidak disertakan dalam repositori ini dan belum diolah pada tahap ini, sehingga elevasi proyek memakai Copernicus DEM dengan pembanding SRTM90. Pengolahan DEMNAS sebagai sumber elevasi resmi merupakan pengembangan lanjutan |

## Prinsip pencatatan

- Nama berkas hasil unduhan/penarikan **tidak diubah**, karena nama asli dari portal dan layanan memuat kode lembar/edisi yang menjadi bagian dari metadata.
- Setiap dataset dicatat tanggal perolehannya pada register data pada hari penarikan dilakukan.
- Dataset yang hanya tersedia sebagai layanan peta (WMS/REST) dicatat beserta alamat layanannya dan tetap dihitung sebagai sumber resmi, dengan status perolehannya dinyatakan apa adanya.
- Dataset yang tidak berhasil diperoleh **tidak digantikan** dengan data dari sumber tidak resmi; ketiadaannya dicatat sebagai keterbatasan beserta rencana tindak lanjutnya.