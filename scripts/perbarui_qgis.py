#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TIRTA — Perbarui proyek QGIS (qgis/tirta.qgs + tirta.qgz) setelah pengayaan.

Menambahkan layer konteks baru ke proyek yang sudah ada:
  Titik Validasi (WorldCover), Sungai (OSM), Tutupan Lahan (OSM, berkategori
  kelas3), Kecamatan Kota Medan (OSM), Batas Kota Medan (OSM)
dan menambahkan 3 kategori baru (storage_tank, water_utility, natural_water)
ke renderer berkategori layer Fasilitas Air, mengikuti membesarnya dataset
(10 -> 558 fitur). Blok maplayer baru dikloning dari blok layer Jalur yang
sudah valid di berkas yang sama; simbol poligon memakai SimpleFill standar
QGIS 3.34. Berkas hasil divalidasi dengan parse XML.

Jalankan:  python3 scripts/perbarui_qgis.py
"""

import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QGS = os.path.join(BASE, "qgis", "tirta.qgs")
QGZ = os.path.join(BASE, "qgis", "tirta.qgz")
DIR_DATA = os.path.join(BASE, "data")

TS = "20261203120000"
LAYER_BARU = [
    # (kunci, id, nama tampilan, berkas, jenis renderer)
    ("titik_validasi", f"titik_validasi_{TS}008", "Titik Validasi (ESA WorldCover)",
     "titik_validasi.geojson", "titik"),
    ("sungai", f"sungai_{TS}006", "Sungai (OSM)", "sungai.geojson", "garis"),
    ("tutupan_lahan", f"tutupan_lahan_{TS}007", "Tutupan Lahan (OSM)",
     "tutupan_lahan.geojson", "tutupan"),
    ("kecamatan", f"kecamatan_{TS}005", "Kecamatan Kota Medan (OSM)",
     "kecamatan.geojson", "kecamatan"),
    ("batas_kota", f"batas_kota_{TS}004", "Batas Kota Medan (OSM)",
     "batas_kota.geojson", "batas"),
]


def semua_koordinat(geom):
    if geom is None:
        return
    if geom["type"] == "Point":
        yield geom["coordinates"]
    elif geom["type"] in ("LineString", "MultiPoint"):
        yield from geom["coordinates"]
    elif geom["type"] in ("Polygon", "MultiLineString"):
        for bagian in geom["coordinates"]:
            yield from bagian
    elif geom["type"] == "MultiPolygon":
        for poli in geom["coordinates"]:
            for cincin in poli:
                yield from cincin


def extent_dan_field(nama_berkas):
    data = json.load(open(os.path.join(DIR_DATA, nama_berkas), encoding="utf-8"))
    xs, ys = [], []
    for f in data["features"]:
        for c in semua_koordinat(f.get("geometry")):
            xs.append(c[0]); ys.append(c[1])
    fields = list(data["features"][0]["properties"].keys()) if data["features"] else []
    return (min(xs), min(ys), max(xs), max(ys)), fields


def blok_field(fields):
    potongan = []
    for nama in fields:
        potongan.append(f"""        <field name="{nama}" configurationFlags="None">
          <editWidget type="TextEdit">
            <config>
              <Option/>
            </config>
          </editWidget>
          <constraint notnull_strength="0" unique_strength="0" constraints="0" exp_strength="0"/>
          <constraintExpressions>
            <constraint exp="" desc=""/>
          </constraintExpressions>
        </field>""")
    return "\n".join(potongan)


def simbol_marker(warna):
    return f"""        <symbol name="0" type="marker" alpha="1" clip_to_extent="1" force_rhr="0" is_animated="0" frame_rate="10">
          <layer class="SimpleMarker" enabled="1" locked="0" pass="0">
            <Option type="Map">
              <Option name="angle" value="0" type="QString"/>
              <Option name="cap_style" value="square" type="QString"/>
              <Option name="color" value="{warna}" type="QString"/>
              <Option name="horizontal_anchor_point" value="1" type="QString"/>
              <Option name="join_style" value="bevel" type="QString"/>
              <Option name="name" value="circle" type="QString"/>
              <Option name="offset" value="0,0" type="QString"/>
              <Option name="offset_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="offset_unit" value="MM" type="QString"/>
              <Option name="outline_color" value="255,255,255,255" type="QString"/>
              <Option name="outline_style" value="solid" type="QString"/>
              <Option name="outline_width" value="0.3" type="QString"/>
              <Option name="outline_width_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="outline_width_unit" value="MM" type="QString"/>
              <Option name="scale_method" value="diameter" type="QString"/>
              <Option name="size" value="2.6" type="QString"/>
              <Option name="size_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="size_unit" value="MM" type="QString"/>
              <Option name="vertical_anchor_point" value="1" type="QString"/>
            </Option>
          </layer>
        </symbol>"""


def simbol_garis(warna, lebar="0.5", gaya="solid"):
    return f"""        <symbol name="0" type="line" alpha="1" clip_to_extent="1" force_rhr="0" is_animated="0" frame_rate="10">
          <layer class="SimpleLine" enabled="1" locked="0" pass="0">
            <Option type="Map">
              <Option name="capstyle" value="round" type="QString"/>
              <Option name="customdash" value="5;2" type="QString"/>
              <Option name="customdash_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="customdash_unit" value="MM" type="QString"/>
              <Option name="draw_inside_polygon" value="0" type="QString"/>
              <Option name="joinstyle" value="round" type="QString"/>
              <Option name="line_color" value="{warna}" type="QString"/>
              <Option name="line_style" value="{gaya}" type="QString"/>
              <Option name="line_width" value="{lebar}" type="QString"/>
              <Option name="line_width_unit" value="MM" type="QString"/>
              <Option name="offset" value="0" type="QString"/>
              <Option name="offset_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="offset_unit" value="MM" type="QString"/>
              <Option name="use_custom_dash" value="0" type="QString"/>
              <Option name="width_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
            </Option>
          </layer>
        </symbol>"""


def simbol_isi(nama, warna, warna_garis, lebar_garis="0.3", gaya_isi="solid"):
    return f"""        <symbol name="{nama}" type="fill" alpha="1" clip_to_extent="1" force_rhr="0" is_animated="0" frame_rate="10">
          <layer class="SimpleFill" enabled="1" locked="0" pass="0">
            <Option type="Map">
              <Option name="border_width_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="color" value="{warna}" type="QString"/>
              <Option name="join_style" value="bevel" type="QString"/>
              <Option name="offset" value="0,0" type="QString"/>
              <Option name="offset_map_unit_scale" value="3x:0,0,0,0,0,0" type="QString"/>
              <Option name="offset_unit" value="MM" type="QString"/>
              <Option name="outline_color" value="{warna_garis}" type="QString"/>
              <Option name="outline_style" value="solid" type="QString"/>
              <Option name="outline_width" value="{lebar_garis}" type="QString"/>
              <Option name="outline_width_unit" value="MM" type="QString"/>
              <Option name="style" value="{gaya_isi}" type="QString"/>
            </Option>
          </layer>
        </symbol>"""


def renderer(jenis):
    if jenis == "titik":
        return ('<renderer-v2 type="singleSymbol" symbollevels="0" '
                'enableorderby="0" forceraster="0">\n      <symbols>\n'
                + simbol_marker("122,60,160,255")
                + '\n      </symbols>\n      <rotation/>\n      <sizescale/>\n    </renderer-v2>')
    if jenis == "garis":
        return ('<renderer-v2 type="singleSymbol" symbollevels="0" '
                'enableorderby="0" forceraster="0">\n      <symbols>\n'
                + simbol_garis("31,119,180,255")
                + '\n      </symbols>\n      <rotation/>\n      <sizescale/>\n    </renderer-v2>')
    if jenis == "batas":
        return ('<renderer-v2 type="singleSymbol" symbollevels="0" '
                'enableorderby="0" forceraster="0">\n      <symbols>\n'
                + simbol_isi("0", "0,0,0,0", "30,30,30,255", "0.8", "no")
                + '\n      </symbols>\n      <rotation/>\n      <sizescale/>\n    </renderer-v2>')
    if jenis == "kecamatan":
        return ('<renderer-v2 type="singleSymbol" symbollevels="0" '
                'enableorderby="0" forceraster="0">\n      <symbols>\n'
                + simbol_isi("0", "255,236,170,70", "170,130,50,255", "0.35")
                + '\n      </symbols>\n      <rotation/>\n      <sizescale/>\n    </renderer-v2>')
    if jenis == "tutupan":
        cats = [("0", "Vegetasi", "56,168,80,150"),
                ("1", "Terbangun", "214,80,60,150"),
                # & wajib di-escape dalam atribut XML
                ("2", "Badan Air &amp; Terbuka", "52,120,198,150")]
        kategori = "\n".join(
            f'      <category symbol="{i}" value="{v}" label="{v}" render="true"/>'
            for i, v, _ in cats)
        simbol = "\n".join(simbol_isi(i, w, "90,90,90,255", "0.15")
                           for i, _, w in cats)
        sumber = simbol_isi("@kelas3@0", cats[0][2], "90,90,90,255", "0.15")
        return ('<renderer-v2 type="categorizedSymbol" attr="kelas3" '
                'symbollevels="0" enableorderby="0" forceraster="0">\n'
                f'    <categories>\n{kategori}\n    </categories>\n'
                f'    <symbols>\n{simbol}\n    </symbols>\n'
                f'    <source-symbol>\n{sumber}\n    </source-symbol>\n'
                '    <rotation/>\n    <sizescale/>\n    </renderer-v2>')
    raise ValueError(jenis)


SRS = """      <srs>
      <spatialrefsys>
        <description>WGS 84</description>
        <projectionacronym>longlat</projectionacronym>
        <ellipsoidacronym>EPSG:7030</ellipsoidacronym>
        <geographicflag>true</geographicflag>
        <proj4>+proj=longlat +datum=WGS84 +no_defs</proj4>
        <srsid>3452</srsid>
        <srid>4326</srid>
        <authid>EPSG:4326</authid>
        <type>2</type>
        <deprecated>false</deprecated>
      </spatialrefsys>
      </srs>"""


def blok_maplayer(lid, nama, berkas, jenis, extent, fields):
    (xmin, ymin, xmax, ymax) = extent
    preview = fields[1] if len(fields) > 1 else (fields[0] if fields else "")
    return f"""    <maplayer type="vector">
      <id>{lid}</id>
      <datasource>../data/{berkas}</datasource>
      <keywordList>
        <value/>
      </keywordList>
      <layername>{nama}</layername>
      <description/>
      <abstract/>
{SRS}
      <resourceMetadata/>
      <provider encoding="UTF-8">ogr</provider>
      <vectorjoins/>
      <vectorDiagrams/>
      <expressionfields/>
      <fieldConfiguration>
{blok_field(fields)}
      </fieldConfiguration>
      <aliases/>
      <defaults/>
      <constraints/>
      <constraintExpressions/>
      <attributeactions/>
      <attributetableconfig actionWidgetStyle="dropDown" sortExpression="" sortOrder="0">
        <columns/>
      </attributetableconfig>
      <geometryOptions removeDuplicateNodes="0" geometryPrecision="0" checkValidity="0">
        <activeChecks/>
        <checkConfiguration/>
      </geometryOptions>
      <legend type="default-vector"/>
      <referencedLayers/>
      <fieldAliases/>
      <indexes/>
      <previewExpression>"{preview}"</previewExpression>
      <extent>
        <xmin>{xmin:.6f}</xmin>
        <ymin>{ymin:.6f}</ymin>
        <xmax>{xmax:.6f}</xmax>
        <ymax>{ymax:.6f}</ymax>
      </extent>
      {renderer(jenis)}
      <blendMode>0</blendMode>
      <featureBlendMode>0</featureBlendMode>
      <layerOpacity>1</layerOpacity>
      <singleValueData/>
      <temporal/>
    </maplayer>
"""


def entri_tree(lid, nama, berkas):
    return (f'    <layer-tree-layer id="{lid}" name="{nama}" '
            f'source="../data/{berkas}" providerKey="ogr" expanded="1" '
            f'checked="Qt::Checked">\n'
            f'      <customproperties/>\n'
            f'    </layer-tree-layer>\n')


def main():
    teks = open(QGS, encoding="utf-8").read()

    # --- 1. kategori baru pada renderer Fasilitas Air ---------------------
    blok_fas = re.search(r'<maplayer type="vector">.*?</maplayer>', teks, re.S).group(0)
    if 'value="storage_tank"' not in blok_fas:
        kat_baru = (
            '      <category symbol="7" value="storage_tank" label="Tangki penyimpanan air (storage_tank)" render="true"/>\n'
            '      <category symbol="8" value="water_utility" label="Kantor utilitas air (water_utility)" render="true"/>\n'
            '      <category symbol="9" value="natural_water" label="Badan air alami (natural_water)" render="true"/>\n')
        penanda_kat = '      <category symbol="6" value=""'
        assert penanda_kat in blok_fas
        blok_fas = blok_fas.replace(penanda_kat, kat_baru + penanda_kat, 1)
        # simbol baru: kloning simbol 0, ganti nama + warna
        sim0 = re.search(r'<symbol name="0" type="marker".*?</symbol>',
                         blok_fas, re.S).group(0)
        sim_baru = ""
        for nama_sim, warna in (("7", "141,110,82,255"), ("8", "230,126,34,255"),
                                ("9", "41,128,185,255")):
            s = sim0.replace('<symbol name="0"', f'<symbol name="{nama_sim}"', 1)
            s = re.sub(r'(<Option name="color" value=")[^"]+(")',
                       rf'\g<1>{warna}\g<2>', s, count=1)
            sim_baru += s + "\n"
        i = blok_fas.index("    </symbols>")
        blok_fas = blok_fas[:i] + sim_baru + blok_fas[i:]
        teks = teks.replace(re.search(r'<maplayer type="vector">.*?</maplayer>',
                                      teks, re.S).group(0), blok_fas, 1)
        print("[QGIS] 3 kategori baru ditambahkan ke renderer Fasilitas Air.")
    else:
        print("[QGIS] kategori baru sudah ada; lewati.")

    # --- 2. maplayer baru --------------------------------------------------
    blok_baru, entri_atas, entri_tengah = "", "", ""
    for kunci, lid, nama, berkas, jenis in LAYER_BARU:
        if lid in teks:
            print(f"[QGIS] layer {kunci} sudah ada; lewati.")
            continue
        extent, fields = extent_dan_field(berkas)
        blok_baru += blok_maplayer(lid, nama, berkas, jenis, extent, fields)
        if kunci == "titik_validasi":
            entri_atas += entri_tree(lid, nama, berkas)
        else:
            entri_tengah += entri_tree(lid, nama, berkas)
        print(f"[QGIS] layer baru: {nama} ({len(fields)} field)")
    if blok_baru:
        penanda = '    <maplayer type="raster">'
        assert penanda in teks
        teks = teks.replace(penanda, blok_baru + penanda, 1)

    # --- 3. layer-tree ------------------------------------------------------
    if entri_atas:
        penanda = '    <layer-tree-layer id="fasilitas_air_'
        i = teks.index(penanda)
        teks = teks[:i] + entri_atas + teks[i:]
    if entri_tengah:
        penanda = '    <layer-tree-layer id="openstreetmap_'
        i = teks.index(penanda)
        # urutan entri_tengah mengikuti LAYER_BARU: sungai, tutupan, kecamatan,
        # batas — balik agar tampil dari atas: batas di bawah kecamatan dst.
        baris = entri_tengah.splitlines(keepends=True)
        # entri_tengah tersusun per layer 3 baris; susun ulang: sungai, tutupan,
        # kecamatan, batas sudah sesuai urutan sisip (atas->bawah sebelum OSM)
        teks = teks[:i] + entri_tengah + teks[i:]

    open(QGS, "w", encoding="utf-8").write(teks)

    # --- 4. qgz + validasi ---------------------------------------------------
    with zipfile.ZipFile(QGZ, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(QGS, arcname="tirta.qgs")
    akar = ET.parse(QGS).getroot()
    layers = akar.findall(".//projectlayers/maplayer")
    nama_layers = [ml.findtext("layername") for ml in layers]
    print(f"[QGIS] validasi parse XML OK; root <{akar.tag}>; "
          f"{len(layers)} maplayer:")
    for n in nama_layers:
        print(f"    - {n}")
    with zipfile.ZipFile(QGZ) as z:
        print(f"[QGIS] tirta.qgz berisi: {z.namelist()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
