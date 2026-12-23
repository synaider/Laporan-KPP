"""Grafik Plotly. Satu grafik = satu ukuran (tidak ada sumbu ganda)."""
from __future__ import annotations

import functools
import re
import threading

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from kpp_analisis import BLN, angka, lbl, pct

# ---- WARNA: hijau dan emas, mengikuti tema BSI. Kalau kantor punya kode warna resmi, cukup ganti di bagian ini. ----
HIJAU = "#008f83"
# Grafik satu ukuran semuanya hijau. Mau satu ukuran berbeda sendiri? Ganti nilainya, mis. "npf": "#d1493f".
RONA = {"booking": HIJAU, "porto": HIJAU, "kol2": HIJAU, "dpd": HIJAU, "npf": HIJAU, "far": HIJAU}
SERI = [HIJAU, "#e5a000", "#00704f", "#9c4a00", "#7fae2f"]                        # beberapa garis atau potongan dalam satu grafik
RAMP = ["#eef7f6", "#a9d8d3", "#4fb0a6", HIJAU, "#00594f"]                        # peta warna: makin pekat makin tinggi
TURUN = "#d1493f"                                                                 # nilai yang turun terhadap pembanding
TEMA = dict(seri=SERI, ramp=RAMP, turun=TURUN, tinta="#15292c", tinta2="#54696d", grid="#e4eaec", sumbu="#b4c2c5", kertas="#ffffff", pekat="#0c2f33", abu="#c3ced1")
FONT = "'Plus Jakarta Sans', 'Segoe UI', sans-serif"
# lebar huruf font (per 100 em) untuk karakter 32 sampai 126, dipakai menghitung ruang supaya angka tidak terpotong
_LEBAR = dict(zip(map(chr, range(32, 127)), [
    18, 34, 46, 87, 65, 102, 77, 29, 35, 35, 52, 64, 33, 57, 35, 48, 72, 39, 60, 61, 65, 62, 60, 55, 63, 60, 35, 37, 64, 64, 64, 56, 93, 69, 69, 78, 74, 60, 58, 81, 73, 27, 39, 67,
    54, 87, 74, 88, 65, 88, 65, 65, 53, 71, 68, 101, 64, 65, 58, 38, 48, 38, 64, 64, 37, 58, 67, 61, 67, 61, 40, 66, 59, 24, 24, 57, 24, 92, 59, 65, 67, 67, 36, 51, 40, 59, 55, 86, 54, 57,
    47, 37, 36, 37, 64])) | {"\u2002": 50}


def lebar_teks(t) -> float:
    """Perkiraan lebar teks dalam em."""
    return sum(_LEBAR.get(c, 72) for c in str(t)) / 100


def _ruang(teks, px=12.5):
    """Piksel yang dibutuhkan label terpanjang."""
    return max((lebar_teks(re.sub("<.*?>", "", str(t))) for t in teks if t), default=0) * px * 1.04 + 10


def _campur(a, b, t):
    """Warna di antara a dan b (t = 0..1)."""
    x, y = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b))
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in zip(x, y))


def _terang(h):
    r = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in r]
    return .2126 * r[0] + .7152 * r[1] + .0722 * r[2]


class _Tema(threading.local):
    """Warna aktif. Terpisah per sesi supaya dua tab yang terbuka bersamaan tidak saling mengubah."""

    def __init__(self):
        self.pakai("porto")

    def __getitem__(self, k):
        return self.d[k]

    def pakai(self, rona):
        self.rona, u = rona, RONA[rona]
        self.d = {**TEMA, "utama": u, "redup": _campur("#ffffff", u, .32), "wash": "rgba({},{},{},.14)".format(*(int(u[i:i + 2], 16) for i in (1, 3, 5)))}
        if u != HIJAU:
            self.d["ramp"] = [_campur("#ffffff", u, t) for t in (.06, .35, .68, 1)] + [_campur(u, "#000000", .38)]


T = _Tema()


def pakai_rona(rona: str):
    """Warna bawaan untuk grafik berikutnya di halaman ini."""
    T.pakai(rona)


def _berwarna(f):
    """Menambah pilihan rona=... pada fungsi grafik, berlaku hanya untuk grafik itu."""
    @functools.wraps(f)
    def g(*a, rona=None, **k):
        if rona is None:
            return f(*a, **k)
        lama = T.rona
        T.pakai(rona)
        try:
            return f(*a, **k)
        finally:
            T.pakai(lama)
    return g


def _dasar(fig, tinggi, **k):
    fig.update_layout(
        height=tinggi, separators=",.", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=12.5, color=T["tinta2"]),
        margin=dict(l=8, r=12, t=28, b=8), showlegend=False, barcornerradius=5,
        hoverlabel=dict(bgcolor=T["pekat"], bordercolor=T["pekat"], font=dict(color=T["kertas"], size=13, family=FONT)),
        legend=dict(orientation="h", traceorder="normal", y=1.02, yanchor="bottom", x=0, font=dict(color=T["tinta2"])), **k)
    fig.update_xaxes(showgrid=False, zeroline=False, showline=True, linecolor=T["sumbu"], ticks="", automargin=True, fixedrange=True)
    fig.update_yaxes(gridcolor=T["grid"], showline=False, linecolor=T["sumbu"], zeroline=False, ticks="", automargin=True, fixedrange=True, nticks=6, tickformat=",~f")
    return fig


def _x(idx):
    return [lbl(b) for b in idx]


def _label_bulan(idx, maks=13):
    """Bulan yang diberi label; tahun ditulis di bawah label pertama dan setiap Januari."""
    n = len(idx)
    langkah = max(1, int(np.ceil(n / maks)))
    pos = list(range(n - 1, -1, -langkah))[::-1]
    teks, th = [], None
    for i in pos:
        b = pd.Timestamp(idx[i])
        teks.append(BLN[b.month - 1] + (f"<br>{b.year}" if b.year != th else ""))
        th = b.year
    x = _x(idx)
    return dict(tickvals=[x[i] for i in pos], ticktext=teks)


def _sumbu_bulan(fig, idx, maks=13, **k):
    fig.update_xaxes(type="category", tickangle=0, tickfont=dict(size=12), **_label_bulan(idx, maks), **k)


def _fmt(sat, d=2):
    return (lambda v: pct(v, d)) if sat == "%" else (lambda v: angka(v, d))


def _utuh(sat, d=2):
    """Nilai lengkap dengan satuannya untuk tooltip: 'Rp 422,78 M', '196 outlet', '0,31%'."""
    f = _fmt(sat, d)
    if sat.startswith("Rp "):
        return lambda v: f"Rp {f(v)} {sat[3:]}"
    return f if sat == "%" else lambda v: f"{f(v)} {sat}"


@_berwarna
def kolom(s: pd.Series, satuan="Rp M", d=2, tinggi=300, sorot_akhir=True):
    """Nilai per bulan. Label hanya di bulan tertinggi dan bulan terakhir."""
    v = s.to_numpy(float)
    f = _fmt(satuan, d)
    penting = {int(np.nanargmax(v)), len(v) - 1} if len(v) and np.isfinite(v).any() else set()
    if len(v) > 18 and v[-1] < v[-2]:                    # batang rapat: label terakhir akan menimpa batang sebelahnya
        penting.discard(len(v) - 1)
    warna = [T["utama"]] * len(v)
    fig = go.Figure(go.Bar(
        x=_x(s.index), y=v, marker_color=warna, width=min(.62, .08 * len(v) + .1),
        text=[f(x) if i in penting else "" for i, x in enumerate(v)], textposition="outside", cliponaxis=False, constraintext="none", textangle=0,
        textfont=dict(color=T["tinta"]), customdata=[_utuh(satuan, d)(x) for x in v], hovertemplate="%{x}<br><b>%{customdata}</b><extra></extra>"))
    _dasar(fig, tinggi, meta=dict(label=[f(x) if np.isfinite(x) else "" for x in v]))
    _sumbu_bulan(fig, s.index)
    fig.update_yaxes(rangemode="tozero")
    return fig


def _letak(a, b, v, puncak):
    """Sisi label titik yang tidak dilewati garis. a = kenaikan dari titik sebelumnya, b = kenaikan ke titik berikutnya."""
    a, b, v = a / (puncak or 1), b / (puncak or 1), v / (puncak or 1)
    if v > .08 and (a < 0 < b or (a < -.03 and b >= -.005)):
        return "bottom center"                              # lembah
    if b > .05:
        return "top left"
    return "top right" if a < -.05 else "top center"


@_berwarna
def garis(s: pd.Series, satuan="Rp M", d=2, tinggi=300, batas=None, nama_batas="", area=True, warna=None):
    s = s.astype(float)
    f = _fmt(satuan, d)
    w = warna or T["utama"]
    x, v = _x(s.index), s.to_numpy()
    fig = go.Figure(go.Scatter(
        x=x, y=v, mode="lines", line=dict(color=w, width=2.5, shape="linear"), fill="tozeroy" if area and warna is None else None,
        fillcolor=T["wash"], customdata=[_utuh(satuan, d)(i) for i in v], hovertemplate="%{x}<br><b>%{customdata}</b><extra></extra>"))
    sah = np.flatnonzero(np.isfinite(v))
    if len(sah):
        i, atas = sah[-1], np.nanmax(v)
        turun = len(sah) > 1 and v[sah[-2]] > v[i] and v[i] > .18 * atas          # label di bawah kalau garisnya datang dari atas
        mepet = batas is not None and 0 <= batas - v[i] < .15 * max(batas, atas)
        fig.add_trace(go.Scatter(x=[x[i]], y=[v[i]], mode="markers+text", marker=dict(size=9, color=w, line=dict(width=2, color=T["kertas"])),
                                 text=[f"<b>{f(v[i])}</b>"], textposition="bottom center" if turun or mepet else "top center", textfont=dict(color=T["tinta"]), hoverinfo="skip", cliponaxis=False))
    if batas is not None:
        fig.add_hline(y=batas, line=dict(color=T["tinta2"], width=1.5, dash="6px,4px"),
                      annotation_text=f"{nama_batas} {f(batas)}", annotation_position="top left", annotation_font_color=T["tinta2"])
    # untuk PPT: tiap titik diberi angka, ditaruh di sisi yang tidak dilewati garis
    naik = [(v[i] - v[i - 1] if i and np.isfinite(v[i - 1]) else 0, v[i + 1] - v[i] if i + 1 < len(v) and np.isfinite(v[i + 1]) else 0) for i in range(len(v))]
    _dasar(fig, tinggi, hovermode="x", meta=dict(label=[f(i) if np.isfinite(i) else "" for i in v], posisi=[_letak(a, b, i, np.nanmax(v) if len(sah) else 1) for (a, b), i in zip(naik, v)], sumbu=_label_bulan(s.index)))
    if len(sah):
        fig.update_layout(margin_r=max(12, _ruang([f(v[sah[-1]])], 13.5) / 2))
    _sumbu_bulan(fig, s.index, 13 if tinggi > 260 else 7, range=[-.4, len(x) - .4])
    puncak = np.nanmax(np.r_[v[sah], batas if batas is not None else 0, 0]) if len(sah) else 1
    fig.update_yaxes(rangemode="tozero", range=[min(0, np.nanmin(v)) if len(sah) else 0, (puncak or 1) * 1.18])
    return fig


def banyak_garis(d: pd.DataFrame, satuan="%", d_=2, tinggi=340, urutan=None):
    """
    Beberapa seri dalam satu grafik. Warna, jenis garis, dan bentuk titik mengikuti posisi seri di `urutan`,
    jadi tidak berubah saat pilihan ditambah atau dikurangi. Di atas 15 seri sisanya abu-abu dan dibaca lewat kursor.
    """
    f = _utuh(satuan, d_)
    urutan = list(urutan if urutan is not None else d.columns)
    n = len(d.columns)
    fig = go.Figure()
    for c in d.columns:
        i = urutan.index(c)
        khas = i < 15
        warna = T["seri"][i % 5] if khas else T["abu"]
        fig.add_trace(go.Scatter(
            x=_x(d.index), y=d[c], name=str(c), mode="lines+markers" if khas else "lines",
            line=dict(color=warna, width=2 if khas else 1.3, dash=["solid", "dash", "dot"][i // 5] if khas else "solid"),
            marker=dict(size=7, symbol=["circle", "square", "diamond", "triangle-up", "x"][(i % 5 + i // 5) % 5] if khas else "circle"), showlegend=khas,
            customdata=[f(v) for v in d[c]], hovertemplate="%{customdata}" if n <= 15 else f"{c}<br>%{{x}}<br><b>%{{customdata}}</b><extra></extra>"))
    _dasar(fig, tinggi, hovermode="x unified" if n <= 15 else "closest")
    fig.update_layout(showlegend=n > 1)
    if n > 4:
        fig.update_layout(legend=dict(orientation="v", x=1.01, y=1, xanchor="left", yanchor="top"))
    _sumbu_bulan(fig, d.index, 24 if tinggi > 400 else 13)
    fig.update_yaxes(rangemode="tozero", ticksuffix="%" if satuan == "%" else "")
    return fig


def potong_teks(t, n=30):
    t = str(t)
    return t if len(t) <= n else t[:n - 1].rstrip(" ,") + "…"


@_berwarna
def batang(s: pd.Series, satuan="Rp M", d=2, sorot=None, tinggi=None, urut=True, info: pd.Series | None = None, tiap=30, teks: pd.Series | None = None):
    """Batang mendatar. `sorot` = jumlah teratas yang diberi warna, sisanya abu-abu."""
    s = s.sort_values(ascending=False) if urut else s
    f = _fmt(satuan, d)
    warna = [T["utama"] if sorot is None or i < sorot else T["redup"] for i in range(len(s))]
    nama = [str(i) for i in s.index]
    pendek = [potong_teks(n) for n in nama]
    ket = [f"<br>{info.get(i, '')}" if info is not None else "" for i in s.index]
    fig = go.Figure(go.Bar(
        y=nama, x=s.to_numpy(float), orientation="h", marker_color=warna, width=.62,
        text=[f(v) for v in s] if teks is None else [teks[i] for i in s.index], textposition="outside", cliponaxis=False, constraintext="none", textangle=0, textfont=dict(color=T["tinta"]),
        customdata=[[n, _utuh(satuan, d)(v), k] for n, v, k in zip(nama, s, ket)],
        hovertemplate="%{customdata[0]}<br><b>%{customdata[1]}</b>%{customdata[2]}<extra></extra>"))
    _dasar(fig, tinggi or max(120, 40 + tiap * len(s)))
    m = float(np.nanmax(np.abs(s.to_numpy(float)))) if len(s) else 1
    fig.update_xaxes(showticklabels=False, showline=False, range=[0, m or 1])
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False, tickvals=nama, ticktext=pendek, tickfont=dict(color=T["tinta"]), nticks=None, showline=True,
                     ticks="outside", ticklen=6, tickcolor="rgba(0,0,0,0)")
    fig.update_layout(margin=dict(t=6, r=_ruang(fig.data[0].text)))          # ruang tetap untuk angka, berapa pun lebar layarnya
    return fig


@_berwarna
def batang_dua(s: pd.Series, porsi: pd.Series, persen: bool, satuan="Rp M", d=2, dp=1, maks=None, **k):
    """
    Batang dengan dua angka sekaligus. Mode menentukan panjang batang; labelnya selalu memuat keduanya,
    mis. '422,78 (24,0%)' atau '24,0% (422,78)'.
    """
    utama, lain = (porsi, s) if persen else (s, porsi)
    f, g = _fmt("%" if persen else satuan, dp if persen else d), _fmt(satuan if persen else "%", d if persen else dp)
    utama = utama.fillna(0.0)
    if maks:
        utama = utama.nlargest(maks)
    teks = pd.Series({i: f"{f(utama[i])}\u2002({g(lain[i])})" for i in utama.index}, dtype=object)
    return batang(utama, "%" if persen else satuan, dp if persen else d, teks=teks, **k)


@_berwarna
def batang_selisih(s: pd.Series, satuan="Rp M", d=2, tiap=28):
    """Naik / turun terhadap pembanding."""
    s = s.dropna().sort_values(ascending=False)
    fig = batang(s, satuan, d, urut=False, tiap=tiap)
    f = _fmt(satuan, d)
    fig.data[0].marker.color = [T["utama"] if v >= 0 else T["turun"] for v in s]
    fig.data[0].text = [("+" if v > 0 else "") + f(v) for v in s]
    fig.update_layout(margin_r=_ruang(fig.data[0].text))
    if len(s) and s.min() < 0:
        fig.update_xaxes(range=[s.min(), max(s.max(), 0)])
        fig.add_vline(x=0, line=dict(color=T["sumbu"], width=1))
        fig.update_yaxes(showline=False, ticklen=_ruang([t for t, v in zip(fig.data[0].text, s) if v < 0]) + 4)      # angka minus ada di kiri batang
    return fig


@_berwarna
def kolom_selisih(s: pd.Series, satuan="%", d=1, tinggi=280):
    s = s.astype(float)
    f = _fmt(satuan, d)
    fig = go.Figure(go.Bar(x=_x(s.index), y=s, marker_color=[T["utama"] if v >= 0 else T["turun"] for v in s], width=.62,
                           text=[("+" if v > 0 else "") + _fmt(satuan, 0 if abs(v) >= 100 else d)(v) if np.isfinite(v) else "" for v in s], textposition="outside", cliponaxis=False, constraintext="none", textangle=0,
                           textfont=dict(color=T["tinta"], size=11), customdata=[_utuh(satuan, d)(v) for v in s],
                           hovertemplate="%{x}<br><b>%{customdata}</b><extra></extra>"))
    _dasar(fig, tinggi)
    if len(s) > 14:
        fig.data[0].text = None
    _sumbu_bulan(fig, s.index, showline=False)
    fig.add_hline(y=0, line=dict(color=T["sumbu"], width=1))
    return fig


def _isi_tumpuk(p, total, f, persen):
    """Angka tiap potongan dan totalnya, ditulis hanya di gambar PPT (di layar cukup arahkan kursor)."""
    seri = [[(pct(v / t * 100, 1) if persen else f(v)) if t and v else "" for v, t in zip(p[c], total)] for c in p.columns]
    return dict(seri=seri, total=None if persen else [f(t) for t in total])


def teks_di_atas(warna):
    """Warna tulisan yang terbaca di atas `warna`."""
    c = _terang(warna)
    return "#ffffff" if 1.05 / (c + .05) > 4 else "#10201f"


def tumpuk(p: pd.DataFrame, satuan="Rp M", d=2, tinggi=320, persen=False):
    """Kolom bertumpuk per bulan (baris = bulan, kolom = kategori)."""
    f = _fmt(satuan, d)
    fig = go.Figure()
    total = p.sum(axis=1)
    for i, c in enumerate(p.columns):
        fig.add_trace(go.Bar(x=_x(p.index), y=p[c], name=str(c), width=.62, marker=dict(color=T["seri"][i % 5], line=dict(width=2, color=T["kertas"])),
                             customdata=[[_utuh(satuan, d)(v), angka(v / t * 100 if t else 0, 1)] for v, t in zip(p[c], total)], hovertemplate="%{customdata[0]} (%{customdata[1]}%)"))
    _dasar(fig, tinggi, barmode="stack", hovermode="x unified", meta=_isi_tumpuk(p, total, f, persen))
    fig.update_layout(showlegend=True, barnorm="percent" if persen else None)
    _sumbu_bulan(fig, p.index)
    if persen:
        fig.update_yaxes(ticksuffix="%", range=[0, 100])
    return fig


def tumpuk_datar(p: pd.DataFrame, satuan="Rp M", d=2, tiap=44, persen=False):
    """Batang mendatar bertumpuk, mis. Existing vs New per RO."""
    f = _fmt(satuan, d)
    fig = go.Figure()
    total = p.sum(axis=1)
    for i, c in enumerate(p.columns):
        fig.add_trace(go.Bar(y=[str(x) for x in p.index], x=p[c], name=str(c), orientation="h", width=.55,
                             marker=dict(color=T["seri"][i % 5], line=dict(width=2, color=T["kertas"])),
                             customdata=[[_utuh(satuan, d)(v), angka(v / t * 100 if t else 0, 1)] for v, t in zip(p[c], total)],
                             hovertemplate="%{customdata[0]} (%{customdata[1]}%)"))
    _dasar(fig, 70 + tiap * len(p), barmode="stack", hovermode="y unified", meta=_isi_tumpuk(p, total, f, persen))
    fig.update_layout(showlegend=True, barnorm="percent" if persen else None)
    fig.update_xaxes(showgrid=True, gridcolor=T["grid"], showline=False, nticks=6, ticksuffix="%" if persen else "", tickformat=",~f", range=[0, 101] if persen else None)
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False, tickfont=dict(color=T["tinta"]), nticks=None, showline=False,
                     ticks="outside", ticklen=6, tickcolor="rgba(0,0,0,0)")
    return fig


@_berwarna
def panel(p: pd.DataFrame, satuan="Rp M", d=2, kolom_n=3, sama=True, tinggi=210):
    """Satu grafik untuk tiap baris p (mis. 12 RO), kolom = bulan. Nilai bulan terakhir ditulis di judul panel."""
    f = _utuh(satuan, d)
    n = len(p)
    brs = max(1, int(np.ceil(n / kolom_n)))
    akhir = [r[np.isfinite(r)][-1] if np.isfinite(r).any() else np.nan for r in p.to_numpy(float)]
    judul = [f"{potong_teks(i, 30)}  <b>{f(v)}</b>" if np.isfinite(v) else potong_teks(i, 30) for i, v in zip(p.index, akhir)]
    total = 50 + tinggi * brs
    fig = make_subplots(brs, kolom_n, subplot_titles=judul, vertical_spacing=min(70 / total, .9 / brs), horizontal_spacing=.05, shared_yaxes=False)
    maks = np.nanmax(p.to_numpy(float)) if n and np.isfinite(p.to_numpy(float)).any() else 1
    x = _x(p.columns)
    langkah = max(1, int(np.ceil(len(x) / 6)))
    label = x[::-1][::langkah][::-1]
    for i, (_, r) in enumerate(p.iterrows()):
        a, b = i // kolom_n + 1, i % kolom_n + 1
        v = r.to_numpy(float)
        fig.add_trace(go.Scatter(x=x, y=v, mode="lines", line=dict(color=T["utama"], width=2), fill="tozeroy", fillcolor=T["wash"],
                                 customdata=[f(k) for k in v], hovertemplate="%{x}<br><b>%{customdata}</b><extra></extra>"), a, b)
        sah = np.flatnonzero(np.isfinite(v))
        if len(sah):
            fig.add_trace(go.Scatter(x=[x[sah[-1]]], y=[v[sah[-1]]], mode="markers", marker=dict(size=8, color=T["utama"], line=dict(width=1.5, color=T["kertas"])), hoverinfo="skip"), a, b)
        puncak = maks if sama else (np.nanmax(v) if len(sah) else 1)
        fig.update_yaxes(range=[0, (puncak or 1) * 1.12], row=a, col=b)
    _dasar(fig, total)
    fig.update_annotations(font=dict(size=13, color=T["tinta"]))
    fig.update_xaxes(type="category", tickvals=label, tickangle=0, tickfont=dict(size=10.5))
    fig.update_yaxes(nticks=4, tickfont=dict(size=11), ticksuffix="%" if satuan == "%" else "")
    fig.update_layout(margin=dict(t=34))
    return fig


@_berwarna
def peta_panas(p: pd.DataFrame, satuan="Rp M", d=2, label=True, sumbu_x="", sumbu_y="", tiap=32, maks=None, isi: pd.DataFrame | None = None, tandai=None):
    """Peta warna. `isi` = tulisan pengganti angka di tiap kotak, `tandai` = (baris, kolom) yang diberi bingkai merah."""
    f = _fmt(satuan, d)
    z = p.to_numpy(float)
    x = [lbl(c) if isinstance(c, pd.Timestamp) else str(c) for c in p.columns]
    y = [str(i) for i in p.index]
    skala = [[i / 4, c] for i, c in enumerate(T["ramp"])]
    atas = maks or (np.nanmax(z) if np.isfinite(z).any() else 0) or 1
    teks = isi.to_numpy(str).tolist() if isi is not None else [[("0" if v == 0 else f(v)) if np.isfinite(v) else "" for v in r] for r in z]
    fig = go.Figure(go.Heatmap(z=z, x=x, y=y, colorscale=skala, zmin=0, zmax=atas, xgap=2, ygap=2, text=teks, hoverongaps=False,
                               hovertemplate="%{y} · %{x}<br><b>%{text}</b><extra></extra>", showscale=False))
    if label:
        def teks_kotak(v):
            if not np.isfinite(v):
                return T["tinta"]
            u = min(max(v / atas, 0), 1) * 4
            i = min(int(u), 3)
            c = _terang(_campur(T["ramp"][i], T["ramp"][i + 1], u - i))
            return T["tinta2"] if v == 0 and isi is None else "#ffffff" if 1.05 / (c + .05) > (c + .05) / .055 * .62 else "#10201f"
        fig.add_trace(go.Scatter(x=[c for _ in y for c in x], y=[r for r in y for _ in x], mode="text", text=[t for r in teks for t in r], hoverinfo="skip",
                                 textfont=dict(size=12, color=[teks_kotak(v) for v in z.ravel()])))
    _dasar(fig, 80 + tiap * len(p))
    fig.update_xaxes(type="category", side="top", showline=False, title=sumbu_x, tickfont=dict(color=T["tinta"]))
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False, title=dict(text=sumbu_y, standoff=22), tickfont=dict(color=T["tinta"]), nticks=None,
                     tickvals=y, ticktext=[potong_teks(i) for i in y])
    fig.update_layout(margin=dict(t=50))
    if tandai:
        a, b = y.index(tandai[0]), x.index(tandai[1])
        fig.add_shape(type="rect", x0=b - .49, x1=b + .49, y0=a - .48, y1=a + .48, line=dict(color=T["turun"], width=3))
    return fig


EMAS, GELAP = SERI[1], "#a8322a"
# warna, bentuk titik, dan warna tepi tiap kelompok, jadi tetap terbaca tanpa warna
_KELOMPOK = {"Booking tinggi, memburuk": (TURUN, "diamond", "#8f2a22"), "Booking rendah, memburuk": (EMAS, "square", "#8a6000"),
             "Booking tinggi, terjaga": (HIJAU, "circle", "#00594f"), "Booking rendah, terjaga": ("#c9d6d6", "circle", "#93a6a8")}


def sebaran(t: pd.DataFrame, batas: float, nama_batas: str, judul_x: str, judul_y: str, info: pd.Series, d=2, tinggi=520, maks_label=14):
    """
    Peta empat kuadran. t: indeks = nama unit; kolom Cair (x), Ubah (y), OS (besar titik), Kelompok.
    Unit di kanan atas = booking tinggi dan kualitasnya memburuk. Nama ditulis selama tidak saling menimpa.
    """
    x, y = t["Cair"].to_numpy(float), t["Ubah"].to_numpy(float)
    x1 = max(x.max() if len(x) else 0, batas * 1.3, .01) * 1.1
    besar = max(np.abs(y).max() if len(y) else 0, .02)
    y1, y0 = max(y.max() if len(y) else 0, besar * .3) * 1.22, min(y.min() if len(y) else 0, -besar * .16) * 1.22
    x0 = -x1 * .025
    ukuran = pd.Series(8 + 18 * np.sqrt(t["OS"].clip(lower=0) / (t["OS"].max() or 1)), index=t.index)
    fig = go.Figure()
    fig.add_shape(type="rect", x0=batas, x1=x1, y0=0, y1=y1, fillcolor=TURUN, opacity=.07, line_width=0, layer="below")
    for nama in reversed(list(_KELOMPOK)):
        warna, bentuk, tepi = _KELOMPOK[nama]
        m = (t["Kelompok"] == nama).to_numpy()
        fig.add_trace(go.Scatter(x=x[m], y=y[m], mode="markers", name=nama, marker=dict(size=ukuran[m], color=warna, symbol=bentuk, opacity=.88, line=dict(width=1, color=tepi)),
                                 customdata=info[m].to_numpy(), hovertemplate="%{customdata}<extra></extra>"))
    # nama unit: yang paling penting dulu, dilewati kalau tempatnya sudah terisi
    W, H = 820, tinggi - 95
    px, py = (x - x0) / (x1 - x0) * W, (y1 - y) / (y1 - y0) * H
    sempit = (batas - x0) / (x1 - x0) * W < 190                                     # kuadran kiri sempit: namanya ditulis dua baris
    lk, tk = (110, 40) if sempit else (190, 24)
    kotak = [(W - 190, 0, W, 24), (0, 0, lk, tk), (W - 190, H - 24, W, H), (0, H - tk, lk, H)]        # tempat nama kuadran
    urut = pd.DataFrame({"i": range(len(t)), "k": t["Kelompok"].map({n: j for j, n in enumerate(_KELOMPOK)}).to_numpy(), "s": -(np.abs(y) / (np.abs(y).max() or 1) + x / (x.max() or 1))})
    urut = urut.sort_values(["k", "s"])
    if len(t) > 15:
        urut = pd.concat([urut[urut["k"] == 0].head(maks_label), urut[urut["k"] == 1].head(4), urut[urut["k"] == 2].head(3)])
    jari = ukuran.to_numpy() / 2
    titik = np.column_stack([px - jari, py - jari, px + jari, py + jari])
    lx, ly, lt, lp, lw = [], [], [], [], []
    for i, k in zip(urut["i"], urut["k"]):
        teks = potong_teks(t.index[i], 32)
        a, r = lebar_teks(teks) * 12.5 + 4, ukuran.iloc[i] / 2 + 3
        for p, (kx, ky) in {"middle right": (px[i] + r, py[i] - 9), "middle left": (px[i] - r - a, py[i] - 9), "top center": (px[i] - a / 2, py[i] - r - 17), "bottom center": (px[i] - a / 2, py[i] + r)}.items():
            q = (kx, ky, kx + a, ky + 18)
            kena = (q[0] < titik[:, 2]) & (titik[:, 0] < q[2]) & (q[1] < titik[:, 3]) & (titik[:, 1] < q[3])
            kena[i] = False
            if q[0] < 0 or q[2] > W or q[1] < 0 or q[3] > H or kena.any() or any(q[0] < b[2] and b[0] < q[2] and q[1] < b[3] and b[1] < q[3] for b in kotak):
                continue
            teks = "\u00a0" + teks if p == "middle right" else teks + "\u00a0" if p == "middle left" else teks
            kotak.append(q)
            lx.append(x[i]); ly.append(y[i]); lt.append(f"<b>{teks}</b>" if k == 0 else teks); lp.append(p); lw.append(T["tinta"] if k == 0 else T["tinta2"])
            break
    # titik transparan seukuran aslinya, supaya jarak tulisan mengikuti besar titik
    fig.add_trace(go.Scatter(x=lx, y=ly, mode="markers+text", text=lt, textposition=lp, textfont=dict(size=12, color=lw), hoverinfo="skip", cliponaxis=False,
                             marker=dict(size=[ukuran.iloc[int(np.flatnonzero((x == a) & (y == b))[0])] for a, b in zip(lx, ly)], opacity=0)))
    _dasar(fig, tinggi)
    fig.add_vline(x=batas, line=dict(color=T["tinta2"], width=1.3, dash="6px,4px"), layer="below")
    fig.add_hline(y=0, line=dict(color=T["sumbu"], width=1.3), layer="below")
    for teks, a, b, warna in (("Booking tinggi, memburuk", 1, 1, GELAP), ("Booking rendah, memburuk", 0, 1, "#7d5200"), ("Booking tinggi, terjaga", 1, 0, "#00786e"), ("Booking rendah, terjaga", 0, 0, T["tinta2"])):
        fig.add_annotation(text=f"<b>{teks.replace(', ', ',<br>') if sempit and not a else teks}</b>", align="right" if a else "left", x=a, y=b, xref="paper", yref="paper", xanchor="right" if a else "left", yanchor="top" if b else "bottom", xshift=-6 if a else 6, yshift=-3 if b else 3,
                           showarrow=False, font=dict(size=12.5, color=warna))
    fig.add_annotation(text=f"{nama_batas}: Rp {angka(batas, d)} M", x=batas, y=1, yref="paper", yanchor="bottom", showarrow=False, font=dict(size=12, color=T["tinta2"]))
    fig.update_xaxes(title=dict(text=judul_x, standoff=10, font=dict(size=12.5)), range=[x0, x1], showgrid=False, tickformat=",~f", nticks=8, tickvals=None)
    fig.update_yaxes(title=dict(text=judul_y, standoff=12, font=dict(size=12.5)), range=[y0, y1], nticks=7, tickformat=",~f")
    fig.update_layout(margin=dict(t=30, r=14))
    return fig
