#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TIRTA — WebGIS SDG 6 Kota Medan
Skrip penarikan data Tahap 1.

Sumber data (semua publik, tanpa akun):
  1. OpenStreetMap via Overpass API  -> fasilitas air bersih Kota Medan
  2. OSRM (router.project-osrm.org)  -> jalur pemodelan antar fasilitas utama
     (jalur mengikuti jaringan jalan; BUKAN data resmi PDAM Tirtanadi)

Keluaran:
  data/mentah/overpass_air_medan.json   respons Overpass apa adanya
  data/mentah/osrm_rute_*.json          respons OSRM apa adanya (bila rute dibuat)
  data/fasilitas_air.geojson            satu fitur per elemen OSM
  data/jalur_pemodelan.geojson          rute OSRM gabungan (bila ada >= 2 fasilitas utama bernama)
  data/register_data.csv                register dataset (dipisah '|')

Aturan proyek: TIDAK ada koordinat/nama/angka yang dikarang di skrip ini.
Semua isi berkas keluaran berasal dari respons API pada saat skrip dijalankan.

Jalankan:  python3 scripts/ambil_data.py
Hanya memakai library standar + requests (bila requests tidak tersedia,
otomatis jatuh ke urllib).
"""

import csv
import json
import os
import re
import sys
from datetime import date

try:
    import requests
except ImportError:  # pragma: no cover - hanya bila requests absen
    requests = None

import urllib.request
import urllib.error

# ---------------------------------------------------------------- konfigurasi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR_MENTAH = os.path.join(ROOT, "data", "mentah")
DIR_DATA = os.path.join(ROOT, "data")

# Bbox Kota Medan sesuai kontrak Tahap 1 (lat 3.45-3.75, lon 98.55-98.85).
# Urutan bbox Overpass: (selatan, barat, utara, timur) = (lat_min, lon_min, lat_max, lon_max)
LAT_MIN, LON_MIN, LAT_MAX, LON_MAX = 3.45, 98.55, 3.75, 98.85

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

USER_AGENT = ("TIRTA-WebGIS-SDG6-Medan/1.0 "
              "(proyek kuliah SIG Web - Universitas Sumatera Utara; "
              "penarikan data terbuka OSM/OSRM)")

NILAI_MAN_MADE = ["water_works", "water_tower", "reservoir_covered",
                  "pumping_station", "water_well"]
KATEGORI_UTAMA = ["water_works", "water_tower", "pumping_station"]

JENIS_JALUR = ("jalur pemodelan mengikuti jaringan jalan (OSRM) "
               "— bukan data resmi PDAM Tirtanadi")


# ---------------------------------------------------------------- util HTTP
def http_post(url, data_str, timeout=180):
    """POST form-encoded; kembalikan (status, bytes). Pakai requests/urllib."""
    if requests is not None:
        r = requests.post(url, data={"data": data_str},
                          headers={"User-Agent": USER_AGENT}, timeout=timeout)
        return r.status_code, r.content
    req = urllib.request.Request(
        url,
        data=("data=" + urllib.parse.quote(data_str)).encode("utf-8"),
        headers={"User-Agent": USER_AGENT,
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def http_get(url, timeout=120):
    """GET; kembalikan (status, bytes)."""
    if requests is not None:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        return r.status_code, r.content
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


# ---------------------------------------------------------------- Overpass
def bangun_query_overpass():
    regex = "^(" + "|".join(NILAI_MAN_MADE) + ")$"
    bbox = f"({LAT_MIN},{LON_MIN},{LAT_MAX},{LON_MAX})"
    return f"""[out:json][timeout:120];
(
  node["man_made"~"{regex}"]{bbox};
  way["man_made"~"{regex}"]{bbox};
  relation["man_made"~"{regex}"]{bbox};
  node["amenity"="drinking_water"]{bbox};
  way["amenity"="drinking_water"]{bbox};
  relation["amenity"="drinking_water"]{bbox};
);
out center;
"""


def kategori_dari(tags):
    """Kategori fitur = nilai man_made bila ada, selain itu nilai amenity."""
    if tags.get("man_made") in NILAI_MAN_MADE:
        return tags["man_made"]
    if tags.get("amenity") == "drinking_water":
        return "drinking_water"
    return ""


def elemen_ke_fitur(el):
    """Satu elemen Overpass -> satu fitur GeoJSON Point (pusat untuk way/relation)."""
    if el.get("type") == "node":
        lat, lon = el.get("lat"), el.get("lon")
    else:
        pusat = el.get("center") or {}
        lat, lon = pusat.get("lat"), pusat.get("lon")
    if lat is None or lon is None:
        return None
    tags = el.get("tags") or {}
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "osm_id": f"{el.get('type')}/{el.get('id')}",
            "osm_type": el.get("type"),
            "name": tags.get("name", ""),
            "kategori": kategori_dari(tags),
            "lon": lon,
            "lat": lat,
        },
    }


# ---------------------------------------------------------------- OSRM
def slug(teks):
    return re.sub(r"[^A-Za-z0-9]+", "_", teks).strip("_")[:40] or "tanpa_nama"


def ambil_rute_osrm(fasilitas_utama):
    """Rute berkendara antar fasilitas utama terurut (berantai: 1->2, 2->3, ...).

    Simpan respons mentah per segmen; kembalikan daftar fitur LineString.
    """
    fitur = []
    for i in range(len(fasilitas_utama) - 1):
        a, b = fasilitas_utama[i], fasilitas_utama[i + 1]
        pa, pb = a["properties"], b["properties"]
        url = (f"{OSRM_URL}/{pa['lon']},{pa['lat']};{pb['lon']},{pb['lat']}"
               f"?overview=full&geometries=geojson")
        status, isi = http_get(url)
        nama_berkas = (f"osrm_rute_{i + 1:02d}_{slug(pa['name'])}"
                       f"_ke_{slug(pb['name'])}.json")
        path_mentah = os.path.join(DIR_MENTAH, nama_berkas)
        with open(path_mentah, "wb") as f:
            f.write(isi)
        if status != 200:
            print(f"  [OSRM] segmen {pa['name']} -> {pb['name']}: HTTP {status}, "
                  f"respons mentah tetap disimpan di {nama_berkas}")
            continue
        data = json.loads(isi.decode("utf-8"))
        rute = (data.get("routes") or [None])[0]
        if not rute or "geometry" not in rute:
            print(f"  [OSRM] segmen {pa['name']} -> {pb['name']}: tidak ada rute "
                  f"pada respons (code={data.get('code')})")
            continue
        fitur.append({
            "type": "Feature",
            "geometry": rute["geometry"],
            "properties": {
                "jenis": JENIS_JALUR,
                "dari": pa["name"],
                "ke": pb["name"],
                "jarak_km": round(rute["distance"] / 1000.0, 3),
            },
        })
        print(f"  [OSRM] {pa['name']} -> {pb['name']}: "
              f"{rute['distance'] / 1000.0:.3f} km (mentah: {nama_berkas})")
    return fitur


# ---------------------------------------------------------------- register
KOLOM_REGISTER = ["dataset", "sumber", "tanggal_perolehan", "datum_asli",
                  "crs_asli", "resolusi_atau_skala", "scene_id_atau_edisi",
                  "cakupan", "catatan"]


def tambah_register(baris_baru):
    """Tulis header bila berkas belum ada; tambahkan baris yang dataset-nya belum tercatat."""
    path = os.path.join(DIR_DATA, "register_data.csv")
    sudah_ada = set()
    mode = "a"
    if os.path.exists(path):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f, delimiter="|"):
                sudah_ada.add(row.get("dataset", ""))
    else:
        mode = "w"
    with open(path, mode, newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KOLOM_REGISTER, delimiter="|")
        if mode == "w":
            w.writeheader()
        for baris in baris_baru:
            if baris["dataset"] not in sudah_ada:
                w.writerow(baris)
                sudah_ada.add(baris["dataset"])
    return path


# ---------------------------------------------------------------- main
def main():
    os.makedirs(DIR_MENTAH, exist_ok=True)
    hari_ini = date.today().isoformat()
    cakupan = (f"Kota Medan — bbox lat {LAT_MIN}–{LAT_MAX}, "
               f"lon {LON_MIN}–{LON_MAX}")

    # --- 1. Overpass -------------------------------------------------------
    query = bangun_query_overpass()
    print("[Overpass] mengirim query ke", OVERPASS_URL)
    try:
        status, isi = http_post(OVERPASS_URL, query)
    except Exception as e:  # jaringan tidak terjangkau sama sekali
        print(f"[GAGAL] Overpass tidak terjangkau: {e}", file=sys.stderr)
        return 2
    path_mentah = os.path.join(DIR_MENTAH, "overpass_air_medan.json")
    with open(path_mentah, "wb") as f:
        f.write(isi)
    print(f"[Overpass] HTTP {status}; respons mentah disimpan: {path_mentah} "
          f"({len(isi)} byte)")
    if status != 200:
        print("[GAGAL] Overpass menjawab bukan 200; isi respons ada di berkas "
              "mentah untuk diperiksa. Tidak ada data yang dibuat.", file=sys.stderr)
        return 2

    data_osm = json.loads(isi.decode("utf-8"))
    elemen = data_osm.get("elements", [])
    fitur = [f for f in (elemen_ke_fitur(el) for el in elemen) if f is not None]
    terlewat = len(elemen) - len(fitur)
    print(f"[Overpass] {len(elemen)} elemen diterima, {len(fitur)} menjadi fitur"
          + (f", {terlewat} terlewat (tanpa koordinat/pusat)" if terlewat else ""))

    geojson_fasilitas = {"type": "FeatureCollection", "features": fitur}
    path_fasilitas = os.path.join(DIR_DATA, "fasilitas_air.geojson")
    with open(path_fasilitas, "w", encoding="utf-8") as f:
        json.dump(geojson_fasilitas, f, ensure_ascii=False, indent=1)
    print(f"[Tulis] {path_fasilitas}")

    # hitungan per kategori — murni dari hasil jalan
    per_kategori = {}
    for f in fitur:
        per_kategori[f["properties"]["kategori"]] = \
            per_kategori.get(f["properties"]["kategori"], 0) + 1
    for kat in sorted(per_kategori):
        print(f"    kategori {kat}: {per_kategori[kat]}")
    print(f"    TOTAL fasilitas: {len(fitur)}")

    # --- 2. OSRM -----------------------------------------------------------
    utama = [f for f in fitur
             if f["properties"]["kategori"] in KATEGORI_UTAMA
             and f["properties"]["name"]]
    # terurut: prioritas kategori (sesuai urutan KATEGORI_UTAMA), lalu nama
    utama.sort(key=lambda f: (KATEGORI_UTAMA.index(f["properties"]["kategori"]),
                              f["properties"]["name"].lower()))
    print(f"[OSRM] fasilitas utama bernama: {len(utama)}")
    fitur_rute = []
    if len(utama) >= 2:
        try:
            fitur_rute = ambil_rute_osrm(utama)
        except Exception as e:
            print(f"[OSRM] gagal dijangkau: {e} — jalur pemodelan dilewati, "
                  f"data fasilitas tetap disimpan.")
    else:
        print("[OSRM] dilewati: fasilitas utama bernama < 2, rute tidak dibuat.")

    path_jalur = None
    if fitur_rute:
        path_jalur = os.path.join(DIR_DATA, "jalur_pemodelan.geojson")
        with open(path_jalur, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": fitur_rute},
                      f, ensure_ascii=False, indent=1)
        print(f"[Tulis] {path_jalur} ({len(fitur_rute)} segmen)")

    # --- 3. Register --------------------------------------------------------
    baris = [
        {
            "dataset": "fasilitas_air.geojson",
            "sumber": "OpenStreetMap via Overpass API (overpass-api.de)",
            "tanggal_perolehan": hari_ini,
            "datum_asli": "WGS 84",
            "crs_asli": "EPSG:4326",
            "resolusi_atau_skala": "data vektor titik dari elemen OSM "
                                    "(node langsung; way/relation titik pusat)",
            "scene_id_atau_edisi": "query Overpass man_made=water_works/water_tower/"
                                   "reservoir_covered/pumping_station/water_well "
                                   "+ amenity=drinking_water, bbox Medan",
            "cakupan": cakupan,
            "catatan": f"{len(elemen)} elemen mentah -> {len(fitur)} fitur; "
                       f"respons mentah: data/mentah/overpass_air_medan.json; "
                       f"setiap fitur menyimpan osm_id aslinya",
        },
    ]
    if fitur_rute:
        baris.append({
            "dataset": "jalur_pemodelan.geojson",
            "sumber": "OSRM demo server (router.project-osrm.org), "
                      "jaringan jalan berbasis OpenStreetMap",
            "tanggal_perolehan": hari_ini,
            "datum_asli": "WGS 84",
            "crs_asli": "EPSG:4326",
            "resolusi_atau_skala": "geometri rute berkendara (driving) OSRM",
            "scene_id_atau_edisi": f"{len(fitur_rute)} segmen antar fasilitas "
                                    f"utama bernama",
            "cakupan": cakupan,
            "catatan": "Jalur PEMODELAN mengikuti jaringan jalan — BUKAN data "
                       "resmi PDAM Tirtanadi; respons mentah: "
                       "data/mentah/osrm_rute_*.json",
        })
    baris += [
        {
            "dataset": "RBI (Rupa Bumi Indonesia) Kota Medan",
            "sumber": "Badan Informasi Geospasial (BIG) via Ina-Geoportal",
            "tanggal_perolehan": "",
            "datum_asli": "SRGI2013",
            "crs_asli": "EPSG:4326 (sesuai berkas unduhan)",
            "resolusi_atau_skala": "skala sesuai paket unduhan RBI",
            "scene_id_atau_edisi": "",
            "cakupan": "Kota Medan",
            "catatan": "dataset Medan pada Ina-Geoportal hanya tersedia sebagai layanan peta (WMS); data BIG diperoleh via ArcGIS REST publik (kecamatan RBI)",
        },
        {
            "dataset": "DEMNAS",
            "sumber": "Badan Informasi Geospasial (BIG)",
            "tanggal_perolehan": "",
            "datum_asli": "SRGI2013 / EGM2008 (tinggi)",
            "crs_asli": "EPSG:4326 (sesuai berkas unduhan)",
            "resolusi_atau_skala": "resolusi sesuai tile DEMNAS (0,27 arc-second)",
            "scene_id_atau_edisi": "",
            "cakupan": "Kota Medan",
            "catatan": "berkas DEMNAS belum tersedia (unduhan portal bergate login); elevasi sementara memakai Copernicus DEM dan SRTM",
        },
    ]
    path_register = tambah_register(baris)
    print(f"[Tulis] {path_register}")
    print("[Selesai] Tahap 1 penarikan data selesai.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
