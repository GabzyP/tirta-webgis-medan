#!/usr/bin/env python3
"""
hitung_kualitas.py — Evaluasi kualitas data TIRTA (Tahap 3) yang JUJUR dan TERHITUNG.

Semua angka dalam data/hasil_kualitas.json dihitung dari data nyata pada saat
skrip dijalankan. Tidak ada satu pun angka hasil yang ditulis tangan (hardcoded)
di skrip ini. Bagian yang datanya belum ada / layanannya tidak terjangkau ditulis
sebagai {"status": "belum tersedia", "alasan": ...} — tidak dikarang.

Bagian yang dihitung:
  1. kelengkapan          — % name terisi, % properti wajib terisi, jumlah per kategori
  2. keunikan             — duplikasi osm_id
  3. konsistensi_topologi — titik di dalam bbox Medan; geometri rute valid;
                            pelanggaran dihitung sebagai error topologi
  4. uji_posisi           — RMSE/CE90 dari data/uji_posisi.csv bila berkas itu ada
  5. konsistensi_vertikal — elevasi_mdpl (Copernicus/Open-Meteo) vs SRTM90
                            (OpenTopodata) pada titik yang sama. Ini KONSISTENSI
                            ANTAR-SUMBER DEM, BUKAN akurasi absolut.
  6. klasifikasi          — prediksi tutupan lahan dari poligon OSM vs referensi
                            independen ESA WorldCover 2021: matriks konfusi 3x3,
                            OA, PA, UA, Cohen's Kappa. Jalur utama: label_referensi
                            yang sudah tersimpan di data/titik_validasi.geojson,
                            dibaca dari GeoTIFF (COG) ESA WorldCover 2021 v200 di
                            bucket S3 publik ESA (petak N03E096, pembacaan rentang
                            HTTP via rasterio — Terrascope tidak terjangkau dari
                            VM ini). Jalur cadangan: tile Terrascope WMTS.
                            Titik uji & label TIDAK diubah setelah hasil terlihat.
  7. audit_7_dimensi      — skor per dimensi dihitung dari hasil 1-6 dengan
                            aturan eksplisit (lihat komentar ATURAN SKOR di bawah).

Ambang (Materi 13-14, Sub-CPMK 8): OA >= 85%, Kappa >= 0,80, kelengkapan >= 95%,
error topologi = 0, CE90 = 1,5175 x RMSE_2D.
Kategori audit berbobot: 85-100 Sangat Baik, 70-84 Baik, 55-69 Cukup, <55 Kurang.

ATURAN SKOR AUDIT 7 DIMENSI (skala 0-100 per dimensi, ditulis eksplisit di sini):
  - akurasi        : = OA klasifikasi (%) bila uji klasifikasi tersedia;
                     bila tidak, dimensi ini "belum tersedia" (tidak ditebak).
  - presisi        : dari jumlah desimal koordinat fasilitas (median):
                     >=6 desimal -> 100; 5 -> 85; 4 -> 70; 3 -> 50; <3 -> 25.
                     (Koordinat OSM umumnya 7 desimal.)
  - kelengkapan    : = % properti wajib (osm_id, kategori, lon, lat) terisi.
  - konsistensi    : = 100 x (1 - pelanggaran_konsistensi / total_cek_konsistensi),
                     cek = titik-dalam-bbox + validitas segmen rute.
  - validitas      : = % fitur (fasilitas + rute) yang lolos SEMUA aturan bentuk:
                     geometri ada, koordinat numerik dalam rentang lon/lat sah,
                     kategori termasuk himpunan yang dikenal, rute >= 2 titik
                     tanpa segmen nol.
  - ketepatan_waktu: dari umur dataset fasilitas (tanggal perolehan di
                     register_data.csv terhadap tanggal hitung):
                     <=30 hari -> 100; <=180 -> 90; <=365 -> 80; <=730 -> 60;
                     >730 -> 40.
  - keunikan       : = 100 x (1 - osm_id_duplikat / total_fitur).
  Skor total = rata-rata dimensi yang TERSEDIA (bobot sama, direnormalisasi
  atas dimensi yang tersedia); dimensi yang belum tersedia tidak diisi angka.

Jalankan:  python3 scripts/hitung_kualitas.py
Keluaran:  data/hasil_kualitas.json (+ data/titik_validasi.geojson bila
           penarikan poligon OSM berhasil)
"""

import csv
import io
import json
import math
import random
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BBOX = {"lat_min": 3.45, "lat_max": 3.75, "lon_min": 98.55, "lon_max": 98.85}
# Wilayah kajian DIPERLUAS ke Medan metropolitan (dataset fasilitas diperkaya
# oleh scripts/perkaya_data.py: IPA PDAM berada di Sunggal/Delitua/Binjai).
# BBOX_KAJIAN dipakai HANYA untuk cek konsistensi/topologi titik fasilitas;
# BBOX kota tetap dipakai untuk sampling klasifikasi agar titik uji tidak berubah.
BBOX_KAJIAN = {"lat_min": 3.30, "lat_max": 3.85, "lon_min": 98.40, "lon_max": 99.00}
UA = {"User-Agent": "TIRTA-QGIS-Project/1.0 (evaluasi kualitas data SDG 6 Medan)"}

KELAS = ["Vegetasi", "Terbangun", "Badan Air & Terbuka"]
SEED_SAMPEL = 20261203          # seed tetap agar titik uji dapat direproduksi
TARGET_PER_KELAS = 25           # target titik uji per kelas prediksi (total maks 75)
ZOOM_TILE = 15                  # zoom tile WorldCover untuk membaca piksel
AMBANG_JARAK_WARNA = 45         # jarak RGB maksimum agar piksel dianggap terbaca

# Palet resmi ESA WorldCover (nilai kelas -> warna legenda) dan pemetaan ke 3 kelas uji.
PALET_WORLDCOVER = {
    "Tree cover":               (0x00, 0x64, 0x00),
    "Shrubland":                (0xFF, 0xBB, 0x22),
    "Grassland":                (0xFF, 0xFF, 0x4C),
    "Cropland":                 (0xF0, 0x96, 0xFF),
    "Built-up":                 (0xFA, 0x00, 0x00),
    "Bare / sparse vegetation": (0xB4, 0xB4, 0xB4),
    "Snow and ice":             (0xF0, 0xF0, 0xF0),
    "Permanent water bodies":   (0x00, 0x64, 0xC8),
    "Herbaceous wetland":       (0x00, 0x96, 0xA0),
    "Mangroves":                (0x00, 0xCF, 0x75),
    "Moss and lichen":          (0xFA, 0xE6, 0xA0),
}
PETA_WORLDCOVER_KE_KELAS = {
    "Tree cover": "Vegetasi",
    "Shrubland": "Vegetasi",
    "Grassland": "Vegetasi",
    "Cropland": "Vegetasi",
    "Herbaceous wetland": "Vegetasi",
    "Mangroves": "Vegetasi",
    "Moss and lichen": "Vegetasi",
    "Built-up": "Terbangun",
    "Permanent water bodies": "Badan Air & Terbuka",
    "Bare / sparse vegetation": "Badan Air & Terbuka",
    "Snow and ice": "Badan Air & Terbuka",
}

# --- ESA WorldCover 2021 dari bucket S3 publik (COG, pembacaan rentang) ---
URL_WORLDCOVER_S3 = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/"
                     "v200/2021/map/ESA_WorldCover_10m_2021_v200_N03E096_Map.tif")
KODE_WORLDCOVER_KE_NAMA = {
    10: "Tree cover", 20: "Shrubland", 30: "Grassland", 40: "Cropland",
    50: "Built-up", 60: "Bare / sparse vegetation", 70: "Snow and ice",
    80: "Permanent water bodies", 90: "Herbaceous wetland", 95: "Mangroves",
    100: "Moss and lichen",
}
# Aturan pemetaan kode WorldCover -> 3 kelas proyek (eksplisit):
#   Vegetasi          : 10, 20, 30, 40, 90, 95
#   Terbangun         : 50
#   Badan Air & Terbuka: 60, 80, dan kode lain di luar dua kelompok di atas
KODE_WORLDCOVER_KE_KELAS = {}
for _k in (10, 20, 30, 40, 90, 95):
    KODE_WORLDCOVER_KE_KELAS[_k] = "Vegetasi"
KODE_WORLDCOVER_KE_KELAS[50] = "Terbangun"
for _k in (60, 70, 80, 100):
    KODE_WORLDCOVER_KE_KELAS[_k] = "Badan Air & Terbuka"


# Pemetaan tag OSM -> kelas prediksi (sesuai kontrak tugas).
def kelas_dari_tag_osm(tags):
    landuse = tags.get("landuse", "")
    natural = tags.get("natural", "")
    leisure = tags.get("leisure", "")
    if landuse in ("forest", "grass", "meadow") or natural == "wood" or leisure == "park":
        return "Vegetasi"
    if landuse in ("residential", "commercial", "industrial", "retail"):
        return "Terbangun"
    if natural == "water" or landuse in ("basin", "reservoir"):
        return "Badan Air & Terbuka"
    return None


def muat_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def get_dengan_retry(url, n=3, timeout=60, **kw):
    """GET dengan retry sederhana; mengembalikan Response atau None."""
    if requests is None:
        return None
    for i in range(n):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    return None


def post_dengan_retry(url, data, n=3, timeout=180):
    if requests is None:
        return None
    for i in range(n):
        try:
            r = requests.post(url, data=data, headers=UA, timeout=timeout)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(3 * (i + 1))
    return None


# ---------------------------------------------------------------- geometri dasar
def titik_dalam_poligon(lon, lat, ring):
    """Ray casting; ring = [(lon, lat), ...] (tertutup atau tidak)."""
    di_dalam = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat):
            x_potong = (xj - xi) * (lat - yi) / (yj - yi) + xi
            if lon < x_potong:
                di_dalam = not di_dalam
        j = i
    return di_dalam


def luas_ring(ring):
    s = 0.0
    for i in range(len(ring) - 1):
        s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return abs(s) / 2.0


# ---------------------------------------------------------------- bagian 1-3
def hitung_kelengkapan_keunikan_konsistensi(fasilitas, jalur):
    feats = fasilitas.get("features", [])
    total = len(feats)
    wajib = ["osm_id", "kategori", "lon", "lat"]
    sel_wajib_total = total * len(wajib)
    sel_wajib_terisi = 0
    nama_terisi = 0
    per_kategori = {}
    osm_ids = []
    desimal_koordinat = []
    di_luar_bbox = []
    fitur_valid = 0
    # kategori terakhir (storage_tank, water_utility, natural_water) masuk
    # sejak pengayaan metropolitan oleh scripts/perkaya_data.py
    kategori_dikenal = {"water_works", "water_tower", "reservoir_covered",
                        "pumping_station", "water_well", "drinking_water",
                        "storage_tank", "water_utility", "natural_water"}

    for f in feats:
        p = f.get("properties", {})
        for k in wajib:
            v = p.get(k)
            if v is not None and v != "":
                sel_wajib_terisi += 1
        if p.get("name"):
            nama_terisi += 1
        per_kategori[p.get("kategori")] = per_kategori.get(p.get("kategori"), 0) + 1
        osm_ids.append(p.get("osm_id"))
        for kunci in ("lon", "lat"):
            v = p.get(kunci)
            if isinstance(v, (int, float)):
                desimal_koordinat.append(len(str(v).split(".")[1]) if "." in str(v) else 0)
        lon, lat = p.get("lon"), p.get("lat")
        di_dalam = (isinstance(lon, (int, float)) and isinstance(lat, (int, float))
                    and BBOX_KAJIAN["lon_min"] <= lon <= BBOX_KAJIAN["lon_max"]
                    and BBOX_KAJIAN["lat_min"] <= lat <= BBOX_KAJIAN["lat_max"])
        if not di_dalam:
            di_luar_bbox.append(p.get("osm_id"))
        geom_ok = (f.get("geometry", {}).get("type") == "Point"
                   and isinstance(lon, (int, float)) and isinstance(lat, (int, float))
                   and -180 <= lon <= 180 and -90 <= lat <= 90)
        if geom_ok and p.get("kategori") in kategori_dikenal:
            fitur_valid += 1

    # rute: cek geometri ( >=2 titik, koordinat tidak null, tidak ada segmen nol )
    rute_feats = jalur.get("features", []) if jalur else []
    segmen_total = 0
    segmen_rusak = 0
    rute_valid = 0
    for f in rute_feats:
        coords = f.get("geometry", {}).get("coordinates", []) or []
        ok = len(coords) >= 2 and all(
            isinstance(c, (list, tuple)) and len(c) >= 2
            and isinstance(c[0], (int, float)) and isinstance(c[1], (int, float))
            for c in coords)
        if ok:
            rusak = 0
            for a, b in zip(coords, coords[1:]):
                segmen_total += 1
                if a[0] == b[0] and a[1] == b[1]:
                    segmen_rusak += 1
                    rusak += 1
            if rusak == 0:
                rute_valid += 1
        else:
            segmen_rusak += 1  # rute tak berbentuk dihitung satu pelanggaran

    duplikat = total - len(set(x for x in osm_ids if x))
    total_cek_konsistensi = total + segmen_total
    pelanggaran_konsistensi = len(di_luar_bbox) + segmen_rusak
    total_fitur_semua = total + len(rute_feats)

    kelengkapan = {
        "status": "terhitung",
        "sumber_data": "data/fasilitas_air.geojson (OpenStreetMap via Overpass API)",
        "total_fitur": total,
        "fitur_dengan_name_terisi": nama_terisi,
        "persen_name_terisi": round(100 * nama_terisi / total, 2) if total else None,
        "properti_wajib": wajib,
        "persen_properti_wajib_terisi": round(100 * sel_wajib_terisi / sel_wajib_total, 2) if sel_wajib_total else None,
        "jumlah_per_kategori": per_kategori,
        "ambang_kelengkapan_persen": 95,
        "lulus_ambang": (100 * sel_wajib_terisi / sel_wajib_total >= 95) if sel_wajib_total else None,
        "catatan": ("name kosong apa adanya dari OSM (umum untuk reservoir_covered) — "
                    "dicatat, tidak diisi karangan."),
    }
    keunikan = {
        "status": "terhitung",
        "total_fitur": total,
        "osm_id_unik": len(set(x for x in osm_ids if x)),
        "osm_id_duplikat": duplikat,
        "lulus": duplikat == 0,
    }
    konsistensi_topologi = {
        "status": "terhitung",
        "bbox_wilayah_kajian": BBOX_KAJIAN,
        "titik_di_luar_bbox": di_luar_bbox,
        "jumlah_titik_di_luar_bbox": len(di_luar_bbox),
        "segmen_rute_dicek": segmen_total,
        "segmen_rute_rusak": segmen_rusak,
        "error_topologi": pelanggaran_konsistensi,
        "ambang_error_topologi": 0,
        "lulus_ambang": pelanggaran_konsistensi == 0,
        "catatan": ("Error topologi di sini = titik di luar bbox wilayah kajian "
                    "Medan metropolitan (kajian diperluas mengikuti pengayaan "
                    "dataset) + segmen rute nol/rusak; ambang materi = 0."),
    }
    mentah_internal = {
        "total_cek_konsistensi": total_cek_konsistensi,
        "pelanggaran_konsistensi": pelanggaran_konsistensi,
        "fitur_valid_semua": fitur_valid + rute_valid,
        "total_fitur_semua": total_fitur_semua,
        "desimal_koordinat_median": None,
    }
    if desimal_koordinat:
        desimal_koordinat.sort()
        mentah_internal["desimal_koordinat_median"] = desimal_koordinat[len(desimal_koordinat) // 2]
    return kelengkapan, keunikan, konsistensi_topologi, mentah_internal


# ---------------------------------------------------------------- bagian 4
def hitung_uji_posisi():
    path = DATA / "uji_posisi.csv"
    if not path.exists():
        return {"status": "belum tersedia",
                "alasan": ("data/uji_posisi.csv belum ada — belum ada titik uji posisi "
                           "independen (mis. hasil pembacaan citra/GCP) untuk dihitung "
                           "RMSE/CE90-nya. Tidak dikarang.")}
    try:
        with open(path, encoding="utf-8") as f:
            isi = f.read()
        # berkas uji posisi dari skrip transformasi datum memakai pemisah '|' — deteksi dari baris judul
        pemisah = "|" if "|" in isi.splitlines()[0] else ","
        rows = list(csv.DictReader(io.StringIO(isi), delimiter=pemisah))
        kolom = set(rows[0].keys()) if rows else set()
        # Kasus A: berkas berisi uji round-trip transformasi datum (WGS84->ID74->WGS84).
        # Itu KONSISTENSI NUMERIK transformasi, BUKAN akurasi posisi terhadap
        # referensi independen — dilaporkan apa adanya dengan label jelas,
        # dan TIDAK dihitung CE90 akurasi darinya.
        if {"geser_2d_m", "residu_roundtrip_m"} <= kolom:
            geser = [float(r["geser_2d_m"]) for r in rows]
            residu = [float(r["residu_roundtrip_m"]) for r in rows]
            n = len(rows)
            return {
                "status": "terhitung",
                "jenis": "konsistensi round-trip transformasi datum ID74 <-> WGS 84",
                "sumber_data": "data/uji_posisi.csv (hasil scripts/transformasi_id74.py)",
                "jumlah_titik": n,
                "geser_datum_2d_mean_m": round(sum(geser) / n, 3),
                "geser_datum_2d_min_m": round(min(geser), 3),
                "geser_datum_2d_max_m": round(max(geser), 3),
                "residu_roundtrip_mean_m": round(sum(residu) / n, 6),
                "residu_roundtrip_maks_m": round(max(residu), 6),
                "catatan": ("Residu round-trip ~0 membuktikan transformasi bolak-balik "
                            "konsisten secara numerik. Ini BUKAN akurasi posisi: belum ada "
                            "titik kontrol independen (GCP/citra) untuk RMSE/CE90 posisi, "
                            "jadi akurasi posisi independen statusnya tetap belum tersedia "
                            "dan tidak dikarang."),
                "akurasi_posisi_independen": "belum tersedia",
            }
        dxs, dys = [], []
        for r in rows:
            if {"lon_obs", "lat_obs", "lon_ref", "lat_ref"} <= set(r):
                # selisih derajat -> meter (pendekatan lokal di sekitar Medan)
                lat0 = math.radians(float(r["lat_ref"]))
                dxs.append((float(r["lon_obs"]) - float(r["lon_ref"])) * 111320 * math.cos(lat0))
                dys.append((float(r["lat_obs"]) - float(r["lat_ref"])) * 110540)
            elif {"dx_m", "dy_m"} <= set(r):
                dxs.append(float(r["dx_m"]))
                dys.append(float(r["dy_m"]))
        if not dxs:
            return {"status": "belum tersedia",
                    "alasan": "uji_posisi.csv ada tetapi kolomnya tidak dikenali / kosong."}
        n = len(dxs)
        rmse_x = math.sqrt(sum(d * d for d in dxs) / n)
        rmse_y = math.sqrt(sum(d * d for d in dys) / n)
        rmse_2d = math.sqrt(rmse_x ** 2 + rmse_y ** 2)
        return {"status": "terhitung", "sumber_data": "data/uji_posisi.csv",
                "jumlah_titik": n,
                "mean_dx_m": round(sum(dxs) / n, 3), "mean_dy_m": round(sum(dys) / n, 3),
                "rmse_x_m": round(rmse_x, 3), "rmse_y_m": round(rmse_y, 3),
                "rmse_2d_m": round(rmse_2d, 3),
                "ce90_m": round(1.5175 * rmse_2d, 3),
                "rumus": "CE90 = 1,5175 x RMSE_2D"}
    except Exception as e:
        return {"status": "belum tersedia", "alasan": f"uji_posisi.csv gagal dibaca: {e}"}


# ---------------------------------------------------------------- bagian 5
def hitung_konsistensi_vertikal(fasilitas):
    feats = [f for f in fasilitas.get("features", [])
             if isinstance(f.get("properties", {}).get("elevasi_mdpl"), (int, float))]
    if not feats:
        return {"status": "belum tersedia",
                "alasan": ("Belum ada properti elevasi_mdpl pada data/fasilitas_air.geojson "
                           "(tahap pengambilan elevasi belum dijalankan saat skrip ini "
                           "dijalankan), jadi konsistensi vertikal antar-sumber DEM "
                           "belum dapat dihitung. Tidak dikarang.")}
    selisih = []
    rincian = []
    gagal = 0
    for i, f in enumerate(feats):
        p = f["properties"]
        lat, lon = p.get("lat"), p.get("lon")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            gagal += 1
            continue
        r = get_dengan_retry(
            f"https://api.opentopodata.org/v1/srtm90m?locations={lat},{lon}",
            n=3, timeout=30)
        srtm = None
        if r is not None:
            try:
                srtm = r.json()["results"][0]["elevation"]
            except Exception:
                srtm = None
        if srtm is None:
            gagal += 1
        else:
            d = round(p["elevasi_mdpl"] - srtm, 3)
            selisih.append(d)
            rincian.append({"osm_id": p.get("osm_id"),
                            "elevasi_sumber_mdpl": p["elevasi_mdpl"],
                            "elevasi_srtm90_mdpl": srtm, "selisih_m": d})
        if i < len(feats) - 1:
            time.sleep(1.05)  # hormati batas laju OpenTopodata ~1 req/detik
    if not selisih:
        return {"status": "belum tersedia",
                "alasan": "Seluruh pembacaan SRTM90 dari OpenTopodata gagal.",
                "titik_gagal_terbaca": gagal}
    n = len(selisih)
    return {
        "status": "terhitung",
        "label": ("KONSISTENSI VERTIKAL ANTAR-SUMBER DEM — selisih elevasi "
                  "Copernicus/Open-Meteo vs SRTM90 pada titik yang sama. "
                  "Ini BUKAN akurasi absolut terhadap titik kontrol lapangan."),
        "sumber_pembanding": "SRTM90 via OpenTopodata API (api.opentopodata.org/v1/srtm90m)",
        "jumlah_titik_terbanding": n,
        "titik_gagal_terbaca": gagal,
        "mean_selisih_m": round(sum(selisih) / n, 3),
        "rmse_selisih_m": round(math.sqrt(sum(d * d for d in selisih) / n), 3),
        "selisih_maks_abs_m": round(max(abs(d) for d in selisih), 3),
        "rincian": rincian,
    }


# ---------------------------------------------------------------- bagian 6
def tarik_poligon_osm():
    """Tarik poligon tutupan lahan OSM (way + relation) di bbox Medan via Overpass."""
    bbox_str = f"({BBOX['lat_min']},{BBOX['lon_min']},{BBOX['lat_max']},{BBOX['lon_max']})"
    query = f"""
    [out:json][timeout:180];
    (
      way["landuse"~"^(forest|grass|meadow|residential|commercial|industrial|retail|basin|reservoir)$"]{bbox_str};
      way["natural"~"^(wood|water)$"]{bbox_str};
      way["leisure"="park"]{bbox_str};
      relation["landuse"~"^(forest|grass|meadow|residential|commercial|industrial|retail|basin|reservoir)$"]{bbox_str};
      relation["natural"~"^(wood|water)$"]{bbox_str};
      relation["leisure"="park"]{bbox_str};
    );
    out geom;
    """
    r = post_dengan_retry("https://overpass-api.de/api/interpreter",
                          data={"data": query})
    if r is None:
        return None, "Overpass API tidak terjangkau setelah 3 percobaan."
    try:
        hasil = r.json()
    except Exception as e:
        return None, f"Respons Overpass tidak dapat dibaca: {e}"
    # simpan mentah untuk provenance
    try:
        (DATA / "mentah").mkdir(parents=True, exist_ok=True)
        with open(DATA / "mentah" / "overpass_tutupan_lahan.json", "w", encoding="utf-8") as f:
            json.dump(hasil, f)
    except Exception:
        pass

    poligon = []  # {kelas, ring, sumber}
    for el in hasil.get("elements", []):
        kelas = kelas_dari_tag_osm(el.get("tags", {}))
        if kelas is None:
            continue
        if el["type"] == "way" and el.get("geometry"):
            ring = [(c["lon"], c["lat"]) for c in el["geometry"]]
            if len(ring) >= 4:
                poligon.append({"kelas": kelas, "ring": ring,
                                "sumber": f"way/{el['id']}"})
        elif el["type"] == "relation":
            # jahit member berperan 'outer' menjadi ring tertutup
            sisa = []
            for m in el.get("members", []):
                if m.get("role") in ("outer", "") and m.get("geometry"):
                    sisa.append([(c["lon"], c["lat"]) for c in m["geometry"]])
            while sisa:
                ring = sisa.pop(0)
                berubah = True
                while berubah and (len(ring) < 3 or ring[0] != ring[-1]):
                    berubah = False
                    for i, seg in enumerate(sisa):
                        if seg[0] == ring[-1]:
                            ring += seg[1:]; sisa.pop(i); berubah = True; break
                        if seg[-1] == ring[-1]:
                            ring += list(reversed(seg))[1:]; sisa.pop(i); berubah = True; break
                if len(ring) >= 4 and ring[0] == ring[-1]:
                    poligon.append({"kelas": kelas, "ring": ring,
                                    "sumber": f"relation/{el['id']}"})
    return poligon, None


def baca_warna_worldcover(cache_tile):
    """Kembalikan fungsi(lat, lon) -> nama kelas WorldCover atau None.

    Pengaman jaringan (bukan pengubah hasil): bila 8 tile berurutan gagal
    dijangkau, layanan dianggap sedang tidak terjangkau dan sisa titik ditandai
    gagal terbaca — titik & label tidak diubah, hanya pembacaannya berhenti.
    """
    status = {"gagal_berurutan": 0, "layanan_mati": False}

    def warna_di(lat, lon):
        if status["layanan_mati"]:
            return None
        if Image is None:
            return None
        n = 2 ** ZOOM_TILE
        px = (lon + 180.0) / 360.0 * n * 256
        py = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n * 256
        tx, ty = int(px // 256), int(py // 256)
        ox, oy = int(px % 256), int(py % 256)
        if (tx, ty) not in cache_tile:
            url = ("https://services.terrascope.be/wmts/v2/wmts?SERVICE=WMTS&REQUEST=GetTile"
                   "&VERSION=1.0.0&LAYER=WORLDCOVER_2021_MAP&STYLE=&FORMAT=image/png"
                   f"&TILEMATRIXSET=EPSG:3857&TILEMATRIX={ZOOM_TILE}&TILEROW={ty}&TILECOL={tx}")
            r = get_dengan_retry(url, n=2, timeout=30)
            if r is None or "image" not in r.headers.get("Content-Type", ""):
                cache_tile[(tx, ty)] = None
                status["gagal_berurutan"] += 1
                if status["gagal_berurutan"] >= 8:
                    status["layanan_mati"] = True
            else:
                status["gagal_berurutan"] = 0
                try:
                    cache_tile[(tx, ty)] = Image.open(io.BytesIO(r.content)).convert("RGB")
                except Exception:
                    cache_tile[(tx, ty)] = None
        img = cache_tile.get((tx, ty))
        if img is None:
            return None
        rgb = img.getpixel((ox, oy))[:3]
        terbaik, jarak_terbaik = None, None
        for nama, warna in PALET_WORLDCOVER.items():
            d = math.sqrt(sum((a - b) ** 2 for a, b in zip(rgb, warna)))
            if jarak_terbaik is None or d < jarak_terbaik:
                terbaik, jarak_terbaik = nama, d
        if jarak_terbaik is not None and jarak_terbaik <= AMBANG_JARAK_WARNA:
            return terbaik
        return None
    return warna_di


def hitung_metrik_dari_titik(titik):
    """Matriks konfusi 3x3 + OA/PA/UA/Kappa dari titik berlabel lengkap.

    titik: list dict dengan label_prediksi & label_referensi (keduanya terisi).
    Baris matriks = prediksi (OSM), kolom = referensi (WorldCover).
    """
    idx = {k: i for i, k in enumerate(KELAS)}
    M = [[0] * 3 for _ in range(3)]
    for t in titik:
        M[idx[t["label_prediksi"]]][idx[t["label_referensi"]]] += 1
    n = sum(sum(r) for r in M)
    diag = sum(M[i][i] for i in range(3))
    po = diag / n
    pa, ua = {}, {}
    pe = 0.0
    for i, k in enumerate(KELAS):
        total_baris = sum(M[i])                       # total prediksi kelas k
        total_kolom = sum(M[j][i] for j in range(3))  # total referensi kelas k
        ua[k] = round(M[i][i] / total_baris, 4) if total_baris else None
        pa[k] = round(M[i][i] / total_kolom, 4) if total_kolom else None
        pe += (total_baris * total_kolom) / (n * n)
    kappa = (po - pe) / (1 - pe) if pe < 1 else None
    return {"matriks": M, "n": n, "po": po, "pa": pa, "ua": ua,
            "kappa": kappa}


def klasifikasi_dari_label_tersimpan():
    """Jalur utama: pakai label_referensi yang SUDAH tersimpan di
    data/titik_validasi.geojson (dibaca dari COG ESA WorldCover 2021 v200 di
    bucket S3 publik ESA, petak N03E096, lewat pembacaan rentang HTTP).
    Titik & label di berkas itu TIDAK dihasilkan ulang dan TIDAK diubah di sini.
    Mengembalikan (hasil, None) bila label lengkap; (None, alasan) bila tidak.
    """
    path = DATA / "titik_validasi.geojson"
    if not path.exists():
        return None, "data/titik_validasi.geojson belum ada."
    try:
        gj = muat_json(path)
    except Exception as e:
        return None, f"titik_validasi.geojson gagal dibaca: {e}"
    titik = []
    for f in gj.get("features", []):
        p = f.get("properties", {})
        lon, lat = f.get("geometry", {}).get("coordinates", [None, None])
        titik.append({"lon": lon, "lat": lat,
                      "label_prediksi": p.get("label_prediksi"),
                      "label_referensi": p.get("label_referensi"),
                      "kelas_worldcover": p.get("kelas_worldcover"),
                      "sumber_poligon": p.get("sumber_poligon_osm")})
    berlabel = [t for t in titik if t["label_referensi"] in KELAS
                and t["label_prediksi"] in KELAS]
    if len(berlabel) < 40:
        return None, (f"Hanya {len(berlabel)} titik berlabel referensi lengkap "
                      "di titik_validasi.geojson (< 40 minimum).")
    m = hitung_metrik_dari_titik(berlabel)
    po, kappa = m["po"], m["kappa"]
    per_prediksi = {k: sum(1 for t in titik if t["label_prediksi"] == k)
                    for k in KELAS}
    hasil = {
        "status": "terhitung",
        "metode": ("Prediksi: poligon landuse/natural/leisure OpenStreetMap dipetakan ke "
                   "3 kelas; titik uji acak terstratifikasi di dalam poligon prediksi "
                   f"(seed {SEED_SAMPEL}). Referensi INDEPENDEN: ESA WorldCover 2021 v200 "
                   "dibaca sebagai kode raster dari GeoTIFF (COG) di bucket S3 publik ESA "
                   f"({URL_WORLDCOVER_S3}; petak N03E096; pembacaan rentang HTTP via "
                   "rasterio, tanpa mengunduh berkas utuh), lalu kode dipetakan ke 3 "
                   "kelas yang sama dengan aturan eksplisit di kepala skrip ini "
                   "(Vegetasi: 10/20/30/40/90/95; Terbangun: 50; Badan Air & Terbuka: "
                   "60/80/kode lain). Titik & label tidak diubah setelah hasil diketahui."),
        "seed_sampel": SEED_SAMPEL,
        "sumber_label_referensi": "data/titik_validasi.geojson (label_referensi dari COG ESA WorldCover S3)",
        "jumlah_titik_per_kelas_prediksi": per_prediksi,
        "titik_dihasilkan": len(titik),
        "titik_terbaca_referensinya": len(berlabel),
        "titik_gagal_terbaca": len(titik) - len(berlabel),
        "kelas": KELAS,
        "matriks_konfusi": {"baris_prediksi_kolom_referensi": m["matriks"]},
        "overall_accuracy": round(po, 4),
        "overall_accuracy_persen": round(po * 100, 2),
        "producer_accuracy": m["pa"],
        "user_accuracy": m["ua"],
        "cohen_kappa": round(kappa, 4) if kappa is not None else None,
        "ambang": {"oa_persen": 85, "kappa": 0.80},
        "lulus_ambang_oa": po * 100 >= 85,
        "lulus_ambang_kappa": (kappa is not None and kappa >= 0.80),
        "interpretasi_kappa": ("Landis & Koch: <0,00 buruk; 0,00-0,20 sangat lemah; "
                               "0,21-0,40 lemah; 0,41-0,60 sedang; 0,61-0,80 kuat; "
                               "0,81-1,00 hampir sempurna."),
        "catatan": ("Referensi WorldCover adalah produk klasifikasi global 10 m — "
                    "independen dari OSM, tetapi bukan survei lapangan; perbedaan "
                    "tahun & resolusi ikut terbaca sebagai 'ketidaksepakatan'."),
    }
    return hasil, None


def hitung_klasifikasi():
    # Jalur utama: label referensi yang sudah tersimpan (COG S3). Bila lengkap,
    # titik validasi TIDAK dihasilkan ulang dan berkasnya tidak ditimpa.
    hasil_simpan, _alasan = klasifikasi_dari_label_tersimpan()
    if hasil_simpan is not None:
        return hasil_simpan, None
    # Jalur cadangan: hasilkan titik + baca tile Terrascope (perilaku lama).
    poligon, err = tarik_poligon_osm()
    if poligon is None:
        return {"status": "belum tersedia", "alasan": err}, None
    per_kelas = {k: [p for p in poligon if p["kelas"] == k] for k in KELAS}
    if not any(per_kelas.values()):
        return {"status": "belum tersedia",
                "alasan": "Overpass menjawab tetapi tidak ada poligon tutupan lahan yang cocok di bbox Medan."}, None

    # --- titik uji acak terstratifikasi (seed tetap; TIDAK diubah setelah hasil) ---
    rng = random.Random(SEED_SAMPEL)
    titik = []
    for kelas in KELAS:
        polys = per_kelas[kelas]
        if not polys:
            continue
        bobot = [max(luas_ring(p["ring"]), 1e-12) for p in polys]
        percobaan = 0
        dapat = 0
        while dapat < TARGET_PER_KELAS and percobaan < TARGET_PER_KELAS * 300:
            percobaan += 1
            p = rng.choices(polys, weights=bobot, k=1)[0]
            ring = p["ring"]
            xs = [c[0] for c in ring]; ys = [c[1] for c in ring]
            lon = rng.uniform(min(xs), max(xs))
            lat = rng.uniform(min(ys), max(ys))
            if titik_dalam_poligon(lon, lat, ring):
                titik.append({"lon": round(lon, 7), "lat": round(lat, 7),
                              "label_prediksi": kelas, "sumber_poligon": p["sumber"]})
                dapat += 1

    if len(titik) < 40:
        return {"status": "belum tersedia",
                "alasan": (f"Hanya {len(titik)} titik uji yang berhasil dihasilkan dari "
                           "poligon OSM (< 40 minimum), uji klasifikasi tidak dijalankan.")}, titik

    # --- referensi independen: ESA WorldCover 2021 via tile Terrascope ---
    warna_di = baca_warna_worldcover({})
    terbaca = 0
    gagal = 0
    for t in titik:
        nama_wc = warna_di(t["lat"], t["lon"])
        if nama_wc is None:
            t["label_referensi"] = None
            t["kelas_worldcover"] = None
            gagal += 1
        else:
            t["kelas_worldcover"] = nama_wc
            t["label_referensi"] = PETA_WORLDCOVER_KE_KELAS[nama_wc]
            terbaca += 1

    if terbaca == 0:
        return {"status": "belum tersedia",
                "alasan": ("Layanan tile ESA WorldCover (Terrascope WMTS) tidak terjangkau / "
                           "tidak ada piksel yang terbaca, sehingga label referensi tidak "
                           "dapat diambil. OA/Kappa TIDAK dikarang."),
                "titik_dihasilkan": len(titik), "titik_gagal_terbaca": gagal}, titik

    # --- matriks konfusi + OA/PA/UA/Kappa dari titik yang terbaca ---
    m = hitung_metrik_dari_titik(
        [t for t in titik if t["label_referensi"] is not None])
    M, pa, ua, po, kappa = m["matriks"], m["pa"], m["ua"], m["po"], m["kappa"]

    hasil = {
        "status": "terhitung",
        "metode": ("Prediksi: poligon landuse/natural/leisure OpenStreetMap dipetakan ke "
                   "3 kelas. Referensi INDEPENDEN: ESA WorldCover 2021 (tile Terrascope "
                   f"WMTS, zoom {ZOOM_TILE}, warna piksel dipetakan ke legenda WorldCover "
                   "lalu ke 3 kelas yang sama). Titik uji acak terstratifikasi di dalam "
                   "poligon prediksi; titik & label tidak diubah setelah hasil diketahui."),
        "seed_sampel": SEED_SAMPEL,
        "jumlah_poligon_prediksi": {k: len(v) for k, v in per_kelas.items()},
        "titik_dihasilkan": len(titik),
        "titik_terbaca_referensinya": terbaca,
        "titik_gagal_terbaca": gagal,
        "kelas": KELAS,
        "matriks_konfusi": {"baris_prediksi_kolom_referensi": M},
        "overall_accuracy": round(po, 4),
        "overall_accuracy_persen": round(po * 100, 2),
        "producer_accuracy": pa,
        "user_accuracy": ua,
        "cohen_kappa": round(kappa, 4) if kappa is not None else None,
        "ambang": {"oa_persen": 85, "kappa": 0.80},
        "lulus_ambang_oa": po * 100 >= 85,
        "lulus_ambang_kappa": (kappa is not None and kappa >= 0.80),
        "interpretasi_kappa": ("Landis & Koch: <0,00 buruk; 0,00-0,20 sangat lemah; "
                               "0,21-0,40 lemah; 0,41-0,60 sedang; 0,61-0,80 kuat; "
                               "0,81-1,00 hampir sempurna."),
        "catatan": ("Referensi WorldCover adalah produk klasifikasi global 10 m — "
                    "independen dari OSM, tetapi bukan survei lapangan; perbedaan "
                    "tahun & resolusi ikut terbaca sebagai 'ketidaksepakatan'."),
    }
    return hasil, titik


def simpan_titik_validasi(titik):
    if not titik:
        return
    feats = []
    for i, t in enumerate(titik, 1):
        feats.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [t["lon"], t["lat"]]},
            "properties": {"id": i, "label_prediksi": t["label_prediksi"],
                           "label_referensi": t.get("label_referensi"),
                           "kelas_worldcover": t.get("kelas_worldcover"),
                           "sumber_poligon_osm": t["sumber_poligon"],
                           "seed_sampel": SEED_SAMPEL},
        })
    with open(DATA / "titik_validasi.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": feats}, f,
                  ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- bagian 7
def hitung_audit(kelengkapan, keunikan, konsistensi, mentah, vertikal, klasifikasi):
    # ATURAN SKOR: lihat blok komentar di kepala berkas — semua rumus di sana
    # diterapkan persis di bawah ini, tidak ada angka bebas.
    skor = {}

    if klasifikasi.get("status") == "terhitung":
        skor["akurasi"] = {"skor": klasifikasi["overall_accuracy_persen"],
                           "dasar": "Overall Accuracy uji klasifikasi vs ESA WorldCover (%)"}
    else:
        skor["akurasi"] = {"skor": None, "status": "belum tersedia",
                           "dasar": "Menunggu uji klasifikasi tersedia"}

    d = mentah["desimal_koordinat_median"]
    peta_presisi = {6: 100, 5: 85, 4: 70, 3: 50}
    skor["presisi"] = {"skor": (100 if (d is not None and d >= 6)
                                else peta_presisi.get(d, 25)),
                       "dasar": f"Median desimal koordinat fasilitas = {d}"}

    skor["kelengkapan"] = {"skor": kelengkapan["persen_properti_wajib_terisi"],
                           "dasar": "% properti wajib (osm_id, kategori, lon, lat) terisi"}

    tc = mentah["total_cek_konsistensi"]
    skor["konsistensi"] = {"skor": round(100 * (1 - mentah["pelanggaran_konsistensi"] / tc), 2) if tc else None,
                           "dasar": "100 x (1 - pelanggaran/cek): titik dalam bbox + segmen rute valid"}

    tt = mentah["total_fitur_semua"]
    skor["validitas"] = {"skor": round(100 * mentah["fitur_valid_semua"] / tt, 2) if tt else None,
                         "dasar": "% fitur lolos semua aturan bentuk (geometri, rentang koordinat, kategori dikenal, rute utuh)"}

    # ketepatan waktu dari register_data.csv (tanggal perolehan fasilitas)
    tanggal_data = None
    reg = DATA / "register_data.csv"
    if reg.exists():
        with open(reg, encoding="utf-8") as f:
            for row in csv.DictReader(f, delimiter="|"):
                if "fasilitas" in (row.get("dataset") or "") and row.get("tanggal_perolehan"):
                    try:
                        tanggal_data = date.fromisoformat(row["tanggal_perolehan"].strip())
                    except ValueError:
                        pass
    if tanggal_data is not None:
        umur = (date.today() - tanggal_data).days
        s = 100 if umur <= 30 else 90 if umur <= 180 else 80 if umur <= 365 else 60 if umur <= 730 else 40
        skor["ketepatan_waktu"] = {"skor": s,
                                   "dasar": f"Umur dataset fasilitas = {umur} hari"}
    else:
        skor["ketepatan_waktu"] = {"skor": None, "status": "belum tersedia",
                                   "dasar": "Tanggal perolehan tidak terbaca dari register_data.csv"}

    skor["keunikan"] = {"skor": round(100 * (1 - keunikan["osm_id_duplikat"] / keunikan["total_fitur"]), 2)
                        if keunikan["total_fitur"] else None,
                        "dasar": "100 x (1 - osm_id duplikat/total fitur)"}

    tersedia = [v["skor"] for v in skor.values() if v["skor"] is not None]
    total = round(sum(tersedia) / len(tersedia), 2) if tersedia else None
    if total is None:
        kategori = None
    elif total >= 85:
        kategori = "Sangat Baik — layak dianalisis & dipublikasikan"
    elif total >= 70:
        kategori = "Baik — analisis boleh, catat keterbatasan"
    elif total >= 55:
        kategori = "Cukup — perbaiki dimensi terlemah dulu"
    else:
        kategori = "Kurang — jangan dianalisis; ulangi akuisisi data"
    return {"metode": ("Rata-rata berbobot sama atas dimensi yang TERSEDIA "
                       "(direnormalisasi); aturan skor per dimensi tertulis eksplisit "
                       "di kepala scripts/hitung_kualitas.py."),
            "dimensi": skor,
            "jumlah_dimensi_terhitung": len(tersedia),
            "skor_total": total,
            "kategori": kategori,
            "rentang_kategori": "85-100 Sangat Baik; 70-84 Baik; 55-69 Cukup; <55 Kurang"}


# ---------------------------------------------------------------- utama
def main():
    fasilitas_path = DATA / "fasilitas_air.geojson"
    jalur_path = DATA / "jalur_pemodelan.geojson"
    if not fasilitas_path.exists():
        print("BERHENTI: data/fasilitas_air.geojson tidak ada.", file=sys.stderr)
        return 1
    fasilitas = muat_json(fasilitas_path)
    jalur = muat_json(jalur_path) if jalur_path.exists() else {"features": []}

    print("[1/6] kelengkapan, keunikan, konsistensi & topologi ...")
    kelengkapan, keunikan, konsistensi, mentah = \
        hitung_kelengkapan_keunikan_konsistensi(fasilitas, jalur)

    print("[2/6] uji posisi (uji_posisi.csv bila ada) ...")
    uji_posisi = hitung_uji_posisi()

    print("[3/6] konsistensi vertikal antar-sumber DEM ...")
    vertikal = hitung_konsistensi_vertikal(fasilitas)

    print("[4/6] uji klasifikasi vs ESA WorldCover (tarik poligon OSM + tile) ...")
    klasifikasi, titik = hitung_klasifikasi()
    if titik:
        simpan_titik_validasi(titik)

    print("[5/6] audit 7 dimensi ...")
    audit = hitung_audit(kelengkapan, keunikan, konsistensi, mentah, vertikal, klasifikasi)

    hasil = {
        "proyek": "TIRTA — Transformasi, Integrasi, dan Referensi Terpadu Air Bersih Kota Medan (SDG 6)",
        "tahap": "Tahap 3 — Evaluasi Kualitas Data (Sub-CPMK 8)",
        "dihitung_oleh": "scripts/hitung_kualitas.py (semua angka dihitung dari data, bukan ditulis tangan)",
        "ambang_materi": {"overall_accuracy_persen": 85, "cohen_kappa": 0.80,
                          "kelengkapan_persen": 95, "error_topologi": 0,
                          "rumus_ce90": "CE90 = 1,5175 x RMSE_2D"},
        "kelengkapan": kelengkapan,
        "keunikan": keunikan,
        "konsistensi_topologi": konsistensi,
        "uji_posisi": uji_posisi,
        "konsistensi_vertikal": vertikal,
        "klasifikasi": klasifikasi,
        "audit_7_dimensi": audit,
    }
    out = DATA / "hasil_kualitas.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(hasil, f, ensure_ascii=False, indent=1)
    print(f"[6/6] tertulis: {out}")
    print(json.dumps({
        "kelengkapan_wajib_%": kelengkapan["persen_properti_wajib_terisi"],
        "name_terisi_%": kelengkapan["persen_name_terisi"],
        "error_topologi": konsistensi["error_topologi"],
        "uji_posisi": uji_posisi["status"],
        "konsistensi_vertikal": vertikal["status"],
        "klasifikasi": klasifikasi["status"],
        "audit_total": audit["skor_total"],
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
