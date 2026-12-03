/* TIRTA — WebGIS SDG 6 Kota Medan
   Seluruh angka yang tampil (jumlah fasilitas, statistik per kategori,
   metrik kualitas, chip ringkasan, tabel geser datum, grafik) DIHITUNG
   dari berkas data saat runtime. Tidak ada angka hasil hardcoded. */
"use strict";

/* ---------- Metadata kategori (label & warna penanda) ---------- */
var KATEGORI = {
  water_works:       { label: "Instalasi Pengolahan Air (IPA)", singkat: "IPA",        warna: "#38bdf8" },
  water_tower:       { label: "Menara Air",                     singkat: "Menara Air", warna: "#818cf8" },
  reservoir_covered: { label: "Reservoir Tertutup",             singkat: "Reservoir",  warna: "#34d399" },
  pumping_station:   { label: "Stasiun Pompa",                  singkat: "Pompa",      warna: "#fbbf24" },
  water_well:        { label: "Sumur Air",                      singkat: "Sumur",      warna: "#f472b6" },
  drinking_water:    { label: "Air Minum Publik",               singkat: "Air Minum",  warna: "#a3e635" }
};
var WARNA_LAIN = "#e2e8f0";

function labelKategori(k) {
  return KATEGORI[k] ? KATEGORI[k].label : (k || "Tanpa kategori");
}
function singkatKategori(k) {
  return KATEGORI[k] ? KATEGORI[k].singkat : (k || "Lainnya");
}
function warnaKategori(k) {
  return KATEGORI[k] ? KATEGORI[k].warna : WARNA_LAIN;
}
function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
function fmt(x, des) {
  return (typeof x === "number" && isFinite(x)) ? x.toFixed(des) : "-";
}

/* Pesan kegagalan memuat data: konkret bila halaman dibuka via file://
   (browser memblokir fetch berkas lokal), generik untuk sebab lain. */
function pesanDataGagal(namaBerkas) {
  if (window.location && window.location.protocol === "file:") {
    return "Data belum dapat dimuat karena halaman dibuka sebagai berkas lokal (file://), " +
      "sehingga browser memblokir pemuatan " + namaBerkas + ". " +
      "Jalankan MULAI.bat di folder proyek, atau buka halaman ini lewat server lokal " +
      "(\"python -m http.server 8000\" lalu akses http://localhost:8000/web/) atau lewat GitHub Pages.";
  }
  return "Data belum tersedia (" + namaBerkas + " tidak dapat dimuat).";
}

/* ---------- Peta & basemap ---------- */
var map = L.map("map").setView([3.5952, 98.6722], 12); // tampilan awal: Kota Medan

var esriStreet = L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", {
  maxZoom: 19,
  attribution: "Tiles &copy; Esri"
});
var esri = L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
  maxZoom: 19,
  attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics"
});
var osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: "&copy; <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors"
});
var carto = L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
  maxZoom: 20,
  subdomains: "abcd",
  attribution: "&copy; <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors &copy; <a href='https://carto.com/attributions'>CARTO</a>"
});
esriStreet.addTo(map); // Esri World Street Map = basemap bawaan (tanpa API key, andal)

var layerFasilitas = L.layerGroup().addTo(map);
var layerJalur = L.layerGroup().addTo(map);
var layerBatas = L.layerGroup().addTo(map);
var layerSungai = L.layerGroup().addTo(map);
var layerKecamatan = L.layerGroup();
var layerTutupan = L.layerGroup();
var layerValidasi = L.layerGroup();
var layerUkur = L.layerGroup().addTo(map);
var layerLokasi = L.layerGroup().addTo(map);

L.control.layers(
  {
    "Esri World Street Map": esriStreet,
    "Esri World Imagery (satelit)": esri,
    "OpenStreetMap": osm,
    "CARTO Voyager": carto
  },
  {
    "Fasilitas Air Bersih": layerFasilitas,
    "Jalur Pemodelan (OSRM)": layerJalur,
    "Batas Kota Medan": layerBatas,
    "Sungai": layerSungai,
    "Kecamatan": layerKecamatan,
    "Tutupan Lahan": layerTutupan,
    "Titik Validasi Klasifikasi": layerValidasi
  },
  { collapsed: false }
).addTo(map);
L.control.scale({ imperial: false }).addTo(map);

/* ---------- Keadaan data ---------- */
var semuaFitur = [];        // fitur fasilitas apa adanya dari GeoJSON
var penanda = {};           // osm_id -> marker Leaflet
var penandaWgs = {};        // osm_id -> L.latLng posisi WGS 84 (acuan)
var dataId74 = {};          // osm_id -> {lon, lat, geser_e_m, geser_n_m, geser_2d_m}
var fiturId74 = [];         // fitur ID74 mentah (untuk tabel geser datum)
var nilaiSliderDatum = 100; // 0 = ID74 murni, 100 = WGS 84 murni
var kategoriAktif = {};     // kategori -> true/false (filter)
var hitungKategori = {};    // kategori -> jumlah (untuk grafik batang)
var dataProfil = null;      // isi profil_elevasi.json
var dataKualitas = null;    // isi hasil_kualitas.json
var totalJalurKm = null;    // total jarak rute dari jalur_pemodelan.geojson
var elevMin = null, elevMax = null; // rentang elevasi fasilitas (m dpl)
var geserRata = null;       // rata-rata geser_2d_m dari layer ID74
var layerTermuat = 0;       // jumlah layer data yang berhasil termuat (untuk chip header)

var elStatus = document.getElementById("status-data");
var elFilter = document.getElementById("filter-kategori");
var elStatistik = document.getElementById("statistik");
var elDaftar = document.getElementById("daftar-fasilitas");
var elHasilCari = document.getElementById("hasil-cari");
var elCari = document.getElementById("cari");

function setStatus(teks, gagal) {
  elStatus.textContent = teks;
  elStatus.classList.toggle("gagal", !!gagal);
}

/* ---------- Chip statistik di header ---------- */
function perbaruiChips() {
  var cFas = document.getElementById("chip-fasilitas");
  var cJalur = document.getElementById("chip-jalur");
  var cElev = document.getElementById("chip-elevasi");
  var cGeser = document.getElementById("chip-geser");
  var cLayer = document.getElementById("chip-layer");
  if (cLayer) cLayer.textContent = layerTermuat ? String(layerTermuat) : "—";
  if (cFas) cFas.textContent = semuaFitur.length ? String(semuaFitur.length) : "—";
  if (cJalur) cJalur.textContent = (totalJalurKm !== null) ? fmt(totalJalurKm, 1) : "—";
  if (cElev) cElev.textContent = (elevMin !== null && elevMax !== null)
    ? (fmt(elevMin, 0) + " – " + fmt(elevMax, 0)) : "—";
  if (cGeser) cGeser.textContent = (geserRata !== null) ? fmt(geserRata, 2) : "—";
  // Tab Masalah: satu-satunya angka pada tab itu, dihitung runtime dari layer ID74
  var mGeser = document.getElementById("masalah-geser");
  var mGeserKet = document.getElementById("masalah-geser-ket");
  if (mGeser) {
    mGeser.textContent = (geserRata !== null)
      ? (fmt(geserRata, 2) + " m per titik") : "—";
    if (mGeserKet) mGeserKet.textContent = (geserRata !== null)
      ? "(rata-rata geser_2d_m dari data fasilitas_id74 yang termuat di aplikasi ini)"
      : "(dihitung dari data fasilitas_id74 saat termuat)";
  }
}

/* Catat satu layer data yang berhasil termuat, lalu segarkan chip header
   dan baris status (hitungan fasilitas + layer, dari data yang termuat). */
function catatLayer() {
  layerTermuat++;
  perbaruiChips();
  if (semuaFitur.length) {
    setStatus("Data fasilitas termuat: " + semuaFitur.length +
      " titik dari OpenStreetMap • " + layerTermuat + " layer data termuat.");
  }
}

/* ---------- Render fasilitas ---------- */
function modeDatumTeks() {
  if (nilaiSliderDatum <= 0) return "ID74 (arsip)";
  if (nilaiSliderDatum >= 100) return "WGS 84 (terkoreksi)";
  return "Transisi ID74 &rarr; WGS 84 (" + nilaiSliderDatum + "%)";
}

function buatPopup(p, latlng) {
  var nama = p.name ? esc(p.name) : "<em>(tanpa nama di OSM)</em>";
  var tautan = p.osm_id
    ? " &middot; <a href='https://www.openstreetmap.org/" + esc(p.osm_id) +
      "' target='_blank' rel='noopener'>lihat di OSM</a>" : "";
  var isi = "<span class='pop-nama'>" + nama + "</span><br>" +
    "<span class='pop-kat'>" + esc(labelKategori(p.kategori)) + "</span><br>" +
    "OSM ID: " + esc(p.osm_id || "-") + tautan + "<br>" +
    "Koordinat: " + latlng.lat.toFixed(6) + ", " + latlng.lng.toFixed(6);
  var d = dataId74[p.osm_id];
  if (d) {
    isi += "<br>Datum tampilan: " + modeDatumTeks();
    if (nilaiSliderDatum < 100) {
      // Mode ID74/transisi aktif: tampilkan besar pergeseran datum titik ini
      isi += "<br>Pergeseran datum titik ini: " + d.geser_2d_m + " m" +
        " (E " + d.geser_e_m + " m, N " + d.geser_n_m + " m)";
    }
  }
  if (p.elevasi_mdpl != null) {
    isi += "<br>Elevasi (Copernicus DEM): " + esc(p.elevasi_mdpl) + " m dpl";
  }
  return isi;
}

function cocokFilter(p) {
  if (kategoriAktif[p.kategori] === false) return false;
  var q = elCari.value.trim().toLowerCase();
  if (q && (p.name || "").toLowerCase().indexOf(q) === -1) return false;
  return true;
}

function gambarUlang() {
  layerFasilitas.clearLayers();
  elDaftar.innerHTML = "";
  var tampil = 0;

  semuaFitur.forEach(function (f) {
    var p = f.properties || {};
    if (!cocokFilter(p)) return;
    tampil++;
    var m = penanda[p.osm_id];
    if (m) layerFasilitas.addLayer(m);

    var li = document.createElement("li");
    var subKat = esc(labelKategori(p.kategori));
    if (typeof p.elevasi_mdpl === "number") subKat += " · " + fmt(p.elevasi_mdpl, 0) + " m dpl";
    li.innerHTML = "<div class='fac-row'>" +
      "<span class='fac-dot' style='background:" + warnaKategori(p.kategori) + "'></span>" +
      "<div class='fac-body'><span class='nama'>" + esc(p.name || "(tanpa nama di OSM)") + "</span>" +
      "<span class='kat'>" + subKat + "</span></div></div>";
    li.addEventListener("click", function () {
      if (m) {
        map.setView(m.getLatLng(), Math.max(map.getZoom(), 16));
        m.openPopup();
      }
    });
    elDaftar.appendChild(li);
  });

  elHasilCari.textContent = semuaFitur.length
    ? ("Menampilkan " + tampil + " dari " + semuaFitur.length + " fasilitas.")
    : "";
  if (semuaFitur.length && !tampil) {
    elDaftar.innerHTML = "<li class='petunjuk'>Tidak ada fasilitas yang cocok dengan pencarian/filter.</li>";
  }
}

function bangunFilterDanStatistik() {
  // Hitung per kategori dari data yang benar-benar dimuat
  hitungKategori = {};
  semuaFitur.forEach(function (f) {
    var k = (f.properties || {}).kategori || "";
    hitungKategori[k] = (hitungKategori[k] || 0) + 1;
    if (kategoriAktif[k] === undefined) kategoriAktif[k] = true;
  });
  var hitung = hitungKategori;

  elFilter.innerHTML = "";
  Object.keys(hitung).sort().forEach(function (k) {
    var lab = document.createElement("label");
    var cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = kategoriAktif[k] !== false;
    cb.addEventListener("change", function () {
      kategoriAktif[k] = cb.checked;
      gambarUlang();
    });
    var titik = document.createElement("span");
    titik.className = "titik";
    titik.style.cssText = "width:11px;height:11px;border-radius:50%;flex:none;" +
      "border:2px solid #e0f2fe;background:" + warnaKategori(k);
    var nama = document.createElement("span");
    nama.textContent = labelKategori(k);
    var jml = document.createElement("span");
    jml.className = "jumlah";
    jml.textContent = hitung[k];
    lab.appendChild(cb); lab.appendChild(titik); lab.appendChild(nama); lab.appendChild(jml);
    elFilter.appendChild(lab);
  });

  var baris = Object.keys(hitung).sort().map(function (k) {
    return "<tr><td>" + esc(labelKategori(k)) + "</td><td>" + hitung[k] + "</td></tr>";
  }).join("");
  if (elStatistik) {
    elStatistik.innerHTML =
      "<table>" + baris + "</table>" +
      "<p class='stat-total'>Total fasilitas termuat: " + semuaFitur.length + "</p>" +
      "<p class='petunjuk'>Dihitung langsung dari data/fasilitas_air.geojson (OpenStreetMap).</p>";
  }
}

function muatFasilitas() {
  fetch("../data/fasilitas_air.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      semuaFitur = (gj && gj.features) || [];
      var batas = [];
      var eMin = null, eMax = null;
      semuaFitur.forEach(function (f) {
        var p = f.properties || {};
        if (typeof p.elevasi_mdpl === "number") {
          if (eMin === null || p.elevasi_mdpl < eMin) eMin = p.elevasi_mdpl;
          if (eMax === null || p.elevasi_mdpl > eMax) eMax = p.elevasi_mdpl;
        }
        if (!f.geometry || f.geometry.type !== "Point") return;
        var c = f.geometry.coordinates;
        var ll = L.latLng(c[1], c[0]);
        var m = L.circleMarker(ll, {
          radius: 7, weight: 2, color: "#e0f2fe",
          fillColor: warnaKategori(p.kategori), fillOpacity: 0.9
        }).bindPopup(buatPopup(p, ll));
        // Segarkan isi popup saat dibuka agar posisi & mode datumnya mutakhir
        (function (marker, props) {
          marker.on("popupopen", function () {
            marker.setPopupContent(buatPopup(props, marker.getLatLng()));
          });
        })(m, p);
        penanda[p.osm_id] = m;
        penandaWgs[p.osm_id] = ll;
        batas.push(ll);
      });
      elevMin = eMin; elevMax = eMax;
      bangunFilterDanStatistik();
      gambarUlang();
      gambarGrafikKategori();
      perbaruiChips();
      if (batas.length) map.fitBounds(L.latLngBounds(batas).pad(0.08));
      try {
        var fokusId = new URLSearchParams(window.location.search).get("fokus");
        if (fokusId && penanda[fokusId]) {
          var mf = penanda[fokusId];
          map.setView(mf.getLatLng(), Math.max(map.getZoom(), 16));
          mf.openPopup();
        }
      } catch (errFokus) {}
      setStatus("Data fasilitas termuat: " + semuaFitur.length +
        " titik dari OpenStreetMap.");
      catatLayer();
    })
    .catch(function (e) {
      setStatus(pesanDataGagal("data/fasilitas_air.geojson") +
        " Jalankan scripts/ambil_data.py untuk menariknya dari OpenStreetMap.", true);
      elFilter.innerHTML = "<p class='petunjuk'>Data fasilitas belum tersedia.</p>";
      if (elStatistik) elStatistik.innerHTML = "<p class='petunjuk'>Data fasilitas belum tersedia.</p>";
      elDaftar.innerHTML = "<li class='petunjuk'>Data fasilitas belum tersedia.</li>";
      var gi = document.getElementById("grafik-kategori-info");
      if (gi) gi.textContent = "Data fasilitas belum tersedia — grafik belum dapat digambar.";
    });
}

/* ---------- Jalur pemodelan (opsional, bila berkasnya ada) ---------- */
function muatJalur() {
  fetch("../data/jalur_pemodelan.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      var total = 0, ada = false;
      ((gj && gj.features) || []).forEach(function (f) {
        var jk = (f.properties || {}).jarak_km;
        if (typeof jk === "number") { total += jk; ada = true; }
      });
      if (ada) { totalJalurKm = total; perbaruiChips(); }
      L.geoJSON(gj, {
        style: { color: "#22d3ee", weight: 4, opacity: 0.85 },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var isi = "<span class='pop-nama'>Jalur Pemodelan</span><br>" +
            "<span class='pop-kat'>" + esc(p.dari || "?") + " &rarr; " + esc(p.ke || "?") + "</span><br>";
          if (p.jarak_km != null) isi += "Jarak rute (OSRM): " + esc(p.jarak_km) + " km<br>";
          isi += esc(p.jenis || "jalur pemodelan — bukan data resmi PDAM");
          layer.bindPopup(isi);
        }
      }).addTo(layerJalur);
    })
    .catch(function () {
      /* Berkas jalur memang opsional (hanya dibuat bila ada >= 2 fasilitas
         utama bernama). Kegagalan memuatnya bukan galat aplikasi. */
    });
}

/* ---------- Layer pendukung (semua opsional: gagal-anggun) ---------- */
function namaDari(p, kandidat) {
  for (var i = 0; i < kandidat.length; i++) {
    if (p && p[kandidat[i]]) return String(p[kandidat[i]]);
  }
  return null;
}

function muatBatas() {
  fetch("../data/batas_kota.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      L.geoJSON(gj, {
        style: { color: "#f59e0b", weight: 2.5, opacity: 0.95, fill: false },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var nm = namaDari(p, ["name", "nama", "NAMOBJ", "wilayah"]);
          layer.bindPopup("<span class='pop-nama'>Batas " +
            esc(nm || "Kota Medan") + "</span><br><span class='pop-kat'>Batas wilayah administrasi</span>");
        }
      }).addTo(layerBatas);
    })
    .catch(function () { /* layer opsional */ });
}

function muatSungai() {
  fetch("../data/sungai.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      L.geoJSON(gj, {
        style: { color: "#0284c7", weight: 2.5, opacity: 0.85 },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var nm = namaDari(p, ["name", "nama", "NAMOBJ", "nama_sungai"]);
          layer.bindPopup("<span class='pop-nama'>" + esc(nm || "Sungai (tanpa nama di OSM)") +
            "</span><br><span class='pop-kat'>Sungai — OpenStreetMap</span>");
        }
      }).addTo(layerSungai);
    })
    .catch(function () { /* layer opsional */ });
}

function muatKecamatan() {
  fetch("../data/kecamatan.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      L.geoJSON(gj, {
        style: { color: "#7c3aed", weight: 1, opacity: 0.7, fillColor: "#a78bfa", fillOpacity: 0.06 },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var nm = namaDari(p, ["name", "nama", "kecamatan", "KECAMATAN", "WADMKC", "NAMOBJ"]);
          if (nm) {
            layer.bindTooltip(esc(nm), {
              permanent: true, direction: "center", className: "label-kecamatan"
            });
            layer.bindPopup("<span class='pop-nama'>Kecamatan " + esc(nm) + "</span>");
          }
        }
      }).addTo(layerKecamatan);
    })
    .catch(function () { /* layer opsional */ });
}

function warnaTutupan(kelas) {
  var k = String(kelas || "").toLowerCase();
  if (k.indexOf("vegetasi") !== -1 || k.indexOf("hutan") !== -1 || k.indexOf("hijau") !== -1) return "#22c55e";
  if (k.indexOf("terbangun") !== -1 || k.indexOf("bangun") !== -1 ||
      k.indexOf("permukiman") !== -1 || k.indexOf("pemukiman") !== -1) return "#f87171";
  if (k.indexOf("air") !== -1 || k.indexOf("terbuka") !== -1) return "#38bdf8";
  return "#facc15";
}

function muatTutupan() {
  fetch("../data/tutupan_lahan.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      L.geoJSON(gj, {
        style: function (f) {
          var k3 = (f.properties || {}).kelas3;
          return { color: warnaTutupan(k3), weight: 1, opacity: 0.8, fillColor: warnaTutupan(k3), fillOpacity: 0.4 };
        },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var isi = "<span class='pop-nama'>Tutupan Lahan</span><br>" +
            "<span class='pop-kat'>Kelas: " + esc(p.kelas3 || "(tidak diketahui)") + "</span>";
          if (p.sumber) isi += "<br>Sumber poligon: " + esc(p.sumber);
          layer.bindPopup(isi);
        }
      }).addTo(layerTutupan);
    })
    .catch(function () { /* layer opsional */ });
}

function muatValidasi() {
  fetch("../data/titik_validasi.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      catatLayer();
      L.geoJSON(gj, {
        pointToLayer: function (f, latlng) {
          var p = f.properties || {};
          var cocok = (p.label_referensi != null) && (p.label_prediksi === p.label_referensi);
          var warna = (p.label_referensi == null) ? "#94a3b8" : (cocok ? "#22c55e" : "#ef4444");
          return L.circleMarker(latlng, {
            radius: 4.5, weight: 1.5, color: "#0f172a", fillColor: warna, fillOpacity: 0.95
          });
        },
        onEachFeature: function (f, layer) {
          var p = f.properties || {};
          var cocok = (p.label_referensi != null) && (p.label_prediksi === p.label_referensi);
          var isi = "<span class='pop-nama'>Titik Validasi" +
            (p.id != null ? " #" + esc(p.id) : "") + "</span><br>" +
            "Prediksi (OSM): <strong>" + esc(p.label_prediksi || "-") + "</strong><br>" +
            "Referensi (WorldCover): <strong>" + esc(p.label_referensi || "-") + "</strong><br>" +
            "Kelas WorldCover: " + esc(p.kelas_worldcover || "-") +
            (p.kode_worldcover != null ? " (kode " + esc(p.kode_worldcover) + ")" : "") + "<br>" +
            "Hasil: " + (p.label_referensi == null ? "belum ada referensi" : (cocok ? "cocok" : "tidak cocok"));
          layer.bindPopup(isi);
        }
      }).addTo(layerValidasi);
    })
    .catch(function () { /* layer opsional */ });
}

/* ---------- Grafik canvas (digambar sendiri, tanpa library) ---------- */
function siapkanCanvas(cv, tinggiCss) {
  var lebar = cv.clientWidth || (cv.parentElement ? cv.parentElement.clientWidth : 0) || 300;
  var dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(lebar * dpr);
  cv.height = Math.round(tinggiCss * dpr);
  cv.style.height = tinggiCss + "px";
  var ctx = cv.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx: ctx, lebar: lebar, tinggi: tinggiCss };
}

function gambarGrafikKategori() {
  var cv = document.getElementById("grafik-kategori");
  var info = document.getElementById("grafik-kategori-info");
  if (!cv || !semuaFitur.length) return;
  var kunci = Object.keys(hitungKategori).sort(function (a, b) {
    return hitungKategori[b] - hitungKategori[a];
  });
  if (!kunci.length) return;
  var tinggi = kunci.length * 30 + 14;
  var s = siapkanCanvas(cv, tinggi);
  var ctx = s.ctx;
  var lebarLabel = 86, lebarAngka = 30;
  var lebarBarMaks = Math.max(40, s.lebar - lebarLabel - lebarAngka - 8);
  var maks = 0;
  kunci.forEach(function (k) { if (hitungKategori[k] > maks) maks = hitungKategori[k]; });
  ctx.font = "11px 'Segoe UI', system-ui, sans-serif";
  kunci.forEach(function (k, i) {
    var y = 8 + i * 30;
    ctx.fillStyle = "#0f2536";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText(singkatKategori(k), 0, y + 9, lebarLabel - 4);
    var w = Math.max(3, (hitungKategori[k] / maks) * lebarBarMaks);
    ctx.fillStyle = warnaKategori(k);
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(lebarLabel, y, w, 17, 4); else ctx.rect(lebarLabel, y, w, 17);
    ctx.fill();
    ctx.fillStyle = "#0f2536";
    ctx.fillText(String(hitungKategori[k]), lebarLabel + w + 6, y + 9);
  });
  if (info) info.textContent = "Jumlah fasilitas per kategori, dihitung dari data yang termuat (" +
    semuaFitur.length + " fasilitas).";
}

function gambarProfil() {
  var cv = document.getElementById("grafik-profil");
  var info = document.getElementById("profil-info");
  if (!cv || !dataProfil) return;
  var sampel = (dataProfil.sampel || []).filter(function (t) {
    return typeof t.jarak_km === "number" && typeof t.elevasi_mdpl === "number";
  });
  if (sampel.length < 2) {
    if (info) info.textContent = "Profil elevasi belum tersedia (sampel rute tidak cukup).";
    return;
  }
  var s = siapkanCanvas(cv, 180);
  var ctx = s.ctx;
  var padKiri = 36, padKanan = 10, padAtas = 12, padBawah = 20;
  var wPlot = s.lebar - padKiri - padKanan;
  var hPlot = s.tinggi - padAtas - padBawah;

  var xMaks = 0, eMin = Infinity, eMax = -Infinity, iMin = 0, iMax = 0;
  sampel.forEach(function (t, i) {
    if (t.jarak_km > xMaks) xMaks = t.jarak_km;
    if (t.elevasi_mdpl < eMin) { eMin = t.elevasi_mdpl; iMin = i; }
    if (t.elevasi_mdpl > eMax) { eMax = t.elevasi_mdpl; iMax = i; }
  });
  var rentang = (eMax - eMin) || 1;
  var yMin = eMin - rentang * 0.15, yMax = eMax + rentang * 0.15;
  function X(j) { return padKiri + (xMaks ? (j / xMaks) * wPlot : 0); }
  function Y(e) { return padAtas + (1 - (e - yMin) / (yMax - yMin)) * hPlot; }

  // Garis kisi + label sumbu Y
  ctx.font = "10px 'Segoe UI', system-ui, sans-serif";
  ctx.textBaseline = "middle";
  for (var g = 0; g <= 3; g++) {
    var ev = yMin + (yMax - yMin) * g / 3;
    var yy = Y(ev);
    ctx.strokeStyle = "rgba(15, 37, 54, 0.1)";
    ctx.beginPath(); ctx.moveTo(padKiri, yy); ctx.lineTo(padKiri + wPlot, yy); ctx.stroke();
    ctx.fillStyle = "#5b7183";
    ctx.textAlign = "right";
    ctx.fillText(String(Math.round(ev)), padKiri - 4, yy);
  }
  // Label sumbu X (0, tengah, akhir)
  ctx.textAlign = "center";
  ctx.fillStyle = "#5b7183";
  ctx.fillText("0", X(0), padAtas + hPlot + 10);
  ctx.fillText(fmt(xMaks / 2, 1), X(xMaks / 2), padAtas + hPlot + 10);
  ctx.fillText(fmt(xMaks, 1) + " km", X(xMaks), padAtas + hPlot + 10);

  // Isi di bawah kurva + garis profil
  ctx.beginPath();
  sampel.forEach(function (t, i) {
    var x = X(t.jarak_km), y = Y(t.elevasi_mdpl);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = "#0369a1";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.lineTo(X(sampel[sampel.length - 1].jarak_km), padAtas + hPlot);
  ctx.lineTo(X(sampel[0].jarak_km), padAtas + hPlot);
  ctx.closePath();
  ctx.fillStyle = "rgba(3, 105, 161, 0.14)";
  ctx.fill();

  // Titik ekstrem + labelnya (dari data)
  function titikEkstrem(t, warna, teks) {
    var x = X(t.jarak_km), y = Y(t.elevasi_mdpl);
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = warna;
    ctx.fill();
    ctx.fillStyle = "#0f2536";
    ctx.textAlign = (x > padKiri + wPlot - 70) ? "right" : "left";
    ctx.fillText(teks, x + (ctx.textAlign === "right" ? -6 : 6), y - 8);
  }
  titikEkstrem(sampel[iMax], "#fbbf24", "Maks " + fmt(eMax, 0) + " m");
  titikEkstrem(sampel[iMin], "#34d399", "Min " + fmt(eMin, 0) + " m");

  if (info) {
    info.textContent =
      "Rute: " + (dataProfil.dari || "?") + " → " + (dataProfil.ke || "?") +
      " • Panjang rute: " + fmt(dataProfil.panjang_rute_km, 2) + " km" +
      " • Elevasi terendah " + fmt(eMin, 0) + " m dpl, tertinggi " + fmt(eMax, 0) + " m dpl" +
      " (" + sampel.length + " titik sampel)" +
      (dataProfil.sumber_elevasi ? " • Sumber: " + dataProfil.sumber_elevasi : "") + ".";
  }
}

function muatProfil() {
  var info = document.getElementById("profil-info");
  fetch("../data/profil_elevasi.json")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (data) {
      dataProfil = data;
      gambarProfil();
    })
    .catch(function () {
      if (info) info.textContent = pesanDataGagal("data/profil_elevasi.json");
    });
}

/* ---------- Alat ukur jarak & lokasi saya ---------- */
var modeUkur = false;
var titikUkur = [];
var elInfoUkur = document.getElementById("info-ukur");
var elBtnUkur = document.getElementById("btn-ukur");

function haversineM(a, b) {
  var R = 6371000, rad = Math.PI / 180;
  var dLat = (b.lat - a.lat) * rad, dLng = (b.lng - a.lng) * rad;
  var s = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(a.lat * rad) * Math.cos(b.lat * rad) *
    Math.sin(dLng / 2) * Math.sin(dLng / 2);
  return 2 * R * Math.asin(Math.sqrt(s));
}

function totalUkurM() {
  var total = 0;
  for (var i = 1; i < titikUkur.length; i++) total += haversineM(titikUkur[i - 1], titikUkur[i]);
  return total;
}

function segarkanUkur() {
  layerUkur.clearLayers();
  if (titikUkur.length > 1) {
    L.polyline(titikUkur, { color: "#f59e0b", weight: 3, dashArray: "6 4" }).addTo(layerUkur);
  }
  titikUkur.forEach(function (ll) {
    L.circleMarker(ll, { radius: 4, weight: 2, color: "#f59e0b", fillColor: "#fde68a", fillOpacity: 1 })
      .addTo(layerUkur);
  });
  if (elInfoUkur) {
    if (!titikUkur.length) {
      elInfoUkur.textContent = modeUkur
        ? "Mode ukur aktif — klik titik-titik di peta."
        : "Aktifkan \"Ukur Jarak\", lalu klik titik-titik di peta untuk mengukur. Klik dua kali atau tekan tombolnya lagi untuk selesai.";
    } else {
      elInfoUkur.textContent = "Titik ukur: " + titikUkur.length +
        " • Total jarak: " + fmt(totalUkurM() / 1000, 3) + " km" +
        (modeUkur ? " — klik untuk menambah titik, klik dua kali untuk selesai." : " (pengukuran selesai).");
    }
  }
}

var elBtnEksplorasi = document.getElementById("btn-eksplorasi");
function aturModeUkur(aktif) {
  modeUkur = aktif;
  if (elBtnUkur) {
    elBtnUkur.textContent = aktif ? "Selesai Mengukur" : "Ukur Jarak";
    elBtnUkur.classList.toggle("aktif", aktif);
  }
  if (elBtnEksplorasi) {
    elBtnEksplorasi.classList.toggle("aktif", !aktif);
  }
  if (aktif) map.doubleClickZoom.disable(); else map.doubleClickZoom.enable();
  segarkanUkur();
}

if (elBtnEksplorasi) {
  elBtnEksplorasi.addEventListener("click", function () { aturModeUkur(false); });
}
if (elBtnUkur) {
  elBtnUkur.addEventListener("click", function () { aturModeUkur(!modeUkur); });
}

/* ---------- Sinkronisasi Layer Tematik di Direktori ---------- */
var petaLayerKey = {
  fasilitas: layerFasilitas,
  jalur: layerJalur,
  batas: layerBatas,
  sungai: layerSungai,
  kecamatan: layerKecamatan,
  tutupan: layerTutupan,
  validasi: layerValidasi
};
document.querySelectorAll("#layer-tematik-list [data-layer-key]").forEach(function (cb) {
  var key = cb.getAttribute("data-layer-key");
  var grp = petaLayerKey[key];
  if (!grp) return;
  cb.checked = map.hasLayer(grp);
  cb.addEventListener("change", function () {
    if (cb.checked) map.addLayer(grp);
    else map.removeLayer(grp);
  });
});
map.on("overlayadd overlayremove", function () {
  document.querySelectorAll("#layer-tematik-list [data-layer-key]").forEach(function (cb) {
    var grp = petaLayerKey[cb.getAttribute("data-layer-key")];
    if (grp) cb.checked = map.hasLayer(grp);
  });
});
var elBtnHapusUkur = document.getElementById("btn-hapus-ukur");
if (elBtnHapusUkur) {
  elBtnHapusUkur.addEventListener("click", function () {
    titikUkur = [];
    segarkanUkur();
  });
}
map.on("click", function (e) {
  if (!modeUkur) return;
  titikUkur.push(e.latlng);
  segarkanUkur();
});
map.on("dblclick", function () {
  if (!modeUkur) return;
  // Klik kedua dari klik-ganda sempat menambah titik duplikat — buang satu.
  if (titikUkur.length > 1) titikUkur.pop();
  aturModeUkur(false);
});

var elBtnLokasi = document.getElementById("btn-lokasi");
if (elBtnLokasi) {
  elBtnLokasi.addEventListener("click", function () {
    setStatus("Mencari lokasi Anda…");
    map.locate({ setView: true, maxZoom: 16 });
  });
}
map.on("locationfound", function (e) {
  layerLokasi.clearLayers();
  L.circle(e.latlng, { radius: e.accuracy / 2, color: "#0284c7", weight: 1, fillOpacity: 0.12 })
    .addTo(layerLokasi);
  L.circleMarker(e.latlng, { radius: 6, weight: 2, color: "#ffffff", fillColor: "#0284c7", fillOpacity: 1 })
    .bindPopup("Lokasi Anda (±" + Math.round(e.accuracy) + " m)").addTo(layerLokasi).openPopup();
  setStatus("Lokasi Anda ditemukan.");
});
map.on("locationerror", function () {
  setStatus("Lokasi tidak dapat ditemukan (izin lokasi ditolak atau tidak tersedia).", true);
});

/* ---------- Evaluasi kualitas: muat hasil_kualitas.json ---------- */
function renderNilai(v) {
  if (v === null || v === undefined) return "-";
  if (typeof v === "number") return String(v);
  if (typeof v === "boolean") return v ? "ya" : "tidak";
  return esc(v);
}

function renderGrup(wadah, judul, nilai) {
  var h = document.createElement("p");
  h.className = "grup-judul";
  h.textContent = judul;
  wadah.appendChild(h);
  wadah.appendChild(renderIsi(nilai));
}

function renderIsi(nilai) {
  if (Array.isArray(nilai)) {
    if (nilai.length && typeof nilai[0] === "object" && nilai[0] !== null) {
      // Array objek (mis. PA/UA per kelas) -> tabel dengan gabungan kunci
      var kunci = [];
      nilai.forEach(function (o) {
        Object.keys(o).forEach(function (k) { if (kunci.indexOf(k) === -1) kunci.push(k); });
      });
      var t = document.createElement("table");
      var head = "<tr>" + kunci.map(function (k) { return "<th>" + esc(k) + "</th>"; }).join("") + "</tr>";
      var body = nilai.map(function (o) {
        return "<tr>" + kunci.map(function (k) {
          var v = o[k];
          return "<td>" + (v !== null && typeof v === "object" ? esc(JSON.stringify(v)) : renderNilai(v)) + "</td>";
        }).join("") + "</tr>";
      }).join("");
      t.innerHTML = head + body;
      return t;
    }
    var p = document.createElement("p");
    p.textContent = nilai.map(renderNilai).join(", ");
    return p;
  }
  if (nilai !== null && typeof nilai === "object") {
    var frag = document.createDocumentFragment();
    var tabel = document.createElement("table");
    var kompleks = [];
    Object.keys(nilai).forEach(function (k) {
      var v = nilai[k];
      if (v !== null && typeof v === "object") { kompleks.push([k, v]); return; }
      var tr = document.createElement("tr");
      tr.innerHTML = "<td>" + esc(k) + "</td><td>" + renderNilai(v) + "</td>";
      tabel.appendChild(tr);
    });
    if (tabel.rows.length) frag.appendChild(tabel);
    kompleks.forEach(function (pas) { renderGrup(frag, pas[0], pas[1]); });
    var pembungkus = document.createElement("div");
    pembungkus.appendChild(frag);
    return pembungkus;
  }
  var teks = document.createElement("p");
  teks.textContent = renderNilai(nilai);
  return teks;
}

function muatKualitas() {
  var wadah = document.getElementById("kualitas-isi");
  fetch("../data/hasil_kualitas.json")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (data) {
      dataKualitas = data;
      wadah.innerHTML = "";
      var ket = document.createElement("p");
      ket.className = "petunjuk";
      ket.textContent = "Angka di bawah dimuat apa adanya dari data/hasil_kualitas.json.";
      wadah.appendChild(ket);
      wadah.appendChild(renderIsi(data));
    })
    .catch(function () {
      wadah.innerHTML = "<p class='belum-tersedia'>Hasil uji kualitas sedang dihitung " +
        "dari data uji independen &mdash; belum tersedia.</p>";
    });
}

/* ---------- Slider geser datum ID74 -> WGS 84 + tabel geser ---------- */
var elSliderDatum = document.getElementById("slider-datum");
var elInfoDatum = document.getElementById("info-datum");
var elModeDatum = document.getElementById("mode-datum");
var elTabelDatum = document.getElementById("tabel-datum");

function posisiTampil(osmId) {
  var llW = penandaWgs[osmId];
  var d = dataId74[osmId];
  if (!llW || !d) return llW;
  var t = nilaiSliderDatum / 100;
  return L.latLng(
    d.lat + t * (llW.lat - d.lat),
    d.lon + t * (llW.lng - d.lon)
  );
}

function terapkanSliderDatum() {
  Object.keys(penanda).forEach(function (id) {
    var ll = posisiTampil(id);
    if (ll) penanda[id].setLatLng(ll);
  });
  if (elModeDatum) {
    elModeDatum.textContent = Object.keys(dataId74).length
      ? "Mode tampilan peta: " + modeDatumTeks().replace(/&rarr;/g, "→")
      : "";
  }
}

if (elSliderDatum) {
  elSliderDatum.addEventListener("input", function () {
    nilaiSliderDatum = Number(elSliderDatum.value);
    terapkanSliderDatum();
  });
}

function bangunTabelDatum() {
  if (!elTabelDatum || !fiturId74.length) return;
  var barisData = fiturId74.map(function (f) {
    var p = f.properties || {};
    return {
      nama: p.name || "(tanpa nama di OSM)",
      osm_id: p.osm_id || "-",
      e: p.geser_e_m, n: p.geser_n_m, d2: p.geser_2d_m
    };
  }).sort(function (a, b) {
    return (typeof b.d2 === "number" ? b.d2 : -Infinity) - (typeof a.d2 === "number" ? a.d2 : -Infinity);
  });
  var html = "<table><tr><th>Fasilitas</th><th>Geser E (m)</th><th>Geser N (m)</th><th>Geser 2D (m)</th></tr>";
  barisData.forEach(function (r) {
    html += "<tr><td>" + esc(r.nama) + "<br><span class='petunjuk'>" + esc(r.osm_id) + "</span></td>" +
      "<td>" + fmt(r.e, 2) + "</td><td>" + fmt(r.n, 2) + "</td><td>" + fmt(r.d2, 3) + "</td></tr>";
  });
  html += "</table><p class='petunjuk'>Diurutkan dari pergeseran 2D terbesar. " +
    "Nilai dihitung oleh scripts/transformasi_id74.py (invers Helmert BIG EPSG:1833).</p>";
  elTabelDatum.innerHTML = html;
}

function muatId74() {
  if (!elSliderDatum) return;
  fetch("../data/fasilitas_id74.geojson")
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (gj) {
      var fitur = (gj && gj.features) || [];
      fiturId74 = fitur;
      catatLayer();
      var jumlahGeser = 0, totalGeser = 0;
      fitur.forEach(function (f) {
        var p = f.properties || {};
        var c = (f.geometry || {}).coordinates || [];
        if (!p.osm_id || c.length < 2) return;
        dataId74[p.osm_id] = {
          lon: c[0], lat: c[1],
          geser_e_m: p.geser_e_m, geser_n_m: p.geser_n_m, geser_2d_m: p.geser_2d_m
        };
        if (typeof p.geser_2d_m === "number") { totalGeser += p.geser_2d_m; jumlahGeser++; }
      });
      if (!Object.keys(dataId74).length) throw new Error("layer ID74 kosong");
      geserRata = jumlahGeser ? (totalGeser / jumlahGeser) : null;
      perbaruiChips();
      bangunTabelDatum();
      // Aktifkan slider; mulai dari posisi WGS 84 (100) agar tampilan awal
      // sama dengan data utama, pengguna menggeser ke 0 untuk melihat ID74.
      elSliderDatum.disabled = false;
      elSliderDatum.value = "100";
      nilaiSliderDatum = 100;
      terapkanSliderDatum();
      if (elInfoDatum) {
        elInfoDatum.classList.remove("belum-tersedia");
        elInfoDatum.classList.add("petunjuk");
        elInfoDatum.innerHTML =
          "Layer ID74 termuat untuk " + Object.keys(dataId74).length + " fasilitas" +
          " (hasil <code>scripts/transformasi_id74.py</code>, invers Helmert BIG EPSG:1833)." +
          (geserRata !== null
            ? "<br>Rata-rata pergeseran datum, dihitung dari data: <strong>" +
              geserRata.toFixed(2) + " m</strong> per titik."
            : "") +
          "<br>Geser slider: 0 = posisi arsip ID74, 100 = posisi WGS 84 terkoreksi.";
      }
    })
    .catch(function () {
      /* Layer ID74 belum tersedia: slider tetap nonaktif seperti semula. */
      if (elTabelDatum) {
        elTabelDatum.innerHTML = "<p class='petunjuk'>Layer ID74 belum tersedia — tabel pergeseran belum dapat ditampilkan.</p>";
      }
    });
}

/* ---------- Tab sidebar ---------- */
document.querySelectorAll(".tab-btn").forEach(function (btn) {
  btn.addEventListener("click", function () {
    document.querySelectorAll(".tab-btn").forEach(function (b) { b.classList.remove("active"); });
    document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.remove("active"); });
    btn.classList.add("active");
    document.getElementById(btn.getAttribute("data-tab")).classList.add("active");
    // Kanvas di tab Data digambar ulang setelah panel terlihat (lebar valid)
    if (btn.getAttribute("data-tab") === "tab-data") {
      gambarGrafikKategori();
      gambarProfil();
    }
  });
});

elCari.addEventListener("input", gambarUlang);

/* Gambar ulang grafik saat lebar jendela berubah */
var jedaResize = null;
window.addEventListener("resize", function () {
  if (jedaResize) clearTimeout(jedaResize);
  jedaResize = setTimeout(function () {
    gambarGrafikKategori();
    gambarProfil();
  }, 200);
});

/* ---------- Mulai ---------- */
perbaruiChips();
muatFasilitas();
muatJalur();
muatBatas();
muatSungai();
muatKecamatan();
muatTutupan();
muatValidasi();
muatProfil();
muatKualitas();
muatId74();
