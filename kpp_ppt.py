"""Tabel yang selalu muat di kotaknya + tampilan satu grafik/tabel selayar penuh untuk disalin ke PPT."""
from __future__ import annotations

import copy
import re
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from kpp_grafik import lebar_teks, potong_teks, teks_di_atas

ss = st.session_state
MAKS_HTML = 300            # di atas ini tabel memakai st.dataframe supaya tetap ringan
MAKS_GAMBAR = 60           # baris terbanyak dalam satu gambar


def _lebar_sel(t):
    """Lebar teks dalam em; angka dihitung selebar angka tabular."""
    return lebar_teks(re.sub(r"\d", "0", t)) * 1.04


class Tabel:
    """Isi tabel yang angkanya sudah ditulis dalam format Indonesia."""

    def __init__(self, d: pd.DataFrame, kolom=None, teks=(), total=None, satuan="Rp M"):
        self.d = d                                              # semua sel sudah berupa teks
        self.kolom = [re.sub(r"^([A-Z][a-z]{2}) (\d{2})$", "\\1\u00a0\\2", str(c)).replace("(Rp M", "(Rp\u00a0M").replace(" %", "\u00a0%")
                      for c in (kolom if kolom is not None else d.columns)]      # "Jan 26", "(Rp M)", dan "Kol 2 %" tidak dipecah
        self.teks = set(teks)                                   # nomor kolom yang isinya tulisan (rata kiri)
        self.total = total                                      # list teks atau None
        self.satuan = satuan

    def __len__(self):
        return len(self.d)

    def baris(self, a=0, b=None, kolom=None):
        kolom = range(len(self.kolom)) if kolom is None else kolom
        x = self.d.iloc[a:b, list(kolom)]
        return x.to_numpy(str).tolist()

    def judul(self, t):
        """Judul grafik disesuaikan untuk tabelnya: tabel memuat semua baris dan nilai aslinya, bukan hanya yang teratas atau persennya."""
        t = re.sub(r"\btop \d+ ", "per ", t)
        if t.endswith(" (%)") and not all(v.endswith("%") or v == "–" for r in self.baris(0, 50) for j, v in enumerate(r) if j not in self.teks):
            t = t[:-4] + ("" if any("(" in k for k in self.kolom) else f" ({self.satuan})")
        return t

    def html(self, tinggi=None):
        """Ukuran huruf dihitung dari lebar kotak, jadi semua kolom selalu terlihat."""
        isi = self.baris()
        em, utuh = 0.0, False
        for j, nama in enumerate(self.kolom):
            kata = max((_lebar_sel(w) for w in nama.split()), default=0)
            sel = max((_lebar_sel(r[j]) for r in isi), default=0)
            if self.total:
                sel = max(sel, _lebar_sel(self.total[j]))
            if j == 0 and sel <= 18:                            # nama di kolom pertama tidak dipecah
                utuh = True
            em += max(kata, min(sel, 18 if j == 0 else 13) if j in self.teks else sel) + 1.25
        kelas = [' class="k"' if j in self.teks else "" for j in range(len(self.kolom))]

        def brs(r, tag="td"):
            return "<tr>" + "".join(f"<{tag}{k}>{escape(v)}</{tag}>" for v, k in zip(r, kelas)) + "</tr>"
        kaki = f"<tfoot>{brs(self.total)}</tfoot>" if self.total else ""
        kepala = "".join(f'<th{k} tabindex="0" title="Klik untuk mengurutkan">{escape(n)}</th>' for n, k in zip(self.kolom, kelas))
        gaya = f"--em:{em:.1f}" + (f";max-height:{tinggi}px" if tinggi else "")
        st.html(f'<div class="tbx{" utuh" if utuh else ""}" style="{gaya}"><table class="tb"><thead><tr>{kepala}</tr></thead><tbody>{"".join(map(brs, isi))}</tbody>{kaki}</table></div>')


# ------------------------------------------------------------------ tampilan selayar penuh
_GAMBAR = st.components.v2.component(
    "kpp_gambar",
    html='<div class="alat"><button data-a="salin" class="utama">Salin gambar</button><button data-a="unduh">Unduh PNG</button><button data-a="tabel">Salin sebagai tabel</button>'
         '<button data-a="penuh">Layar penuh</button><span class="kabar" role="status"></span></div><div class="lembar"><p class="tunggu">Menyiapkan gambar …</p></div>',
    css=(Path(__file__).parent / "ppt.css").read_text(encoding="utf-8"),
    js=(Path(__file__).parent / "ppt.js").read_text(encoding="utf-8"))


def _grafik_ppt(fig, tanda, lebar, tinggi, semua):
    """Salinan grafik berukuran slide. Tinggi grafik yang barisnya banyak tidak dimampatkan."""
    f = go.Figure(copy.deepcopy(fig.to_dict()))
    asli = fig.layout.height or 300
    h = max(asli, tinggi)
    w = min(max(lebar, round(h * 1.55)), 1700)
    meta = dict(fig.layout.meta or {})
    if semua and meta.get("label"):
        t = f.data[0]
        if t.type == "bar":
            t.text = meta["label"]
        else:
            t.update(mode="lines+markers+text", text=meta["label"], textposition=meta["posisi"], cliponaxis=False,
                     marker=dict(size=7, color=t.line.color), textfont=dict(color=fig.data[1].textfont.color if len(fig.data) > 1 else None))
            for s in f.data[1:]:
                s.text = None
                s.mode = "markers"
    if semua and meta.get("seri"):
        tegak = f.data[0].orientation != "h"
        for s, isi in zip(f.data, meta["seri"]):
            s.update(text=isi, textposition="inside", insidetextanchor="middle", textangle=0, textfont=dict(color=teks_di_atas(s.marker.color), size=11.5))
        if meta.get("total"):
            nilai = pd.DataFrame([list(s.y if tegak else s.x) for s in fig.data]).fillna(0).sum().tolist()
            kat = list(fig.data[0].x if tegak else fig.data[0].y)
            f.add_trace(go.Scatter(x=kat if tegak else nilai, y=nilai if tegak else kat, mode="text", text=[f"<b>{t}</b>" if tegak else f"\u00a0<b>{t}</b>" for t in meta["total"]], cliponaxis=False, showlegend=False,
                                   textposition="top center" if tegak else "middle right", textfont=dict(color="#15292c", size=12)))
            f.update_layout(margin_r=12 if tegak else 80)
        f.update_layout(uniformtext=dict(minsize=9, mode="hide"))          # potongan yang terlalu kecil dibiarkan kosong
    if lebar >= 900 and meta.get("sumbu"):
        f.update_xaxes(**meta["sumbu"])
    if lebar >= 900 and f.layout.yaxis.tickvals and f.layout.yaxis.ticktext:
        f.layout.yaxis.ticktext = [potong_teks(v, 60) for v in f.layout.yaxis.tickvals]            # di slide nama ditulis utuh
    f.update_layout(width=w, height=h, meta={"id": tanda})
    return f, w, h


@st.dialog("Tampilan untuk PPT", width="large")
def layar(judul, fig, tab, sub, contoh):
    n = ss.get("_ppt_no", 0)
    with st.container(horizontal=True, vertical_alignment="center", key="ppt_alat"):
        jenis = "Grafik" if fig is not None else "Tabel"
        if fig is not None and tab is not None:
            jenis = st.segmented_control("Isi", ["Grafik", "Tabel"], default="Grafik", required=True, key=f"ppt_jenis_{n}", width="content", label_visibility="collapsed")
        judul = tab.judul(judul) if jenis == "Tabel" else judul
        data = dict(judul=judul, sub=sub, catatan="Data contoh (simulasi), jangan dikutip untuk laporan." if contoh else "",
                    nama=("CONTOH_" if contoh else "") + (re.sub(r"[^\w.-]+", "_", judul).strip("_") or "KPP"))
        if jenis == "Grafik":
            slide = st.segmented_control("Ukuran", ["Satu slide", "Setengah slide"], default="Satu slide", required=True, key=f"ppt_ukuran_{n}", width="content", label_visibility="collapsed")
            semua = False
            meta = fig.layout.meta or {}
            lab = meta.get("label") or (meta.get("seri") or [None])[0]
            if lab and len(lab) <= 14:
                semua = st.toggle("Tulis semua angka", value=True, key=f"ppt_semua_{n}")
        else:
            m = len(tab)
            pil = [x for x in (10, 15, 20, 25, 30, 40) if x < m] + (["Semua"] if m <= MAKS_GAMBAR else [MAKS_GAMBAR])
            awal = "Semua" if m <= 30 else 20
            per = st.selectbox("Baris per gambar", pil, index=pil.index(awal), key=f"ppt_baris_{n}", width=215, label_visibility="collapsed",
                               format_func=lambda x: f"Semua baris ({m})" if x == "Semua" else f"{x} baris per gambar")
            per = m if per == "Semua" else per
            if m > per:
                bagian = [(a, min(a + per, m)) for a in range(0, m, per)]
                a, b = st.selectbox("Bagian", bagian, format_func=lambda x: f"Baris {x[0] + 1}–{x[1]}", key=f"ppt_bagian_{n}_{per}", width=170, label_visibility="collapsed")
            else:
                a, b = 0, m
            if len(tab.kolom) > 2:
                with st.popover("Pilih kolom", icon=":material/view_column:"):
                    st.caption("Kurangi kolom supaya hurufnya lebih besar di slide.")
                    pilih = st.multiselect("Kolom", range(1, len(tab.kolom)), default=list(range(1, len(tab.kolom))), format_func=lambda j: tab.kolom[j], key=f"ppt_kolom_{n}",
                                           label_visibility="collapsed", placeholder="Semua kolom")
                kolom = [0, *sorted(pilih)] if pilih else list(range(len(tab.kolom)))
            else:
                kolom = list(range(len(tab.kolom)))
        pakai_judul = st.toggle("Judul di gambar", value=True, key="ppt_judul", persist_state="session")
    if not pakai_judul:
        data |= dict(judul="", sub="")
    if jenis == "Grafik":
        tanda = f"{n}-{slide}-{semua}"
        f, w, h = _grafik_ppt(fig, tanda, *((960, 450) if slide == "Satu slide" else (560, 400)), semua)
        with st.container(key="ppt_sumber"):                    # digambar di luar layar, lalu dipotret oleh ppt.js
            st.plotly_chart(f, width=w, theme=None, key=f"ppt_fig_{tanda}", config={"staticPlot": True, "locale": "id"})
        data |= dict(jenis="grafik", id=tanda, w=w, h=h)
    else:
        data |= dict(jenis="tabel", kolom=[tab.kolom[j] for j in kolom], kiri=[j in tab.teks for j in kolom], baris=tab.baris(a, b, kolom),
                     total=[tab.total[j] for j in kolom] if tab.total else None)
        if a or b < m:
            data["nama"] += f"_{a + 1}-{b}"
            if tab.total:
                data["total"][0] = f"Total semua {m} baris"
    _GAMBAR(data=data, key=f"ppt_gambar_{n}")


def tombol(judul, key, fig=None, tab=None):
    """Tombol kecil di kanan judul panel."""
    if st.button("Untuk PPT", key=f"ppt_{key}", icon=":material/open_in_full:", type="tertiary", help="Tampilkan ini saja selayar penuh, lalu screenshot, salin, atau unduh gambarnya."):
        ss["_ppt_no"] = ss.get("_ppt_no", 0) + 1
        layar(judul, fig, tab, ss.get("_ket_ppt", ""), bool(ss.get("contoh")))


def kepala(judul, key, fig=None, tab=None, ket=None):
    """Baris judul panel: judul di kiri, tombol PPT di kanan."""
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", gap="small", key=f"kop_{key}"):
        st.markdown("##### " + judul.replace("(Rp M", "(Rp\u00a0M"), width="stretch")
        if fig is not None or tab is not None:
            tombol(judul, key, fig, tab)
    if ket:
        st.caption(ket)
