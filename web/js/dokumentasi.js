/* TIRTA — halaman Data & Dokumentasi (mandiri, tidak memakai app.js).
   Katalog dirender dari ../data/register_data.csv, tabel pergeseran dari
   ../data/fasilitas_id74.geojson — semua angka berasal dari data runtime. */
(function () {
  "use strict";

  var URL_REGISTER = "../data/register_data.csv";
  var URL_ID74 = "../data/fasilitas_id74.geojson";

  function el(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function fmtAngka(v, des) {
    if (v == null || isNaN(v)) return "&mdash;";
    return Number(v).toLocaleString("id-ID", {
      minimumFractionDigits: des || 0,
      maximumFractionDigits: des == null ? 3 : des
    });
  }

  /* ---------- Katalog dataset dari register_data.csv ----------
     Register memakai pemisah "|" (kolom catatan mengandung koma).
     Parser sederhana ini juga menghormati tanda kutip ganda. */
  function parseCSV(teks, pemisah) {
    var baris = [];
    var sel = [], cur = "", dalamKutip = false;
    var s = String(teks).replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    for (var i = 0; i < s.length; i++) {
      var c = s[i];
      if (dalamKutip) {
        if (c === '"') {
          if (s[i + 1] === '"') { cur += '"'; i++; }
          else dalamKutip = false;
        } else cur += c;
      } else if (c === '"') {
        dalamKutip = true;
      } else if (c === pemisah) {
        sel.push(cur); cur = "";
      } else if (c === "\n") {
        sel.push(cur); cur = "";
        baris.push(sel); sel = [];
      } else cur += c;
    }
    if (cur !== "" || sel.length) { sel.push(cur); baris.push(sel); }
    return baris.filter(function (b) {
      return b.length > 1 || (b.length === 1 && b[0].trim() !== "");
    });
  }

  function renderKatalog(teks) {
    var wadah = el("katalog-isi");
    var pemisah = teks.indexOf("|") >= 0 ? "|" : ",";
    var baris = parseCSV(teks, pemisah);
    if (baris.length < 2) {
      wadah.innerHTML = '<p class="belum-tersedia">Register data kosong atau tidak terbaca.</p>';
      return;
    }
    var kepala = baris[0];
    var html = '<div class="tabel-scroll"><table class="tabel-umum"><tr>';
    kepala.forEach(function (k) { html += "<th>" + esc(k) + "</th>"; });
    html += "</tr>";
    for (var i = 1; i < baris.length; i++) {
      html += "<tr>";
      kepala.forEach(function (_, j) {
        html += "<td>" + esc(baris[i][j] || "") + "</td>";
      });
      html += "</tr>";
    }
    html += "</table></div>";
    html += '<p class="petunjuk">' + fmtAngka(baris.length - 1, 0) +
      " dataset terdaftar pada register data proyek.</p>";
    wadah.innerHTML = html;
  }

  fetch(URL_REGISTER).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.text();
  }).then(renderKatalog).catch(function () {
    el("katalog-isi").innerHTML =
      '<p class="belum-tersedia">Katalog dataset belum tersedia (berkas data/register_data.csv tidak dapat dimuat).</p>';
  });

  /* ---------- Unduh: sembunyikan tautan yang berkasnya tidak ada ---------- */
  function cekUnduhan() {
    var item = document.querySelectorAll("#daftar-unduhan [data-unduh]");
    var terlihat = 0, selesai = 0;
    if (!item.length) return;
    item.forEach(function (li) {
      var url = li.getAttribute("data-unduh");
      function putuskan(ok) {
        selesai++;
        if (ok) { terlihat++; li.hidden = false; }
        else li.hidden = true;
        if (selesai === item.length) {
          var kosong = el("unduhan-kosong");
          if (kosong) kosong.hidden = terlihat > 0;
        }
      }
      fetch(url, { method: "HEAD" }).then(function (r) {
        if (r.ok) putuskan(true);
        else {
          fetch(url, { method: "GET" }).then(function (r2) {
            putuskan(r2.ok);
          }).catch(function () { putuskan(false); });
        }
      }).catch(function () {
        fetch(url, { method: "GET" }).then(function (r2) {
          putuskan(r2.ok);
        }).catch(function () { putuskan(false); });
      });
    });
  }
  cekUnduhan();

  /* ---------- Tabel pergeseran datum per fasilitas ---------- */
  function renderGeser(data) {
    var wadah = el("tabel-geser");
    var fitur = (data && data.features || []).slice();
    if (!fitur.length) {
      wadah.innerHTML = '<p class="belum-tersedia">Layer ID74 belum tersedia.</p>';
      return;
    }
    fitur.sort(function (a, b) {
      return (Number(b.properties.geser_2d_m) || 0) - (Number(a.properties.geser_2d_m) || 0);
    });
    var html = '<div class="tabel-scroll"><table class="tabel-umum"><tr>' +
      "<th>Fasilitas</th><th>Kategori</th>" +
      '<th class="angka">Geser E (m)</th><th class="angka">Geser N (m)</th>' +
      '<th class="angka">Geser 2D (m)</th></tr>';
    fitur.forEach(function (f) {
      var p = f.properties || {};
      var nama = p.name && String(p.name).trim() ? p.name : (p.osm_id || "—");
      html += "<tr><td>" + esc(nama) + "</td><td>" + esc(p.kategori || "—") +
        '</td><td class="angka">' + fmtAngka(p.geser_e_m, 3) +
        '</td><td class="angka">' + fmtAngka(p.geser_n_m, 3) +
        '</td><td class="angka">' + fmtAngka(p.geser_2d_m, 3) + "</td></tr>";
    });
    html += "</table></div>";
    html += '<p class="petunjuk">' + fmtAngka(fitur.length, 0) +
      " fasilitas, dihitung dari layer ID74 hasil transformasi balik Helmert EPSG:1833.</p>";
    wadah.innerHTML = html;
  }

  fetch(URL_ID74).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(renderGeser).catch(function () {
    el("tabel-geser").innerHTML =
      '<p class="belum-tersedia">Tabel pergeseran belum tersedia (berkas data/fasilitas_id74.geojson tidak dapat dimuat).</p>';
  });

  /* ---------- Tabel Atribut Fasilitas (klik baris -> fokus peta) ---------- */
  var fiturAtribut = [];
  function renderAtribut() {
    var wadah = el("tabel-atribut");
    var info = el("atribut-info");
    var inp = el("filter-atribut");
    if (!wadah) return;
    var q = inp ? inp.value.trim().toLowerCase() : "";
    var saring = fiturAtribut.filter(function (f) {
      if (!q) return true;
      var p = f.properties || {};
      var teks = [p.name, p.kategori, p.osm_id, p.kecamatan].join(" ").toLowerCase();
      return teks.indexOf(q) !== -1;
    });
    if (info) {
      info.textContent = "Menampilkan " + fmtAngka(saring.length, 0) + " dari " +
        fmtAngka(fiturAtribut.length, 0) + " fasilitas.";
    }
    if (!saring.length) {
      wadah.innerHTML = '<p class="belum-tersedia">Tidak ada fasilitas yang cocok dengan saringan.</p>';
      return;
    }
    var html = '<table class="tabel-umum tabel-atribut"><thead><tr>' +
      '<th>Nama / osm_id</th><th>Kategori</th><th class="angka">Lintang</th>' +
      '<th class="angka">Bujur</th><th class="angka">Elevasi (m dpl)</th>' +
      '</tr></thead><tbody>';
    saring.slice(0, 150).forEach(function (f) {
      var p = f.properties || {};
      var c = (f.geometry || {}).coordinates || [];
      var nama = p.name && String(p.name).trim() ? p.name : (p.osm_id || "—");
      var elev = typeof p.elevasi_mdpl === "number" ? fmtAngka(p.elevasi_mdpl, 0) : "—";
      html += '<tr class="klik-baris" data-fokus="' + esc(p.osm_id || "") + '">' +
        "<td>" + esc(nama) + "</td><td>" + esc(p.kategori || "—") +
        '</td><td class="angka">' + fmtAngka(c[1], 5) +
        '</td><td class="angka">' + fmtAngka(c[0], 5) +
        '</td><td class="angka">' + elev + "</td></tr>";
    });
    html += "</tbody></table>";
    if (saring.length > 150) {
      html += '<p class="petunjuk">Menampilkan 150 baris pertama; gunakan kotak saring untuk mempersempit.</p>';
    }
    wadah.innerHTML = html;
    wadah.querySelectorAll("tr.klik-baris").forEach(function (tr) {
      tr.addEventListener("click", function () {
        var id = tr.getAttribute("data-fokus");
        if (id) window.location.href = "index.html?fokus=" + encodeURIComponent(id);
      });
    });
  }

  fetch("../data/fasilitas_air.geojson").then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function (gj) {
    fiturAtribut = (gj && gj.features) || [];
    renderAtribut();
    var inp = el("filter-atribut");
    if (inp) inp.addEventListener("input", renderAtribut);
  }).catch(function () {
    if (el("tabel-atribut")) {
      el("tabel-atribut").innerHTML =
        '<p class="belum-tersedia">Tabel atribut belum tersedia (berkas data/fasilitas_air.geojson tidak dapat dimuat).</p>';
    }
    if (el("atribut-info")) el("atribut-info").textContent = "";
  });
})();
