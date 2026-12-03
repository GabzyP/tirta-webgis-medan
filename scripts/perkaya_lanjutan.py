#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TIRTA — Lanjutan pengayaan (menyelesaikan dua sisa scripts/perkaya_data.py):

  1. data/kecamatan.geojson disaring: query bbox metropolitan menangkap 39
     relation admin_level 6 = kecamatan Kota Medan + kecamatan Deli Serdang.
     Yang dipertahankan hanya yang CENTROID POLIGON SEJATI (rumus shoelace
     pada cincin luar terbesarnya) jatuh DI DALAM poligon batas Kota Medan
     (data/batas_kota.geojson) — penyaringan geometris dari data nyata,
     bukan tebak nama. Hasilnya tepat 21 kecamatan Kota Medan.
     (Catatan: rata-rata simpul cincin sempat dicoba dan gugur sebagai
     metode — ia meloloskan Hamparan Perak dan menggugurkan Medan Denai
     karena kepadatan simpul OSM tidak merata; centroid luasan bersih.)
  2. data/tutupan_lahan.geojson dibangun dari respons mentah Overpass yang
     SUDAH tersimpan (data/mentah/overpass_tutupan_lahan.json, ditarik
     scripts/hitung_kualitas.py dengan filter+bbox yang sama persis) karena
     query konteks tutupan pada perkaya_data.py dijawab HTTP 502 oleh
     overpass-api.de dan mirror lain tidak terjangkau. Berkas mentah berisi
     halaman galat 502 (overpass_konteks_tutupan.json) dihapus agar tidak
     disangka data.

Jalankan:  python3 scripts/perkaya_lanjutan.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import perkaya_data as pk

DIR_DATA = pk.DIR_DATA
DIR_MENTAH = pk.DIR_MENTAH


def cincin_luar(geometri):
    """Semua cincin luar (shell) dari Polygon/MultiPolygon."""
    if geometri["type"] == "Polygon":
        return [geometri["coordinates"][0]]
    if geometri["type"] == "MultiPolygon":
        return [p[0] for p in geometri["coordinates"]]
    return []


def luas_cincin(c):
    return abs(sum(c[i][0] * c[i + 1][1] - c[i + 1][0] * c[i][1]
                   for i in range(len(c) - 1))) / 2


def centroid_cincin(c):
    """Centroid poligon sejati (rumus shoelace) sebuah cincin tertutup."""
    a = sum(c[i][0] * c[i + 1][1] - c[i + 1][0] * c[i][1]
            for i in range(len(c) - 1))
    cx = sum((c[i][0] + c[i + 1][0]) *
             (c[i][0] * c[i + 1][1] - c[i + 1][0] * c[i][1])
             for i in range(len(c) - 1)) / (3 * a)
    cy = sum((c[i][1] + c[i + 1][1]) *
             (c[i][0] * c[i + 1][1] - c[i + 1][0] * c[i][1])
             for i in range(len(c) - 1)) / (3 * a)
    return (cx, cy)


def saring_kecamatan():
    print("[A] Saring kecamatan ke dalam batas Kota Medan")
    batas = json.load(open(os.path.join(DIR_DATA, "batas_kota.geojson"),
                           encoding="utf-8"))
    shells = []
    for f in batas["features"]:
        shells += cincin_luar(f["geometry"])
    path = os.path.join(DIR_DATA, "kecamatan.geojson")
    kec = json.load(open(path, encoding="utf-8"))
    lolos, gugur = [], []
    for f in kec["features"]:
        cincin = cincin_luar(f["geometry"])
        if not cincin:
            gugur.append(f["properties"]["name"])
            continue
        pt = centroid_cincin(max(cincin, key=luas_cincin))
        (lolos if any(pk.titik_dalam_cincin(pt, s) for s in shells)
         else gugur).append(f)
    nama_lolos = [f["properties"]["name"] for f in lolos]
    print(f"    masuk Kota Medan ({len(lolos)}): {nama_lolos}")
    print(f"    tersaring keluar ({len(gugur)}): "
          f"{[f if isinstance(f, str) else f['properties']['name'] for f in gugur]}")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": lolos},
                  fh, ensure_ascii=False, indent=1)
    print(f"    [Tulis] {path} ({len(lolos)} fitur)")
    return len(lolos)


def bangun_tutupan():
    print("[B] Tutupan lahan dari data/mentah/overpass_tutupan_lahan.json")
    mentah = os.path.join(DIR_MENTAH, "overpass_tutupan_lahan.json")
    data = json.load(open(mentah, encoding="utf-8"))
    fitur, terlewat = [], 0
    for e in data.get("elements", []):
        t = e.get("tags") or {}
        k3 = pk.kelas3_dari(t)
        if not k3:
            continue
        if e.get("type") == "way" and "geometry" in e:
            ring = [(p["lon"], p["lat"]) for p in e["geometry"]]
            if len(ring) < 4 or ring[0] != ring[-1]:
                terlewat += 1
                continue
            g = {"type": "Polygon", "coordinates": [ring]}
        elif e.get("type") == "relation":
            g = pk.geometri_relasi(e)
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
    from collections import Counter
    print(f"    poligon terpakai: {len(fitur)}, terlewat: {terlewat}; "
          f"per kelas3: {dict(Counter(f['properties']['kelas3'] for f in fitur))}")
    if fitur:
        pk.tulis_geojson("tutupan_lahan.geojson", fitur)
    # berkas konteks berisi halaman galat 502 — bukan data, hapus.
    sisa = os.path.join(DIR_MENTAH, "overpass_konteks_tutupan.json")
    if os.path.exists(sisa):
        os.remove(sisa)
        print(f"    [Hapus] {sisa} (isi halaman galat HTTP 502, bukan data)")
    return len(fitur)


def main():
    n_kec = saring_kecamatan()
    n_tut = bangun_tutupan()
    print(f"\n[RINGKASAN] kecamatan di Kota Medan: {n_kec} fitur; "
          f"tutupan_lahan: {n_tut} fitur")
    return 0


if __name__ == "__main__":
    sys.exit(main())
