/* TIRTA — halaman Evaluasi Kualitas (mandiri, tidak memakai app.js).
   Panel hasil membaca ../data/hasil_kualitas.json; Lab Kualitas menghitung
   langsung dari berkas data yang dipilih. Tidak ada angka hasil yang
   ditulis tangan di berkas ini — semua berasal dari data saat runtime. */
(function () {
  "use strict";

  var URL_KUALITAS = "../data/hasil_kualitas.json";
  var BBOX = { latMin: 3.30, latMax: 3.85, lonMin: 98.40, lonMax: 99.00 };

  /* ---------- util ---------- */
  function el(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function fmtAngka(v, des) {
    if (v == null || isNaN(v)) return "&mdash;";
    var n = Number(v);
    var s = n.toLocaleString("id-ID", {
      minimumFractionDigits: des || 0,
      maximumFractionDigits: des == null ? 3 : des
    });
    return s;
  }
  function fmtPersen(v) { return fmtAngka(v, 2) + "%"; }
  function lencana(ok) {
    if (ok === true) return '<span class="lencana lulus">LULUS</span>';
    if (ok === false) return '<span class="lencana gagal">TIDAK LULUS</span>';
    return '<span class="lencana netral">—</span>';
  }
  function baris(label, nilai) {
    return '<div class="metrik-baris"><span class="m-label">' + esc(label) +
      '</span><span class="m-nilai">' + nilai + "</span></div>";
  }
  function kartu(judul, badge, isi, catatan) {
    return '<div class="kartu-metrik"><h3>' + esc(judul) +
      (badge ? " " + badge : "") + "</h3>" + isi +
      (catatan ? '<p class="metrik-catatan">' + esc(catatan) + "</p>" : "") +
      "</div>";
  }
  function ambilJSON(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }

  /* ---------- panel hasil dari hasil_kualitas.json ---------- */
  function renderHasil(d) {
    /* meta */
    var meta = [];
    if (d.proyek) meta.push(esc(d.proyek));
    if (d.tahap) meta.push(esc(d.tahap));
    if (d.dihitung_oleh) meta.push(esc(d.dihitung_oleh));
    el("ev-meta").innerHTML = meta.join(" &middot; ");

    var amb = d.ambang_materi || {};
    var kel = d.kelengkapan || {};
    var top = d.konsistensi_topologi || {};
    var kla = d.klasifikasi || {};

    /* gerbang */
    var gerbang = "";
    gerbang += baris("Overall Accuracy klasifikasi ≥ " + fmtAngka(amb.overall_accuracy_persen, 0) + "%",
      fmtPersen(kla.overall_accuracy_persen) + " " + lencana(kla.lulus_ambang_oa));
    gerbang += baris("Cohen's Kappa ≥ " + fmtAngka(amb.cohen_kappa, 2),
      fmtAngka(kla.cohen_kappa, 2) + " " + lencana(kla.lulus_ambang_kappa));
    gerbang += baris("Kelengkapan properti wajib ≥ " + fmtAngka(amb.kelengkapan_persen, 0) + "%",
      fmtPersen(kel.persen_properti_wajib_terisi) + " " + lencana(kel.lulus_ambang));
    gerbang += baris("Error topologi = " + fmtAngka(amb.error_topologi, 0),
      fmtAngka(top.error_topologi, 0) + " error " + lencana(top.lulus_ambang));
    el("ev-gerbang").innerHTML = '<div class="kartu">' + gerbang + "</div>";

    /* kartu per bagian */
    var html = "";

    if (kel.status) {
      var isiKel = "";
      isiKel += baris("Total fitur", fmtAngka(kel.total_fitur, 0));
      isiKel += baris("Properti wajib terisi", fmtPersen(kel.persen_properti_wajib_terisi));
      isiKel += baris("Atribut name terisi", fmtPersen(kel.persen_name_terisi) +
        " (" + fmtAngka(kel.fitur_dengan_name_terisi, 0) + " fitur)");
      if (kel.jumlah_per_kategori) {
        Object.keys(kel.jumlah_per_kategori).forEach(function (k) {
          isiKel += baris("Kategori " + k, fmtAngka(kel.jumlah_per_kategori[k], 0));
        });
      }
      html += kartu("Kelengkapan", lencana(kel.lulus_ambang), isiKel, kel.catatan);
    }

    var keu = d.keunikan || {};
    if (keu.status) {
      var isiKeu = "";
      isiKeu += baris("Total fitur", fmtAngka(keu.total_fitur, 0));
      isiKeu += baris("osm_id unik", fmtAngka(keu.osm_id_unik, 0));
      isiKeu += baris("osm_id duplikat", fmtAngka(keu.osm_id_duplikat, 0));
      html += kartu("Keunikan", lencana(keu.lulus), isiKeu, keu.catatan);
    }

    if (top.status) {
      var isiTop = "";
      isiTop += baris("Segmen rute diperiksa", fmtAngka(top.segmen_rute_dicek, 0));
      isiTop += baris("Segmen rute rusak", fmtAngka(top.segmen_rute_rusak, 0));
      isiTop += baris("Titik di luar bbox kajian", fmtAngka(top.jumlah_titik_di_luar_bbox, 0));
      isiTop += baris("Error topologi", fmtAngka(top.error_topologi, 0));
      html += kartu("Konsistensi & Topologi", lencana(top.lulus_ambang), isiTop, top.catatan);
    }

    var uji = d.uji_posisi || {};
    if (uji.status) {
      var isiUji = "";
      isiUji += baris("Jenis uji", esc(uji.jenis || "—"));
      isiUji += baris("Jumlah titik", fmtAngka(uji.jumlah_titik, 0));
      isiUji += baris("Geser datum 2D rata-rata", fmtAngka(uji.geser_datum_2d_mean_m, 3) + " m");
      isiUji += baris("Geser datum 2D min – maks",
        fmtAngka(uji.geser_datum_2d_min_m, 3) + " – " + fmtAngka(uji.geser_datum_2d_max_m, 3) + " m");
      isiUji += baris("Residu round-trip maks", fmtAngka(uji.residu_roundtrip_maks_m, 6) + " m");
      isiUji += baris("Akurasi posisi independen (RMSE/CE90)", esc(uji.akurasi_posisi_independen || "—"));
      html += kartu("Uji Posisi & Datum", "", isiUji, uji.catatan);
    }

    var ver = d.konsistensi_vertikal || {};
    if (ver.status) {
      var isiVer = "";
      isiVer += baris("Titik terbanding", fmtAngka(ver.jumlah_titik_terbanding, 0));
      isiVer += baris("Mean selisih", fmtAngka(ver.mean_selisih_m, 3) + " m");
      isiVer += baris("RMSE selisih", fmtAngka(ver.rmse_selisih_m, 3) + " m");
      isiVer += baris("Selisih maks absolut", fmtAngka(ver.selisih_maks_abs_m, 1) + " m");
      isiVer += baris("Sumber pembanding", esc(ver.sumber_pembanding || "—"));
      html += kartu("Konsistensi Vertikal Antar-DEM", "", isiVer, ver.label);
    }

    if (kla.status) {
      var isiKla = "";
      isiKla += baris("Titik uji dihasilkan", fmtAngka(kla.titik_dihasilkan, 0));
      isiKla += baris("Titik terbaca referensinya", fmtAngka(kla.titik_terbaca_referensinya, 0));
      isiKla += baris("Overall Accuracy", fmtPersen(kla.overall_accuracy_persen) + " " + lencana(kla.lulus_ambang_oa));
      isiKla += baris("Cohen's Kappa", fmtAngka(kla.cohen_kappa, 2) + " " + lencana(kla.lulus_ambang_kappa));
      html += kartu("Klasifikasi Tutupan Lahan",
        lencana(kla.lulus_ambang_oa === true && kla.lulus_ambang_kappa === true),
        isiKla, kla.catatan);
    }

    el("ev-kartu").innerHTML = html ||
      '<p class="belum-tersedia">Hasil uji kualitas belum tersedia.</p>';

    renderKpi(d);
    renderPosisiStats(d.uji_posisi || {});
    renderMatriks(kla);
    renderBarPAUA(kla);
    renderAudit(d.audit_7_dimensi || {});
  }

  function renderKpi(d) {
    var kla = d.klasifikasi || {};
    var kel = d.kelengkapan || {};
    var ver = d.konsistensi_vertikal || {};
    var aud = d.audit_7_dimensi || {};

    if (el("kpi-kla-val")) {
      el("kpi-kla-val").textContent = kla.cohen_kappa != null
        ? ("κ " + fmtAngka(kla.cohen_kappa, 2)) : "—";
      el("kpi-kla-sub").innerHTML = "<span>OA " + fmtPersen(kla.overall_accuracy_persen) + "</span>" +
        lencana(kla.lulus_ambang_oa === true && kla.lulus_ambang_kappa === true);
    }
    if (el("kpi-kel-val")) {
      el("kpi-kel-val").textContent = kel.persen_properti_wajib_terisi != null
        ? fmtPersen(kel.persen_properti_wajib_terisi) : "—";
      el("kpi-kel-sub").innerHTML = "<span>" + fmtAngka(kel.total_fitur, 0) + " fitur</span>" +
        lencana(kel.lulus_ambang);
    }
    if (el("kpi-ver-val")) {
      el("kpi-ver-val").textContent = ver.rmse_selisih_m != null
        ? (fmtAngka(ver.rmse_selisih_m, 3) + " m") : "—";
      el("kpi-ver-sub").innerHTML = "<span>RMSE Copernicus vs SRTM90</span>" +
        '<span class="lencana netral">' + fmtAngka(ver.jumlah_titik_terbanding, 0) + " titik</span>";
    }
    if (el("kpi-aud-val")) {
      el("kpi-aud-val").textContent = aud.skor_total != null
        ? (fmtAngka(aud.skor_total, 2) + "/100") : "—";
      el("kpi-aud-sub").innerHTML = "<span>" + esc((aud.kategori || "Audit").split("—")[0].trim()) + "</span>" +
        '<span class="lencana lulus">Terhitung</span>';
    }
  }

  function renderPosisiStats(uji) {
    var wadah = el("ev-posisi-stats");
    if (!wadah) return;
    if (!uji || !uji.status) {
      wadah.innerHTML = "";
      return;
    }
    wadah.innerHTML =
      '<div class="mini-stat"><span class="ms-lbl">Geser datum rata-rata</span><span class="ms-val">' +
      fmtAngka(uji.geser_datum_2d_mean_m, 3) + ' m</span></div>' +
      '<div class="mini-stat"><span class="ms-lbl">Rentang geser 2D</span><span class="ms-val">' +
      fmtAngka(uji.geser_datum_2d_min_m, 2) + '–' + fmtAngka(uji.geser_datum_2d_max_m, 2) + ' m</span></div>' +
      '<div class="mini-stat"><span class="ms-lbl">Residu round-trip maks</span><span class="ms-val">' +
      fmtAngka(uji.residu_roundtrip_maks_m, 6) + ' m</span></div>';
  }

  function renderMatriks(kla) {
    var wadah = el("ev-matriks");
    var angka = el("ev-klasifikasi-angka");
    var m = kla && kla.matriks_konfusi && kla.matriks_konfusi.baris_prediksi_kolom_referensi;
    var kelas = (kla && kla.kelas) || [];
    if (!m || !kelas.length) {
      wadah.innerHTML = '<p class="belum-tersedia">Matriks konfusi belum tersedia.</p>';
      angka.innerHTML = "";
      return;
    }
    var html = '<div class="tabel-scroll"><table class="tabel-umum tabel-matriks">';
    html += "<tr><th>Prediksi \\ Referensi</th>";
    kelas.forEach(function (k) { html += "<th>" + esc(k) + "</th>"; });
    html += '<th class="angka">Total baris</th></tr>';
    var totalKolom = kelas.map(function () { return 0; });
    var totalSemua = 0;
    m.forEach(function (barisM, i) {
      var totalBaris = 0;
      html += "<tr><th>" + esc(kelas[i]) + "</th>";
      barisM.forEach(function (v, j) {
        totalBaris += v; totalKolom[j] += v; totalSemua += v;
        var cls = "sel" + (i === j ? " diag" : " non-diag salah") + (v === 0 ? " nol" : "");
        html += '<td class="' + cls + '">' + fmtAngka(v, 0) + "</td>";
      });
      html += '<td class="angka">' + fmtAngka(totalBaris, 0) + "</td></tr>";
    });
    html += "<tr><th>Total kolom</th>";
    totalKolom.forEach(function (v) { html += '<td class="angka">' + fmtAngka(v, 0) + "</td>"; });
    html += '<td class="angka">' + fmtAngka(totalSemua, 0) + "</td></tr></table></div>";
    wadah.innerHTML = html;

    var pa = kla.producer_accuracy || {};
    var ua = kla.user_accuracy || {};
    var tabel = '<table class="tabel-umum"><tr><th>Kelas</th>' +
      '<th class="angka">Producer&rsquo;s Accuracy</th>' +
      '<th class="angka">User&rsquo;s Accuracy</th></tr>';
    kelas.forEach(function (k) {
      tabel += "<tr><td>" + esc(k) + '</td><td class="angka">' +
        fmtAngka(pa[k] != null ? pa[k] * 100 : null, 1) + '%</td><td class="angka">' +
        fmtAngka(ua[k] != null ? ua[k] * 100 : null, 1) + "%</td></tr>";
    });
    tabel += "</table>";
    if (kla.interpretasi_kappa) {
      tabel += '<p class="petunjuk">Skala Cohen&rsquo;s Kappa &mdash; ' + esc(kla.interpretasi_kappa) + "</p>";
    }
    angka.innerHTML = tabel;
  }

  function renderBarPAUA(kla) {
    var cv = el("ev-bar-paua");
    if (!cv || !kla || !kla.kelas || !kla.kelas.length) return;
    var dpr = window.devicePixelRatio || 1;
    var lebar = cv.clientWidth || 420;
    var tinggi = 210;
    cv.width = Math.round(lebar * dpr);
    cv.height = Math.round(tinggi * dpr);
    cv.style.height = tinggi + "px";
    var ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, lebar, tinggi);

    var kelas = kla.kelas;
    var pa = kla.producer_accuracy || {};
    var ua = kla.user_accuracy || {};
    var padL = 38, padR = 16, padT = 26, padB = 34;
    var wP = lebar - padL - padR, hP = tinggi - padT - padB;

    ctx.font = "11px 'Segoe UI', system-ui, sans-serif";
    // Legenda atas
    ctx.fillStyle = "#0369a1"; ctx.fillRect(padL, 6, 12, 10);
    ctx.fillStyle = "#0f2536"; ctx.textAlign = "left"; ctx.fillText("Producer's (PA)", padL + 16, 15);
    ctx.fillStyle = "#0f766e"; ctx.fillRect(padL + 125, 6, 12, 10);
    ctx.fillStyle = "#0f2536"; ctx.fillText("User's (UA)", padL + 141, 15);

    // Kisi Y
    for (var g = 0; g <= 4; g++) {
      var val = g * 25;
      var y = padT + hP - (val / 100) * hP;
      ctx.strokeStyle = "rgba(15, 37, 54, 0.08)";
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(padL + wP, y); ctx.stroke();
      ctx.fillStyle = "#5b7183"; ctx.textAlign = "right";
      ctx.fillText(val + "%", padL - 6, y + 3);
    }

    var groupW = wP / kelas.length;
    var barW = Math.min(34, groupW * 0.28);
    kelas.forEach(function (k, idx) {
      var cx = padL + groupW * idx + groupW / 2;
      var vPA = (pa[k] != null ? pa[k] * 100 : 0);
      var vUA = (ua[k] != null ? ua[k] * 100 : 0);
      var hPA = (vPA / 100) * hP, hUA = (vUA / 100) * hP;

      ctx.fillStyle = "#0369a1";
      ctx.fillRect(cx - barW - 3, padT + hP - hPA, barW, hPA);
      ctx.fillStyle = "#0f766e";
      ctx.fillRect(cx + 3, padT + hP - hUA, barW, hUA);

      ctx.fillStyle = "#0f2536"; ctx.textAlign = "center"; ctx.font = "10px monospace";
      ctx.fillText(Math.round(vPA) + "%", cx - barW / 2 - 3, padT + hP - hPA - 4);
      ctx.fillText(Math.round(vUA) + "%", cx + barW / 2 + 3, padT + hP - hUA - 4);

      ctx.font = "11px 'Segoe UI', system-ui, sans-serif";
      ctx.fillStyle = "#5b7183";
      ctx.fillText(k.length > 14 ? k.slice(0, 13) + "…" : k, cx, padT + hP + 18);
    });
  }

  function renderAudit(audit) {
    var wadah = el("ev-audit");
    var dim = audit.dimensi || {};
    var nama = Object.keys(dim);
    if (!nama.length) {
      wadah.innerHTML = '<p class="belum-tersedia">Audit 7 dimensi belum tersedia.</p>';
      return;
    }
    var html = "";
    nama.forEach(function (k) {
      var skor = Number(dim[k].skor);
      var lebar = isNaN(skor) ? 0 : Math.max(0, Math.min(100, skor));
      html += '<div class="audit-baris"><span class="audit-nama">' + esc(k.replace(/_/g, " ")) +
        '</span><div class="audit-track"><div class="audit-fill' + (lebar < 85 ? " rendah" : "") +
        '" style="width:' + lebar + '%"></div></div>' +
        '<span class="audit-skor">' + fmtAngka(skor, 1) + "</span></div>";
    });
    html += '<div class="audit-total"><div><span class="petunjuk">Skor total audit</span><br><strong>' +
      fmtAngka(audit.skor_total, 2) + ' / 100</strong></div>' +
      (audit.kategori ? '<span class="lencana lulus">' + esc(audit.kategori.split("—")[0].trim()) + "</span>" : "") +
      "</div>";
    if (audit.rentang_kategori) html += '<p class="petunjuk">' + esc(audit.rentang_kategori) + "</p>";
    wadah.innerHTML = html;
  }

  function muatSebaranDatum() {
    var cv = el("ev-scatter-datum");
    var info = el("ev-scatter-info");
    var tab = el("ev-posisi-tabel");
    if (!cv || !tab) return;
    ambilJSON("../data/fasilitas_id74.geojson").then(function (gj) {
      var fitur = (gj && gj.features) || [];
      var pts = fitur.map(function (f) { return f.properties || {}; })
        .filter(function (p) { return typeof p.geser_e_m === "number" && typeof p.geser_n_m === "number"; });
      if (!pts.length) {
        if (info) info.textContent = "Data pergeseran datum kosong.";
        return;
      }
      var dpr = window.devicePixelRatio || 1;
      var lebar = cv.clientWidth || 420;
      var tinggi = 210;
      cv.width = Math.round(lebar * dpr);
      cv.height = Math.round(tinggi * dpr);
      cv.style.height = tinggi + "px";
      var ctx = cv.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, lebar, tinggi);

      var eMin = Infinity, eMax = -Infinity, nMin = Infinity, nMax = -Infinity;
      pts.forEach(function (p) {
        if (p.geser_e_m < eMin) eMin = p.geser_e_m;
        if (p.geser_e_m > eMax) eMax = p.geser_e_m;
        if (p.geser_n_m < nMin) nMin = p.geser_n_m;
        if (p.geser_n_m > nMax) nMax = p.geser_n_m;
      });
      var padL = 46, padR = 16, padT = 16, padB = 28;
      var wP = lebar - padL - padR, hP = tinggi - padT - padB;
      var dE = (eMax - eMin) || 0.1, dN = (nMax - nMin) || 0.1;
      eMin -= dE * 0.15; eMax += dE * 0.15;
      nMin -= dN * 0.15; nMax += dN * 0.15;

      ctx.strokeStyle = "rgba(15, 37, 54, 0.1)";
      ctx.strokeRect(padL, padT, wP, hP);
      ctx.font = "10px monospace";
      ctx.fillStyle = "#5b7183";
      ctx.textAlign = "right";
      ctx.fillText(nMax.toFixed(2) + " m", padL - 4, padT + 8);
      ctx.fillText(nMin.toFixed(2) + " m", padL - 4, padT + hP);
      ctx.textAlign = "center";
      ctx.fillText("ΔE: " + eMin.toFixed(2) + " .. " + eMax.toFixed(2) + " m (n=" + pts.length + ")", padL + wP / 2, padT + hP + 16);

      ctx.fillStyle = "rgba(3, 105, 161, 0.65)";
      pts.forEach(function (p) {
        var x = padL + ((p.geser_e_m - eMin) / (eMax - eMin)) * wP;
        var y = padT + (1 - (p.geser_n_m - nMin) / (nMax - nMin)) * hP;
        ctx.beginPath();
        ctx.arc(x, y, 2.5, 0, Math.PI * 2);
        ctx.fill();
      });
      if (info) info.textContent = "Sebaran ΔE vs ΔN pada " + pts.length + " titik fasilitas (mengelompok rapat → bias sistematis datum).";

      var urut = pts.slice().sort(function (a, b) { return (b.geser_2d_m || 0) - (a.geser_2d_m || 0); }).slice(0, 12);
      var th = '<table class="tabel-umum"><thead><tr><th>Fasilitas / osm_id</th><th class="angka">&Delta;E (m)</th><th class="angka">&Delta;N (m)</th><th class="angka">Geser 2D (m)</th></tr></thead><tbody>';
      urut.forEach(function (p) {
        th += "<tr><td>" + esc(p.name || p.osm_id || "—") + '</td><td class="angka">' +
          fmtAngka(p.geser_e_m, 3) + '</td><td class="angka">' +
          fmtAngka(p.geser_n_m, 3) + '</td><td class="angka">' +
          fmtAngka(p.geser_2d_m, 3) + "</td></tr>";
      });
      th += "</tbody></table>";
      tab.innerHTML = th;
    }).catch(function () {
      if (info) info.textContent = "Data fasilitas_id74.geojson belum dapat dimuat.";
      if (tab) tab.innerHTML = '<p class="belum-tersedia">Tabel titik uji datum belum tersedia.</p>';
    });
  }
  muatSebaranDatum();

  ambilJSON(URL_KUALITAS).then(renderHasil).catch(function () {
    el("ev-meta").textContent = "";
    el("ev-gerbang").innerHTML =
      '<p class="belum-tersedia">Hasil uji kualitas belum tersedia (berkas data/hasil_kualitas.json tidak dapat dimuat).</p>';
    el("ev-kartu").innerHTML =
      '<p class="belum-tersedia">Hasil uji kualitas belum tersedia.</p>';
  });

  /* ---------- Lab Kualitas ---------- */
  var DATASET = {
    fasilitas: {
      url: "../data/fasilitas_air.geojson",
      idField: "osm_id",
      wajib: ["osm_id", "kategori", "lon", "lat"]
    },
    jalur: {
      url: "../data/jalur_pemodelan.geojson",
      idField: null,
      wajib: ["jenis", "dari", "ke", "jarak_km"]
    },
    validasi: {
      url: "../data/titik_validasi.geojson",
      idField: "id",
      wajib: ["id", "label_prediksi", "label_referensi"]
    },
    tutupan: {
      url: "../data/tutupan_lahan.geojson",
      idField: "osm_id",
      wajib: ["osm_id", "kelas3"]
    }
  };
  var dataLab = null;
  var kunciLab = "fasilitas";

  function kumpulkanKoordinat(geom, hasil) {
    if (!geom) return;
    var c = geom.coordinates;
    if (geom.type === "Point") {
      if (Array.isArray(c)) hasil.push(c);
      return;
    }
    (function telusur(node) {
      if (!Array.isArray(node)) return;
      if (typeof node[0] === "number") { hasil.push(node); return; }
      node.forEach(telusur);
    })(c);
    if (geom.geometries) geom.geometries.forEach(function (g) { kumpulkanKoordinat(g, hasil); });
  }
  function koordinatSah(k) {
    return Array.isArray(k) && k.length >= 2 &&
      typeof k[0] === "number" && typeof k[1] === "number" &&
      isFinite(k[0]) && isFinite(k[1]);
  }
  function geometriRusak(geom) {
    if (!geom || !geom.type) return true;
    if (geom.type === "GeometryCollection") {
      return !geom.geometries || geom.geometries.some(geometriRusak);
    }
    var koords = [];
    kumpulkanKoordinat(geom, koords);
    if (!koords.length) return true;
    return koords.some(function (k) { return !koordinatSah(k); });
  }
  function terisi(v) { return v !== null && v !== undefined && v !== ""; }
  function perwakilanKoordinat(f) {
    var koords = [];
    kumpulkanKoordinat(f.geometry, koords);
    var p = f.properties || {};
    if (typeof p.lon === "number" && typeof p.lat === "number") koords.push([p.lon, p.lat]);
    return koords;
  }

  function renderEksplorasi() {
    var wadah = el("lab-eksplorasi");
    if (!dataLab) {
      wadah.innerHTML = '<p class="belum-tersedia">Dataset belum tersedia.</p>';
      return;
    }
    var fitur = dataLab.features || [];
    var tipe = {};
    var atribut = {};
    fitur.forEach(function (f) {
      var t = (f.geometry && f.geometry.type) || "(tanpa geometri)";
      tipe[t] = (tipe[t] || 0) + 1;
      var p = f.properties || {};
      Object.keys(p).forEach(function (k) {
        if (!atribut[k]) atribut[k] = 0;
        if (terisi(p[k])) atribut[k]++;
      });
    });
    var html = "";
    html += baris("Jumlah fitur", fmtAngka(fitur.length, 0));
    Object.keys(tipe).forEach(function (t) {
      html += baris("Geometri " + t, fmtAngka(tipe[t], 0));
    });
    if (kunciLab === "validasi") {
      var cocok = 0, adaRef = 0;
      fitur.forEach(function (f) {
        var p = f.properties || {};
        if (terisi(p.label_referensi)) {
          adaRef++;
          if (p.label_prediksi === p.label_referensi) cocok++;
        }
      });
      html += baris("Prediksi cocok dengan referensi", fmtAngka(cocok, 0) + " dari " + fmtAngka(adaRef, 0) + " titik berlabel");
    }
    html += '<table class="tabel-umum"><tr><th>Atribut</th>' +
      '<th class="angka">Terisi</th><th class="angka">Kelengkapan</th></tr>';
    Object.keys(atribut).sort().forEach(function (k) {
      var persen = fitur.length ? (atribut[k] / fitur.length) * 100 : 0;
      html += "<tr><td>" + esc(k) + '</td><td class="angka">' +
        fmtAngka(atribut[k], 0) + " / " + fmtAngka(fitur.length, 0) +
        '</td><td class="angka">' + fmtPersen(persen) + "</td></tr>";
    });
    html += "</table>";
    wadah.innerHTML = html;
  }

  function jalankanUji() {
    var wadah = el("lab-hasil-uji");
    if (!dataLab) {
      wadah.innerHTML = '<p class="belum-tersedia">Dataset belum tersedia — uji tidak dapat dijalankan.</p>';
      return;
    }
    var cfg = DATASET[kunciLab];
    var fitur = dataLab.features || [];
    var hasil = [];

    /* 1) duplikat ID */
    if (cfg.idField) {
      var hitung = {}, dup = 0;
      fitur.forEach(function (f) {
        var v = (f.properties || {})[cfg.idField];
        if (!terisi(v)) return;
        if (hitung[v]) dup++;
        hitung[v] = true;
      });
      hasil.push({ uji: "Duplikat " + cfg.idField, temuan: dup, lulus: dup === 0 });
    } else {
      hasil.push({ uji: "Duplikat ID", temuan: null, lulus: null,
        ket: "tidak berlaku — dataset tidak memiliki field ID" });
    }

    /* 2) atribut wajib kosong */
    var kosong = 0;
    fitur.forEach(function (f) {
      var p = f.properties || {};
      if (cfg.wajib.some(function (k) { return !terisi(p[k]); })) kosong++;
    });
    hasil.push({ uji: "Atribut wajib kosong (" + cfg.wajib.join(", ") + ")",
      temuan: kosong, lulus: kosong === 0 });

    /* 3) koordinat di luar bbox */
    var luar = 0;
    fitur.forEach(function (f) {
      var koords = perwakilanKoordinat(f);
      var diLuar = koords.some(function (k) {
        return koordinatSah(k) &&
          (k[0] < BBOX.lonMin || k[0] > BBOX.lonMax || k[1] < BBOX.latMin || k[1] > BBOX.latMax);
      });
      if (diLuar) luar++;
    });
    hasil.push({ uji: "Koordinat di luar bbox Medan metropolitan", temuan: luar, lulus: luar === 0 });

    /* 4) geometri rusak */
    var rusak = 0;
    fitur.forEach(function (f) { if (geometriRusak(f.geometry)) rusak++; });
    hasil.push({ uji: "Geometri rusak / tidak valid", temuan: rusak, lulus: rusak === 0 });

    var html = '<table class="tabel-umum"><tr><th>Uji</th>' +
      '<th class="angka">Temuan</th><th>Status</th></tr>';
    hasil.forEach(function (h) {
      html += "<tr><td>" + esc(h.uji) +
        (h.ket ? ' <span class="petunjuk">(' + esc(h.ket) + ")</span>" : "") +
        '</td><td class="angka">' +
        (h.temuan === null ? "&mdash;" : fmtAngka(h.temuan, 0)) +
        "</td><td>" + lencana(h.lulus) + "</td></tr>";
    });
    html += "</table>";
    html += '<p class="petunjuk">Uji dijalankan pada ' + fmtAngka(fitur.length, 0) +
      " fitur dari berkas yang dipilih, dihitung langsung dari data saat tombol diklik.</p>";
    wadah.innerHTML = html;
  }

  function muatLab() {
    var cfg = DATASET[kunciLab];
    dataLab = null;
    el("lab-eksplorasi").innerHTML = '<p class="petunjuk">Memuat dataset&hellip;</p>';
    el("lab-hasil-uji").innerHTML =
      '<p class="petunjuk">Pilih dataset, lalu klik &ldquo;Jalankan Uji Cacat&rdquo;.</p>';
    ambilJSON(cfg.url).then(function (d) {
      dataLab = d;
      renderEksplorasi();
    }).catch(function () {
      dataLab = null;
      el("lab-eksplorasi").innerHTML =
        '<p class="belum-tersedia">Dataset belum tersedia (berkas ' + esc(cfg.url) + " tidak dapat dimuat).</p>";
    });
  }

  el("lab-dataset").addEventListener("change", function () {
    kunciLab = this.value;
    muatLab();
  });
  el("lab-uji").addEventListener("click", jalankanUji);
  muatLab();
})();
