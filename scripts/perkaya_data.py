#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TIRTA — Pengayaan dataset (menjawab penilaian "dataset terlalu tipis").

Semua data tetap NYATA dari API publik — tidak ada satu pun fitur karangan:
  1. Fasilitas air diperluas ke bbox Medan metropolitan (lat 3.30-3.85,
     lon 98.40-99.00) dengan tag tambahan (storage_tank, office=water_utility,
     natural=water bernama) lalu digabung + deduplikasi (osm_id) ke
     data/fasilitas_air.geojson yang sudah ada.
  2. Layer konteks baru dari OpenStreetMap (Overpass):
       data/batas_kota.geojson    poligon batas administrasi Kota Medan
       data/kecamatan.geojson     poligon kecamatan (bila tersedia di OSM)
       data/sungai.geojson        garis sungai bernama (waterway river/stream)
       data/tutupan_lahan.geojson poligon tutupan lahan + properti kelas3
                                  (pemetaan sama seperti scripts/hitung_kualitas.py)
     Respons mentah setiap query disimpan di data/mentah/.
  3. Jalur OSRM diperbarui bila fasilitas utama bernama bertambah
     (maks. 6 segmen, prioritas water_works > water_tower > pumping_station).

Jalankan:  python3 scripts/perkaya_data.py
Setelah skrip ini, jalankan ulang berurutan:
  transformasi_id74.py -> tambah_elevasi.py -> hitung_kualitas.py
"""

import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ambil_data as ad  # pakai ulang http_post/http_get + ambil_rute_osrm

ROOT = ad.ROOT
DIR_DATA = ad.DIR_DATA
DIR_MENTAH = ad.DIR_MENTAH

# bbox Medan metropolitan & Kota Medan (untuk layer konteks)
M_LAT_MIN, M_LON_MIN, M_LAT_MAX, M_LON_MAX = 3.30, 98.40, 3.85, 99.00
K_LAT_MIN, K_LON_MIN, K_LAT_MAX, K_LON_MAX = ad.LAT_MIN, ad.LON_MIN, ad.LAT_MAX, ad.LON_MAX

NILAI_MAN_MADE_BARU = ["water_works", "water_tower", "reservoir_covered",
                      "pumping_station", "water_well", "storage_tank"]
PRIORITAS_UTAMA = ["water_works", "water_tower", "pumping_station"]


def overpass(query, nama_mentah):
    """Kirim query ke Overpass (mirror cadangan bila server utama gagal),
    simpan respons mentah, kembalikan dict JSON."""
    for url in (ad.OVERPASS_URL, "https://overpass.kumi.systems/api/interpreter",
                "https://overpass.nchc.org.tw/api/interpreter"):
        try:
            status, isi = ad.http_post(url, query, timeout=300)
        except Exception as e:
            print(f"  [Overpass] {url} tidak terjangkau: {e}")
            continue
        path = os.path.join(DIR_MENTAH, nama_mentah)
        with open(path, "wb") as f:
            f.write(isi)
        print(f"  [Overpass] {url} HTTP {status}; mentah: {nama_mentah} "
              f"({len(isi)} byte)")
        if status == 200:
            try:
                return json.loads(isi.decode("utf-8"))
            except ValueError:
                print(f"  [Overpass] isi dari {url} bukan JSON valid, "
                      f"coba mirror lain")
                continue
        print(f"  [Overpass] status bukan 200 dari {url}, coba mirror lain")
    return None


# ---------------------------------------------------------------- fasilitas
def kategori_baru(tags):
    if tags.get("man_made") in NILAI_MAN_MADE_BARU:
        return tags["man_made"]
    if tags.get("amenity") == "drinking_water":
        return "drinking_water"
    if tags.get("office") == "water_utility":
        return "water_utility"
    if tags.get("natural") == "water":
        return "natural_water"
    return ""


def query_fasilitas_metro():
    regex = "^(" + "|".join(NILAI_MAN_MADE_BARU) + ")$"
    bbox = f"({M_LAT_MIN},{M_LON_MIN},{M_LAT_MAX},{M_LON_MAX})"
    return f"""[out:json][timeout:240];
(
  node["man_made"~"{regex}"]{bbox};
  way["man_made"~"{regex}"]{bbox};
  relation["man_made"~"{regex}"]{bbox};
  node["amenity"="drinking_water"]{bbox};
  way["amenity"="drinking_water"]{bbox};
  relation["amenity"="drinking_water"]{bbox};
  node["office"="water_utility"]{bbox};
  way["office"="water_utility"]{bbox};
  relation["office"="water_utility"]{bbox};
  way["natural"="water"]["name"]{bbox};
  relation["natural"="water"]["name"]{bbox};
);
out center;
"""


def gabung_fasilitas():
    print("[1] Fasilitas air — bbox metropolitan + tag tambahan")
    path_lama = os.path.join(DIR_DATA, "fasilitas_air.geojson")
    lama = json.load(open(path_lama, encoding="utf-8"))["features"]
    sebelum = Counter(f["properties"]["kategori"] for f in lama)
    print(f"    sebelum: total {len(lama)} {dict(sebelum)}")

    data = overpass(query_fasilitas_metro(), "overpass_air_metro.json")
    if data is None:
        print("    [GAGAL] semua mirror Overpass gagal; fasilitas tidak diubah.")
        return lama, sebelum, dict(sebelum), 0
    fitur_baru = []
    for el in data.get("elements", []):
        f = ad.elemen_ke_fitur(el)
        if f is None:
            continue
        # elemen_ke_fitur memakai daftar tag lama; hitung ulang kategori di sini
        kat = kategori_baru(el.get("tags") or {})
        if not kat:
            continue
        f["properties"]["kategori"] = kat
        fitur_baru.append(f)
    print(f"    hasil query metro: {len(fitur_baru)} fitur")

    gabungan, terlihat = [], set()
    for f in lama + fitur_baru:  # yang lama dipertahankan (sudah ada elevasi)
        oid = f["properties"]["osm_id"]
        if oid in terlihat:
            continue
        terlihat.add(oid)
        gabungan.append(f)
    sesudah = Counter(f["properties"]["kategori"] for f in gabungan)
    print(f"    sesudah: total {len(gabungan)} {dict(sesudah)}")
    with open(path_lama, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": gabungan},
                  f, ensure_ascii=False, indent=1)
    print(f"    [Tulis] {path_lama}")
    return gabungan, sebelum, sesudah, len(fitur_baru)


# ---------------------------------------------------------------- geometri
def jahit_cincin(ways):
    """Gabung daftar garis [(lon,lat),...] menjadi cincin tertutup sebisa mungkin."""
    sisa = [list(w) for w in ways if len(w) >= 2]
    cincin = []
    while sisa:
        r = sisa.pop(0)
        berubah = True
        while berubah and r[0] != r[-1]:
            berubah = False
            for i, w in enumerate(sisa):
                if w[0] == r[-1]:
                    r += w[1:]; sisa.pop(i); berubah = True; break
                if w[-1] == r[-1]:
                    r += w[::-1][1:]; sisa.pop(i); berubah = True; break
                if w[-1] == r[0]:
                    r = w[:-1] + r; sisa.pop(i); berubah = True; break
                if w[0] == r[0]:
                    r = w[::-1][:-1] + r; sisa.pop(i); berubah = True; break
        if r[0] == r[-1] and len(r) >= 4:
            cincin.append(r)
    return cincin


def titik_dalam_cincin(pt, cincin):
    x, y = pt
    dalam = False
    j = len(cincin) - 1
    for i in range(len(cincin)):
        xi, yi = cincin[i]
        xj, yj = cincin[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi) + xi):
            dalam = not dalam
        j = i
    return dalam


def geometri_relasi(el):
    """Bangun Polygon/MultiPolygon dari member way ber-geometri sebuah relation."""
    luar, dalam = [], []
    for m in el.get("members", []):
        if m.get("type") != "way" or "geometry" not in m:
            continue
        garis = [(p["lon"], p["lat"]) for p in m["geometry"]]
        (dalam if m.get("role") == "inner" else luar).append(garis)
    cincin_luar = jahit_cincin(luar)
    if not cincin_luar:
        return None
    cincin_dalam = jahit_cincin(dalam)
    poligon = []
    for cl in cincin_luar:
        lubang = [cd for cd in cincin_dalam if titik_dalam_cincin(cd[0], cl)]
        poligon.append([cl] + lubang)
    if len(poligon) == 1:
        return {"type": "Polygon", "coordinates": poligon[0]}
    return {"type": "MultiPolygon", "coordinates": poligon}


def tulis_geojson(nama, fitur):
    path = os.path.join(DIR_DATA, nama)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": fitur},
                  f, ensure_ascii=False, indent=1)
    print(f"    [Tulis] {path} ({len(fitur)} fitur)")
    return path


# ---------------------------------------------------------------- konteks
def layer_batas():
    print("[2a] Batas administrasi Kota Medan + kecamatan")
    bbox = f"({K_LAT_MIN},{K_LON_MIN},{K_LAT_MAX},{K_LON_MAX})"
    q = f"""[out:json][timeout:240];
(
  relation["boundary"="administrative"]["name"="Kota Medan"];
  relation["boundary"="administrative"]["admin_level"~"^(6|7|8)$"]{bbox};
);
out geom;
"""
    data = overpass(q, "overpass_konteks_batas.json")
    if data is None:
        print("    [GAGAL] query batas gagal; layer batas/kecamatan dilewati.")
        return 0, 0
    relasi = [e for e in data.get("elements", []) if e.get("type") == "relation"]
    print(f"    relation administratif diterima: {len(relasi)}")
    kota = [e for e in relasi if (e.get("tags") or {}).get("name") == "Kota Medan"]
    n_kota = 0
    if kota:
        g = geometri_relasi(kota[0])
        if g:
            t = kota[0]["tags"]
            tulis_geojson("batas_kota.geojson", [{
                "type": "Feature", "geometry": g,
                "properties": {"osm_id": f"relation/{kota[0]['id']}",
                               "name": t.get("name", ""),
                               "admin_level": t.get("admin_level", ""),
                               "sumber": "OpenStreetMap via Overpass API"}}])
            n_kota = 1
        else:
            print("    [GAGAL] geometri relation Kota Medan tidak terakit penuh.")
    else:
        print("    [GAGAL] relation bernama 'Kota Medan' tidak ditemukan.")

    # kecamatan: level administratif (selain level kota) yang jumlahnya
    # masuk akal untuk 21 kecamatan Medan — dipilih dari data, bukan ditebak.
    level_kota = (kota[0].get("tags") or {}).get("admin_level") if kota else None
    per_level = Counter((e.get("tags") or {}).get("admin_level", "")
                        for e in relasi)
    print(f"    sebaran admin_level: {dict(per_level)} (level kota: {level_kota})")
    fitur_kec = []
    for lvl, n in per_level.items():
        if lvl == level_kota or not (10 <= n <= 40):
            continue
        for e in relasi:
            t = e.get("tags") or {}
            if t.get("admin_level") != lvl:
                continue
            g = geometri_relasi(e)
            if g:
                fitur_kec.append({
                    "type": "Feature", "geometry": g,
                    "properties": {"osm_id": f"relation/{e['id']}",
                                   "name": t.get("name", ""),
                                   "admin_level": lvl,
                                   "sumber": "OpenStreetMap via Overpass API"}})
        if fitur_kec:
            print(f"    kecamatan dipilih dari admin_level {lvl}: "
                  f"{len(fitur_kec)} poligon terakit")
            break
    if fitur_kec:
        tulis_geojson("kecamatan.geojson", fitur_kec)
    else:
        print("    kecamatan: tidak ada kelompok level yang layak / "
              "geometri tidak terakit — layer dilewati.")
    return n_kota, len(fitur_kec)


def layer_sungai():
    print("[2b] Sungai bernama di Kota Medan")
    bbox = f"({K_LAT_MIN},{K_LON_MIN},{K_LAT_MAX},{K_LON_MAX})"
    q = f"""[out:json][timeout:240];
way["waterway"~"^(river|stream)$"]["name"]{bbox};
out geom;
"""
    data = overpass(q, "overpass_konteks_sungai.json")
    if data is None:
        print("    [GAGAL] query sungai gagal; layer dilewati.")
        return 0
    fitur = []
    for e in data.get("elements", []):
        if "geometry" not in e:
            continue
        t = e.get("tags") or {}
        fitur.append({
            "type": "Feature",
            "geometry": {"type": "LineString",
                         "coordinates": [(p["lon"], p["lat"])
                                         for p in e["geometry"]]},
            "properties": {"osm_id": f"way/{e['id']}",
                           "name": t.get("name", ""),
                           "waterway": t.get("waterway", ""),
                           "sumber": "OpenStreetMap via Overpass API"}})
    if fitur:
        tulis_geojson("sungai.geojson", fitur)
    nama = sorted({f["properties"]["name"] for f in fitur})
    print(f"    sungai bernama yang ditemukan: {nama}")
    return len(fitur)


def kelas3_dari(tags):
    """Sama persis dengan pemetaan pada scripts/hitung_kualitas.py."""
    landuse = tags.get("landuse", "")
    natural = tags.get("natural", "")
    leisure = tags.get("leisure", "")
    if landuse in ("forest", "grass", "meadow") or natural == "wood" \
            or leisure == "park":
        return "Vegetasi"
    if landuse in ("residential", "commercial", "industrial", "retail"):
        return "Terbangun"
    if natural == "water" or landuse in ("basin", "reservoir"):
        return "Badan Air & Terbuka"
    return ""


def layer_tutupan():
    print("[2c] Tutupan lahan Kota Medan")
    bbox = f"({K_LAT_MIN},{K_LON_MIN},{K_LAT_MAX},{K_LON_MAX})"
    q = f"""[out:json][timeout:240];
(
  way["landuse"~"^(forest|grass|meadow|residential|commercial|industrial|retail|basin|reservoir)$"]{bbox};
  way["natural"~"^(wood|water)$"]{bbox};
  way["leisure"="park"]{bbox};
  relation["landuse"~"^(forest|grass|meadow|residential|commercial|industrial|retail|basin|reservoir)$"]{bbox};
  relation["natural"~"^(wood|water)$"]{bbox};
  relation["leisure"="park"]{bbox};
);
out geom;
"""
    data = overpass(q, "overpass_konteks_tutupan.json")
    if data is None:
        print("    [GAGAL] query tutupan lahan gagal; layer dilewati.")
        return 0
    fitur, terlewat = [], 0
    for e in data.get("elements", []):
        t = e.get("tags") or {}
        k3 = kelas3_dari(t)
        if not k3:
            continue
        if e.get("type") == "way" and "geometry" in e:
            ring = [(p["lon"], p["lat"]) for p in e["geometry"]]
            if len(ring) < 4 or ring[0] != ring[-1]:
                terlewat += 1
                continue
            g = {"type": "Polygon", "coordinates": [ring]}
        elif e.get("type") == "relation":
            g = geometri_relasi(e)
            if g is None:
                terlewat += 1
                continue
        else:
            continue
        fitur.append({
            "type": "Feature", "geometry": g,
            "properties": {"osm_id": f"{e['type']}/{e['id']}",
                           "name": t.get("name", ""),
                           "landuse": t.get("landuse", ""),
                           "natural": t.get("natural", ""),
                           "leisure": t.get("leisure", ""),
                           "kelas3": k3,
                           "sumber": "OpenStreetMap via Overpass API"}})
    print(f"    poligon terpakai: {len(fitur)}, terlewat (geometri tak tertutup): "
          f"{terlewat}; per kelas3: {dict(Counter(f['properties']['kelas3'] for f in fitur))}")
    if fitur:
        tulis_geojson("tutupan_lahan.geojson", fitur)
    return len(fitur)


# ---------------------------------------------------------------- jalur
def perbarui_jalur(fasilitas):
    print("[3] Jalur OSRM antar fasilitas utama bernama")
    utama = [f for f in fasilitas
             if f["properties"]["kategori"] in PRIORITAS_UTAMA
             and f["properties"]["name"]]
    utama.sort(key=lambda f: (PRIORITAS_UTAMA.index(f["properties"]["kategori"]),
                              f["properties"]["name"].lower(),
                              f["properties"]["osm_id"]))
    print(f"    fasilitas utama bernama: {len(utama)}")
    for f in utama:
        print(f"      - {f['properties']['name']} "
              f"({f['properties']['kategori']}, {f['properties']['osm_id']})")
    dipilih = utama[:7]  # maks. 6 segmen berantai
    if len(dipilih) < 2:
        print("    dilewati: fasilitas utama bernama < 2; jalur lama dipertahankan.")
        return None
    try:
        fitur_rute = ad.ambil_rute_osrm(dipilih)
    except Exception as e:
        print(f"    [OSRM] gagal: {e}; jalur lama dipertahankan.")
        return None
    if not fitur_rute:
        print("    tidak ada rute terbentuk; jalur lama dipertahankan.")
        return None
    path = tulis_geojson("jalur_pemodelan.geojson", fitur_rute)
    return len(fitur_rute)


def main():
    os.makedirs(DIR_MENTAH, exist_ok=True)
    fasilitas, sebelum, sesudah, n_query = gabung_fasilitas()
    n_kota, n_kec = layer_batas()
    n_sungai = layer_sungai()
    n_tutupan = layer_tutupan()
    n_jalur = perbarui_jalur(fasilitas)
    print("\n[RINGKASAN]")
    print(f"  fasilitas: {sum(sebelum.values())} -> {sum(sesudah.values())} "
          f"(query metro menghasilkan {n_query} fitur)")
    print(f"  sebelum: {dict(sebelum)}")
    print(f"  sesudah: {dict(sesudah)}")
    print(f"  batas_kota: {n_kota} fitur; kecamatan: {n_kec} fitur; "
          f"sungai: {n_sungai} fitur; tutupan_lahan: {n_tutupan} fitur; "
          f"jalur segmen: {n_jalur}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
