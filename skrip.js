// Cegah browser menerjemahkan halaman (mis. "regional" menjadi "wilayah").
document.documentElement.lang = "id"; document.documentElement.setAttribute("translate", "no"); document.body.classList.add("notranslate");
// Klik judul kolom untuk mengurutkan tabel: besar ke kecil, kecil ke besar, lalu kembali ke urutan awal.
if (!window.__kppUrut) {
  window.__kppUrut = true;
  const BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
  const nilai = (t) => {
    const m = /^([A-Z][a-z]{2}) (\d{2})$/.exec(t);
    if (m && BLN.includes(m[1])) return +m[2] * 12 + BLN.indexOf(m[1]);
    const a = t.replace(/^\x3c/, "").replace(/Rp |%| M$/g, "").replace(/\./g, "").replace(",", ".").trim();
    return a !== "" && Number.isFinite(+a) ? +a : null;
  };
  const urut = (th) => {
    const tb = th.closest("table"), isi = tb.tBodies[0], j = th.cellIndex, lama = th.dataset.arah || "";
    const arah = { "": "turun", turun: "naik", naik: "" }[lama];
    const brs = [...isi.rows]; brs.forEach((r, i) => { if (r.dataset.no === undefined) r.dataset.no = i; });
    tb.querySelectorAll("th").forEach((x) => { delete x.dataset.arah; x.removeAttribute("aria-sort"); });
    if (arah) { th.dataset.arah = arah; th.setAttribute("aria-sort", arah === "naik" ? "ascending" : "descending"); }
    const s = arah === "naik" ? 1 : -1;
    brs.sort((a, b) => {
      if (!arah) return a.dataset.no - b.dataset.no;
      const p = a.cells[j].textContent, q = b.cells[j].textContent, x = nilai(p), y = nilai(q);
      if (x !== null && y !== null) return (x - y) * s;
      if (x === null && y === null) return p.localeCompare(q, "id") * -s;     // tulisan: klik pertama A ke Z
      return x === null ? 1 : -1;                                             // sel kosong selalu di bawah
    });
    isi.append(...brs);
  };
  document.addEventListener("click", (e) => { const th = e.target.closest?.(".tb th"); if (th) urut(th); });
  document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches?.(".tb th")) urut(e.target); });
}
