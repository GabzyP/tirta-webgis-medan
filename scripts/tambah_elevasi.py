#!/usr/bin/env python3
"""
TIRTA — Tahap 2: Penambahan elevasi fasilitas dari Copernicus DEM.

Mengambil elevasi setiap fasilitas air di data/fasilitas_air.geojson dari
Open-Meteo Elevation API (https://api.open-meteo.com/v1/elevation), yang
menyajikan data Copernicus DEM, lalu menuliskannya sebagai properti
`elevasi_mdpl` pada berkas yang sama (semua properti lain dipertahankan).

Juga membuat data/profil_elevasi.json: sampel ±25 titik di sepanjang rute
terpanjang pada data/jalur_pemodelan.geojson, dengan jarak kumulatif yang
dihitung dari geometri rute (haversine) dan elevasi dari API yang sama —
bahan grafik profil elevasi jalur untuk analisis tekanan gravitasi.

Bila API tidak dapat dijangkau, skrip berhenti dengan pesan galat dan TIDAK
menulis elevasi apa pun (tidak ada elevasi karangan).

Jalankan:  python3 scripts/tambah_elevasi.py
"""

import json
import math
import os
import sys
import time

import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE_FASILITAS = os.path.join(BASE, "data", "fasilitas_air.geojson")
FILE_JALUR = os.path.join(BASE, "data", "jalur_pemodelan.geojson")
FILE_PROFIL = os.path.join(BASE, "data", "profil_elevasi.json")
API = "https://api.open-meteo.com/v1/elevation"
JUMLAH_SAMPEL_PROFIL = 25


def ambil_elevasi(titik):
    """titik: list[(lat, lon)] -> list elevasi (m) dari Open-Meteo/Copernicus DEM.

    Permintaan dipecah per 100 titik (dataset membesar dari 10 menjadi 558
    fasilitas pada pengayaan metropolitan) agar URL tidak terlalu panjang.
    """
    hasil_semua = []
    for i in range(0, len(titik), 50):
        kelompok = titik[i:i + 50]
        lat = ",".join(f"{t[0]:.6f}" for t in kelompok)
        lon = ",".join(f"{t[1]:.6f}" for t in kelompok)
        r = None
        for percobaan in range(5):  # API sempat membalas 429; hormati dengan backoff
            r = requests.get(API, params={"latitude": lat, "longitude": lon},
                             headers={"User-Agent": "TIRTA-WebGIS-SDG6-Medan/1.0"},
                             timeout=60)
            if r.status_code != 429:
                break
            tunggu = 10 * (percobaan + 1)
            print(f"  Open-Meteo 429 (batch mulai {i}); tunggu {tunggu} detik...")
            time.sleep(tunggu)
        r.raise_for_status()
        time.sleep(2)
        hasil = r.json().get("elevation")
        if not isinstance(hasil, list):
            hasil = [hasil]
        if len(hasil) != len(kelompok):
            raise ValueError(f"Jumlah elevasi dari API ({len(hasil)}) != "
                             f"jumlah titik ({len(kelompok)})")
        hasil_semua.extend(hasil)
    return hasil_semua


def haversine_m(lon1, lat1, lon2, lat2):
    R = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def sampel_sepanjang_rute(coords, n):
    """Ambil n titik tersebar merata menurut jarak kumulatif di sepanjang rute."""
    kumulatif = [0.0]
    for i in range(1, len(coords)):
        kumulatif.append(kumulatif[-1] + haversine_m(*coords[i - 1], *coords[i]))
    total = kumulatif[-1]
    sampel = []
    j = 0
    for k in range(n):
        target = total * k / (n - 1)
        while j < len(coords) - 2 and kumulatif[j + 1] < target:
            j += 1
        seg = kumulatif[j + 1] - kumulatif[j]
        frac = 0.0 if seg == 0 else (target - kumulatif[j]) / seg
        lon = coords[j][0] + frac * (coords[j + 1][0] - coords[j][0])
        lat = coords[j][1] + frac * (coords[j + 1][1] - coords[j][1])
        sampel.append({"jarak_km": round(target / 1000.0, 3), "lon": lon, "lat": lat})
    return sampel, total


def main():
    with open(FILE_FASILITAS, encoding="utf-8") as fh:
        fasilitas = json.load(fh)
    fitur = fasilitas.get("features", [])
    titik = []
    for f in fitur:
        p = f.get("properties") or {}
        lon, lat = p.get("lon"), p.get("lat")
        if lon is None or lat is None:
            c = f["geometry"]["coordinates"]
            lon, lat = c[0], c[1]
        titik.append((lat, lon))

    try:
        elevasi = ambil_elevasi(titik)
    except Exception as e:
        sys.exit(f"GAGAL mengambil elevasi fasilitas dari Open-Meteo API: {e} "
                 "— tidak ada elevasi yang ditulis.")

    berhasil = 0
    for f, e in zip(fitur, elevasi):
        if e is not None:
            f["properties"]["elevasi_mdpl"] = e
            berhasil += 1
    with open(FILE_FASILITAS, "w", encoding="utf-8") as fh:
        json.dump(fasilitas, fh, ensure_ascii=False, indent=1)
    print(f"Elevasi fasilitas: {berhasil} dari {len(fitur)} titik berhasil dari Open-Meteo (Copernicus DEM).")

    # ---- Profil elevasi rute terpanjang ----
    if not os.path.exists(FILE_JALUR):
        print("data/jalur_pemodelan.geojson tidak ada — profil elevasi dilewati.")
        return
    with open(FILE_JALUR, encoding="utf-8") as fh:
        jalur = json.load(fh)
    rute = None
    panjang_maks = -1.0
    for f in jalur.get("features", []):
        coords = f["geometry"]["coordinates"]
        total = sum(haversine_m(*coords[i - 1], *coords[i]) for i in range(1, len(coords)))
        if total > panjang_maks:
            panjang_maks, rute = total, f
    if rute is None:
        print("Tidak ada rute pada jalur_pemodelan — profil elevasi dilewati.")
        return

    sampel, total_m = sampel_sepanjang_rute(rute["geometry"]["coordinates"], JUMLAH_SAMPEL_PROFIL)
    try:
        elev_sampel = ambil_elevasi([(s["lat"], s["lon"]) for s in sampel])
    except Exception as e:
        sys.exit(f"GAGAL mengambil elevasi profil dari Open-Meteo API: {e} "
                 "— profil_elevasi.json tidak ditulis.")
    for s, e in zip(sampel, elev_sampel):
        s["elevasi_mdpl"] = e
        s["lon"] = round(s["lon"], 6)
        s["lat"] = round(s["lat"], 6)

    profil = {
        "keterangan": ("Profil elevasi di sepanjang rute pemodelan terpanjang "
                       "(OSRM) — elevasi Copernicus DEM via Open-Meteo Elevation API; "
                       "jarak kumulatif dihitung dari geometri rute."),
        "dari": (rute.get("properties") or {}).get("dari"),
        "ke": (rute.get("properties") or {}).get("ke"),
        "panjang_rute_km": round(total_m / 1000.0, 3),
        "jumlah_sampel": len(sampel),
        "sumber_elevasi": "Copernicus DEM via Open-Meteo Elevation API (api.open-meteo.com/v1/elevation)",
        "sampel": sampel,
    }
    with open(FILE_PROFIL, "w", encoding="utf-8") as fh:
        json.dump(profil, fh, ensure_ascii=False, indent=1)
    print(f"Profil elevasi: {len(sampel)} sampel sepanjang rute "
          f"{profil['dari']} -> {profil['ke']} ({profil['panjang_rute_km']} km).")
    print(f"Ditulis: {FILE_PROFIL}")


if __name__ == "__main__":
    main()
