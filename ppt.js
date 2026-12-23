// Menggambar satu grafik atau tabel menjadi PNG berlatar putih yang pas selayar.
const FONT = '"Plus Jakarta Sans", "Segoe UI", sans-serif';
const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const jeda = (ms) => new Promise((r) => setTimeout(r, ms));
const pena = document.createElement("canvas").getContext("2d");
const ukur = (t, berat, px) => { pena.font = `${berat} ${px}px ${FONT}`; return pena.measureText(t).width; };

let hurufCss = null;
async function huruf() {                       // font ditanam di gambar supaya hasilnya sama dengan di layar
  if (hurufCss !== null) return hurufCss;
  try {
    const url = getComputedStyle(document.documentElement).getPropertyValue("--font-latin").trim() || "app/static/plus-jakarta-sans-latin-wght-normal.woff2";
    const isi = new Uint8Array(await (await fetch(new URL(url, document.baseURI))).arrayBuffer());
    if (isi[0] !== 0x77 || isi[1] !== 0x4f) throw 0;                 // bukan file woff2
    let s = ""; isi.forEach((b) => { s += String.fromCharCode(b); });
    hurufCss = `@font-face{font-family:"Plus Jakarta Sans";font-weight:200 800;src:url(data:font/woff2;base64,${btoa(s)}) format("woff2")}`;
  } catch { hurufCss = ""; }
  return hurufCss;
}

function pecah(teks, maks, berat, px) {        // bungkus teks menjadi beberapa baris
  const out = []; let b = "";
  for (const k of String(teks).split(" ")) {
    const c = b ? `${b} ${k}` : k;
    if (b && ukur(c, berat, px) > maks) { out.push(b); b = k; } else b = c;
  }
  out.push(b); return out;
}
const tulis = (x, y, t, o = "") => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" ${o}>${esc(t)}</text>`;

function bingkai(d, w, h, isi) {               // judul, keterangan, isi, catatan
  const p = 22; let y = 16, s = "";
  if (d.judul) for (const b of pecah(d.judul, w, 700, 19)) { y += 21; s += tulis(p, y, b, 'font-size="19" font-weight="700" fill="#15292c"'); y += 4; }
  if (d.sub) for (const b of pecah(d.sub, w, 400, 13)) { y += 16; s += tulis(p, y, b, 'font-size="13" fill="#54696d"'); y += 2; }
  if (s) y += 12;
  s += `<g transform="translate(${p} ${y})">${isi}</g>`; y += h;
  if (d.catatan) { y += 20; s += tulis(p, y, d.catatan, 'font-size="11.5" fill="#7d5200"'); }
  const W = Math.ceil(w + 2 * p), H = Math.ceil(y + 18);
  return { W, H, isi: `<rect width="${W}" height="${H}" fill="#fff"/>${s}` };
}

function tabel(d) {
  const px = 14, tinggi = 30, sisi = 11, n = d.kolom.length;
  const semua = d.total ? [...d.baris, d.total] : d.baris;
  const lebar = d.kolom.map((k, j) => {
    const sel = Math.max(0, ...semua.map((r, i) => ukur(r[j], d.total && i === semua.length - 1 ? 700 : 400, px)));
    const kata = Math.max(...k.split(" ").map((x) => ukur(x, 700, 13)));
    const utuh = ukur(k, 700, 13);
    return Math.ceil(Math.max(d.kiri[j] ? Math.min(sel, 300) : sel, Math.min(utuh, Math.max(kata, 72)))) + 2 * sisi;
  });
  let w = lebar.reduce((a, b) => a + b, 0);
  const minimal = Math.max(420, Math.min(d.judul ? ukur(d.judul, 700, 19) : 0, 760), Math.min(d.sub ? ukur(d.sub, 400, 13) : 0, 760));
  if (w < minimal) { const t = (minimal - w) / n; lebar.forEach((_, j) => { lebar[j] += t; }); w = minimal; }
  const x0 = []; lebar.reduce((a, b, j) => { x0[j] = a; return a + b; }, 0);
  const taruh = (j, y, t, o) => d.kiri[j] ? tulis(x0[j] + sisi, y, t, o) : tulis(x0[j] + lebar[j] - sisi, y, t, `text-anchor="end" ${o}`);
  const kop = d.kolom.map((k, j) => pecah(k, lebar[j] - 2 * sisi + 1, 700, 13));
  const hk = Math.max(...kop.map((k) => k.length)) * 17 + 14;
  let s = `<rect width="${w}" height="${hk}" rx="6" fill="#e3f1ef"/>`, y = hk;
  kop.forEach((k, j) => k.forEach((t, i) => { s += taruh(j, hk - 12 - (k.length - 1 - i) * 17, t, 'font-size="13" font-weight="700" fill="#15292c"'); }));
  semua.forEach((r, i) => {
    const akhir = d.total && i === semua.length - 1;
    const sel = r.map((t, j) => d.kiri[j] ? pecah(t, lebar[j] - 2 * sisi + 1, akhir ? 700 : 400, px) : [t]);
    const h = tinggi + (Math.max(...sel.map((x) => x.length)) - 1) * 18;
    if (akhir) s += `<rect y="${y}" width="${w}" height="${h}" fill="#eef7f6"/><rect y="${y}" width="${w}" height="1.5" fill="#15292c"/>`;
    else if (i) s += `<rect y="${y}" width="${w}" height="1" fill="#e4eaec"/>`;
    sel.forEach((b, j) => b.forEach((t, k) => { s += taruh(j, y + 20 + k * 18, t, `font-size="${px}" font-weight="${akhir ? 700 : j ? 400 : 500}" fill="#15292c"`); }));
    y += h;
  });
  return bingkai(d, w, y, `<g style="font-variant-numeric:tabular-nums">${s}</g>`);
}

async function grafik(d, batal) {
  let g = null;
  for (let i = 0; i < 200 && !batal(); i++) {
    g = document.querySelector(".st-key-ppt_sumber .js-plotly-plot");
    if (g && g.layout && g.layout.meta && g.layout.meta.id === d.id && g.querySelector(".main-svg") && !document.querySelector(".st-key-ppt_sumber [data-stale=true]")) break;
    g = null; await jeda(60);
  }
  if (batal()) return null;
  if (!g) throw new Error("grafik");
  await document.fonts.ready; await jeda(250);
  const s0 = g.querySelector(".main-svg"), w = +s0.getAttribute("width") || d.w, h = +s0.getAttribute("height") || d.h;
  const isi = [...g.querySelectorAll(".main-svg")].map((asli) => {
    const c = asli.cloneNode(true);
    c.querySelectorAll(".hoverlayer, .draglayer, .menulayer").forEach((e) => e.remove());
    c.setAttribute("x", 0); c.setAttribute("y", 0); c.setAttribute("width", w); c.setAttribute("height", h); c.removeAttribute("style");
    return new XMLSerializer().serializeToString(c).replace(/url\((&quot;|"|')?[^#)]*#/g, "url($1#");
  }).join("");
  return bingkai(d, w, h, isi);
}

async function png(b) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${b.W}" height="${b.H}" viewBox="0 0 ${b.W} ${b.H}" font-family="${esc(FONT)}"><style>${await huruf()}</style>${b.isi}</svg>`;
  const g = new Image(); g.decoding = "sync";
  await new Promise((ok, no) => { g.onload = ok; g.onerror = () => no(new Error("svg")); g.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg); });
  await jeda(60);                              // beri waktu font di dalam gambar siap
  const k = Math.min(3, 12000 / Math.max(b.W, b.H)), c = document.createElement("canvas");
  c.width = Math.round(b.W * k); c.height = Math.round(b.H * k);
  c.getContext("2d").drawImage(g, 0, 0, c.width, c.height);
  return new Promise((ok, no) => c.toBlob((x) => (x ? ok(x) : no(new Error("png"))), "image/png"));
}

export default function ({ data: d, parentElement: akar }) {
  let selesai = false, berkas = null, alamat = null, b = null;
  const cari = (a) => akar.querySelector(`[data-a="${a}"]`), lembar = akar.querySelector(".lembar"), kabar = akar.querySelector(".kabar");
  const lapor = (t, gagal) => { kabar.textContent = t; kabar.classList.toggle("gagal", !!gagal); clearTimeout(kabar._t); kabar._t = setTimeout(() => { kabar.textContent = ""; }, 6000); };
  const pas = () => {                          // sebesar mungkin tanpa ada yang terpotong
    const g = lembar.querySelector("img"); if (!g || !b) return;
    const penuh = document.fullscreenElement !== null;
    const w = penuh ? innerWidth : lembar.clientWidth, h = penuh ? innerHeight : Math.max(240, innerHeight - lembar.getBoundingClientRect().top - 26);
    g.style.width = `${Math.floor(b.W * Math.min(w / b.W, h / b.H, penuh ? 9 : 1.7))}px`;
  };
  kabar.textContent = "";
  cari("tabel").hidden = d.jenis !== "tabel";
  ["salin", "unduh", "penuh"].forEach((a) => { cari(a).disabled = true; });

  (async () => {
    try {
      await document.fonts.load(`700 14px ${FONT}`); await document.fonts.load(`400 14px ${FONT}`);
      b = d.jenis === "tabel" ? tabel(d) : await grafik(d, () => selesai);
      if (selesai || !b) return;
      berkas = await png(b);
      if (selesai) return;
      alamat = URL.createObjectURL(berkas);
      const g = new Image(); g.alt = d.judul || d.nama; g.src = alamat; await g.decode();
      if (selesai) return;
      lembar.replaceChildren(g); lembar.dataset.siap = d.id || d.nama; pas();
      ["salin", "unduh", "penuh"].forEach((a) => { cari(a).disabled = false; });
    } catch (e) {
      console.error(e);
      if (!selesai) lembar.innerHTML = '<p class="tunggu">Gambar gagal dibuat. Tutup lalu buka lagi tampilan ini.</p>';
    }
  })();

  cari("salin").onclick = async () => {
    try { await navigator.clipboard.write([new ClipboardItem({ "image/png": berkas })]); lapor("Tersalin. Tempel di PPT dengan Ctrl+V."); }
    catch { lapor("Browser menolak menyalin. Klik kanan gambarnya lalu pilih Salin gambar, atau pakai Unduh PNG.", true); }
  };
  cari("unduh").onclick = () => { const a = document.createElement("a"); a.href = alamat; a.download = `${d.nama}.png`; a.click(); lapor("Gambar tersimpan di folder unduhan."); };
  cari("tabel").onclick = async () => {
    const sel = (t, r, j, g) => `<${t} style="padding:4px 8px;text-align:${d.kiri[j] ? "left" : "right"};${g}">${esc(r)}</${t}>`;
    const html = `<table style="border-collapse:collapse;font-family:Calibri,sans-serif;font-size:12pt"><tr>${d.kolom.map((k, j) => sel("th", k, j, "background:#e3f1ef;font-weight:bold")).join("")}</tr>`
      + d.baris.map((r) => `<tr>${r.map((v, j) => sel("td", v, j, "border-top:1px solid #d9e2e4")).join("")}</tr>`).join("")
      + (d.total ? `<tr>${d.total.map((v, j) => sel("td", v, j, "border-top:1.5px solid #15292c;font-weight:bold")).join("")}</tr>` : "") + "</table>";
    const teks = [d.kolom, ...d.baris, ...(d.total ? [d.total] : [])].map((r) => r.join("\t")).join("\n").replace(/\u00a0/g, " ");
    try {
      await navigator.clipboard.write([new ClipboardItem({ "text/html": new Blob([html], { type: "text/html" }), "text/plain": new Blob([teks], { type: "text/plain" }) })]);
      lapor("Tersalin sebagai tabel. Tempel di PPT atau Excel.");
    } catch { lapor("Browser menolak menyalin. Pakai Unduh PNG.", true); }
  };
  cari("penuh").onclick = () => lembar.requestFullscreen().catch(() => lapor("Browser menolak layar penuh. Tekan F11.", true));
  lembar.onclick = (e) => { if (document.fullscreenElement) document.exitFullscreen(); else if (e.target.tagName === "IMG") cari("penuh").click(); };
  addEventListener("resize", pas); document.addEventListener("fullscreenchange", pas);
  return () => { selesai = true; removeEventListener("resize", pas); document.removeEventListener("fullscreenchange", pas); if (alamat) URL.revokeObjectURL(alamat); };
}
