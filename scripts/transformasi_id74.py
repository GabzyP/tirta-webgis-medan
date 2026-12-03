#!/usr/bin/env python3
"""
TIRTA — Tahap 2: Transformasi datum ID74 <-> WGS 84 untuk fasilitas air Medan.

Untuk setiap fasilitas di data/fasilitas_air.geojson (koordinat WGS 84 dari
OpenStreetMap), skrip ini menghitung posisi yang sama pada datum lama ID74
dengan transformasi Helmert 7-parameter resmi BIG (arah sebaliknya), sehingga
terbentuk layer "arsip" data/fasilitas_id74.geojson yang dipakai slider geser
datum di WebGIS. Uji bolak-balik (round-trip) WGS84 -> ID74 -> WGS84 dicatat
di data/uji_posisi.csv sebagai bukti numerik ketelitian implementasi.

Parameter transformasi (sumber: Badan Informasi Geospasial, operasi koordinat
EPSG:1833 "ID74 to WGS 84", metode Helmert 7-parameter / Position Vector):
    dX = -1.977 m        dY = -13.060 m       dZ = -9.993 m
    Rx = -0.364 arcsec   Ry = -0.254 arcsec   Rz = -0.689 arcsec
    dS = -1.037 ppm
Parameter di atas adalah arah MAJU (ID74 -> WGS 84). Untuk arah sebaliknya
(WGS 84 -> ID74) skrip ini memakai invers eksak matriks transformasinya.

Ellipsoid:
    WGS 84 : a = 6378137 m, 1/f = 298.257223563
    ID74   : a = 6378160 m, 1/f = 298.65  (ellipsoid Bessel 1841 yang digeser,
             definisi datum Indonesian Datum 1974)

Pergeseran per titik dihitung setelah kedua posisi (WGS 84 dan ID74)
diproyeksikan ke grid UTM Zona 47N (EPSG:32647; meridian tengah 99 BT,
k0 = 0.9996, false easting 500000 m). pyproj tidak tersedia di lingkungan
ini, jadi proyeksi Transverse Mercator diimplementasikan sendiri memakai
rumus deret standar (Snyder, "Map Projections: A Working Manual") dengan
ellipsoid masing-masing datum.

Jalankan:  python3 scripts/transformasi_id74.py
Keluaran:  data/fasilitas_id74.geojson, data/uji_posisi.csv
Semua angka pada keluaran adalah hasil perhitungan skrip ini — tidak ada
angka yang ditulis manual.
"""

import csv
import json
import math
import os
import sys

try:
    import numpy as np
except ImportError:  # pragma: no cover
    sys.exit("numpy dibutuhkan untuk invers matriks Helmert.")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASUK = os.path.join(BASE, "data", "fasilitas_air.geojson")
KELUAR_GEOJSON = os.path.join(BASE, "data", "fasilitas_id74.geojson")
KELUAR_CSV = os.path.join(BASE, "data", "uji_posisi.csv")

# ---------- Parameter Helmert EPSG:1833 (BIG) — arah ID74 -> WGS 84 ----------
ARCSEC = math.pi / (180.0 * 3600.0)
HELMERT_T = np.array([-1.977, -13.060, -9.993])            # dX, dY, dZ (m)
HELMERT_R = np.array([-0.364, -0.254, -0.689]) * ARCSEC    # Rx, Ry, Rz (rad)
HELMERT_S = -1.037e-6                                       # dS (ppm -> fraksi)

# ---------- Ellipsoid ----------
WGS84 = {"a": 6378137.0, "f": 1.0 / 298.257223563}
ID74 = {"a": 6378160.0, "f": 1.0 / 298.65}


def matriks_helmert():
    """Matriks skala+rotasi (Position Vector) M = (1+s) * R untuk sudut kecil."""
    rx, ry, rz = HELMERT_R
    R = np.array([
        [1.0, -rz, ry],
        [rz, 1.0, -rx],
        [-ry, rx, 1.0],
    ])
    return (1.0 + HELMERT_S) * R


M_MAJU = matriks_helmert()          # ID74 -> WGS 84
M_BALIK = np.linalg.inv(M_MAJU)     # WGS 84 -> ID74 (invers eksak)


def helmert_maju(xyz_id74):
    """ECEF ID74 -> ECEF WGS 84 (arah EPSG:1833)."""
    return M_MAJU @ np.asarray(xyz_id74, dtype=float) + HELMERT_T


def helmert_balik(xyz_wgs84):
    """ECEF WGS 84 -> ECEF ID74 (invers dari EPSG:1833)."""
    return M_BALIK @ (np.asarray(xyz_wgs84, dtype=float) - HELMERT_T)


# ---------- Konversi geodetik <-> ECEF ----------
def geodetik_ke_ecef(lon_deg, lat_deg, h, ell):
    a, f = ell["a"], ell["f"]
    e2 = f * (2.0 - f)
    lon, lat = math.radians(lon_deg), math.radians(lat_deg)
    N = a / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
    return np.array([
        (N + h) * math.cos(lat) * math.cos(lon),
        (N + h) * math.cos(lat) * math.sin(lon),
        (N * (1.0 - e2) + h) * math.sin(lat),
    ])


def ecef_ke_geodetik(xyz, ell):
    a, f = ell["a"], ell["f"]
    e2 = f * (2.0 - f)
    x, y, z = float(xyz[0]), float(xyz[1]), float(xyz[2])
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1.0 - e2))
    for _ in range(100):
        N = a / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - N
        lat_baru = math.atan2(z, p * (1.0 - e2 * N / (N + h)))
        if abs(lat_baru - lat) < 1e-14:
            lat = lat_baru
            break
        lat = lat_baru
    N = a / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
    h = p / math.cos(lat) - N
    return math.degrees(lon), math.degrees(lat), h


# ---------- Proyeksi Transverse Mercator (UTM 47N) — deret Snyder ----------
def utm47n(lon_deg, lat_deg, ell):
    """Proyeksikan (lon, lat) ke grid UTM Zona 47N memakai ellipsoid `ell`."""
    a, f = ell["a"], ell["f"]
    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)
    k0 = 0.9996
    lon0 = math.radians(99.0)
    lon, lat = math.radians(lon_deg), math.radians(lat_deg)
    sin_lat, cos_lat, tan_lat = math.sin(lat), math.cos(lat), math.tan(lat)
    N = a / math.sqrt(1.0 - e2 * sin_lat ** 2)
    T = tan_lat ** 2
    C = ep2 * cos_lat ** 2
    A = (lon - lon0) * cos_lat
    # Panjang busur meridian dari ekuator
    M = a * (
        (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat
        - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * lat)
        + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * lat)
        - (35 * e2 ** 3 / 3072) * math.sin(6 * lat)
    )
    x = 500000.0 + k0 * N * (
        A + (1 - T + C) * A ** 3 / 6
        + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120
    )
    y = k0 * (
        M + N * tan_lat * (
            A ** 2 / 2
            + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24
            + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720
        )
    )
    return x, y


def wgs84_ke_id74(lon, lat):
    """Geodetik WGS 84 -> geodetik ID74 (tinggi dianggap 0)."""
    xyz = geodetik_ke_ecef(lon, lat, 0.0, WGS84)
    xyz74 = helmert_balik(xyz)
    lon74, lat74, _ = ecef_ke_geodetik(xyz74, ID74)
    return lon74, lat74


def id74_ke_wgs84(lon74, lat74):
    """Geodetik ID74 -> geodetik WGS 84 (arah maju EPSG:1833)."""
    xyz = geodetik_ke_ecef(lon74, lat74, 0.0, ID74)
    xyzw = helmert_maju(xyz)
    lon, lat, _ = ecef_ke_geodetik(xyzw, WGS84)
    return lon, lat


def main():
    with open(MASUK, encoding="utf-8") as fh:
        data = json.load(fh)

    fitur_keluar = []
    baris_csv = []
    daftar_geser = []

    for f in data.get("features", []):
        p = dict(f.get("properties") or {})
        lon, lat = p.get("lon"), p.get("lat")
        if lon is None or lat is None:
            c = f["geometry"]["coordinates"]
            lon, lat = c[0], c[1]

        lon74, lat74 = wgs84_ke_id74(lon, lat)

        # Pergeseran pada grid UTM 47N (masing-masing dengan ellipsoid datumnya)
        e_w, n_w = utm47n(lon, lat, WGS84)
        e_i, n_i = utm47n(lon74, lat74, ID74)
        geser_e = e_i - e_w
        geser_n = n_i - n_w
        geser_2d = math.hypot(geser_e, geser_n)
        daftar_geser.append(geser_2d)

        # Uji bolak-balik: ID74 -> WGS 84, residu pada grid UTM WGS 84
        lon_rt, lat_rt = id74_ke_wgs84(lon74, lat74)
        e_rt, n_rt = utm47n(lon_rt, lat_rt, WGS84)
        residu = math.hypot(e_rt - e_w, n_rt - n_w)

        p.update({
            "lon_id74": round(lon74, 7),
            "lat_id74": round(lat74, 7),
            "geser_e_m": round(geser_e, 3),
            "geser_n_m": round(geser_n, 3),
            "geser_2d_m": round(geser_2d, 3),
            "datum": "ID74 (hasil transformasi balik Helmert EPSG:1833 dari WGS 84)",
        })
        fitur_keluar.append({
            "type": "Feature",
            "properties": p,
            "geometry": {"type": "Point", "coordinates": [round(lon74, 7), round(lat74, 7)]},
        })
        baris_csv.append({
            "osm_id": p.get("osm_id", ""),
            "lon_wgs84": f"{lon:.7f}",
            "lat_wgs84": f"{lat:.7f}",
            "lon_id74": f"{lon74:.7f}",
            "lat_id74": f"{lat74:.7f}",
            "geser_2d_m": f"{geser_2d:.3f}",
            "residu_roundtrip_m": f"{residu:.6f}",
        })

    keluar = {
        "type": "FeatureCollection",
        "name": "fasilitas_id74",
        "keterangan": (
            "Posisi fasilitas pada datum ID74, dihitung dari posisi WGS 84 (OSM) "
            "dengan invers transformasi Helmert 7-parameter BIG EPSG:1833 oleh "
            "scripts/transformasi_id74.py. Layer simulasi arsip — bukan data "
            "historis PDAM asli."
        ),
        "features": fitur_keluar,
    }
    with open(KELUAR_GEOJSON, "w", encoding="utf-8") as fh:
        json.dump(keluar, fh, ensure_ascii=False, indent=1)

    kolom = ["osm_id", "lon_wgs84", "lat_wgs84", "lon_id74", "lat_id74",
             "geser_2d_m", "residu_roundtrip_m"]
    with open(KELUAR_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=kolom, delimiter="|")
        w.writeheader()
        w.writerows(baris_csv)

    residu_maks = max(float(b["residu_roundtrip_m"]) for b in baris_csv) if baris_csv else 0.0
    print(f"Titik diproses            : {len(baris_csv)}")
    print(f"Geser datum 2D rata-rata  : {sum(daftar_geser) / len(daftar_geser):.3f} m")
    print(f"Geser datum 2D maksimum   : {max(daftar_geser):.3f} m")
    print(f"Residu round-trip maksimum: {residu_maks:.6f} m")
    print(f"Ditulis: {KELUAR_GEOJSON}")
    print(f"Ditulis: {KELUAR_CSV}")


if __name__ == "__main__":
    main()
