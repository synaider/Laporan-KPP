"""Komponen tampilan yang dipakai berulang + pengaturan data aktif dan filter."""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import streamlit as st

import kpp_analisis as A
import kpp_data as D
import kpp_grafik as G
import kpp_ppt as P
from kpp_analisis import ada, lbl, pct, tanda

ss = st.session_state
STATUS = {"baik": ("✓", "Baik"), "waspada": ("!", "Waspada"), "kritis": ("✕", "Perlu tindakan"), "info": ("i", "Catatan"), "usul": ("+", "Usulan")}
WARNA = dict(kanvas="#ffffff", panel="#ffffff", lembut="#f7f9f9", garis="#e0e6e7", tinta="#15292c", tinta2="#54696d", pilih="#e3f1ef",
             baik="#008f83", waspada="#f2b233", kritis="#d1493f", info="#6b8286", usul="#00594f", **{
                 "pilih-teks": "#0a5650", "pilih-garis": "#008f83", "baik-t": "#00786e", "waspada-t": "#7d5200", "kritis-t": "#a8322a", "info-t": "#4a6165", "usul-t": "#00594f"})
LAMBANG = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 28'%3E%3Cpath d='M14 2 27 12v14H1V12z' fill='%23f2b233'/%3E"
           "%3Cpath d='M7 22v-5M14 22V11M21 22v-8' stroke='%230c2f33' stroke-width='3.4' stroke-linecap='round'/%3E%3C/svg%3E")
FILTER = [("Regional", "Regional"), ("Area", "Area"), ("Outlet", "Outlet"), ("Plafond", "Ticket size"),
          ("Nasabah", "Jenis nasabah"), ("Sektor", "Sektor ekonomi")]
RENTANG = {6: "6 bulan terakhir", 12: "12 bulan terakhir", 24: "24 bulan terakhir (2 tahun)", 36: "36 bulan terakhir (3 tahun)",
           "tahun": "Tahun berjalan", "semua": "Semua bulan", "pilih": "Pilih sendiri"}
BERKAS_KUOTA = Path(__file__).parent / "kuota_tersimpan.json"
KUOTA_AWAL = {2026: 1850.0}          # Rp miliar, dari siaran pers BSI 2 Des 2026 (lihat halaman Tentang KPP)


def _muat_kuota() -> dict:
    """Kuota per tahun: bawaan + yang pernah diisi pengguna (disimpan di folder aplikasi)."""
    try:
        return KUOTA_AWAL | {int(t): float(v) for t, v in json.loads(BERKAS_KUOTA.read_text()).items()}
    except (OSError, ValueError):
        return dict(KUOTA_AWAL)


def _simpan_kuota(th):
    ss.kuota[th] = ss[f"p_kuota_{th}"]
    try:
        BERKAS_KUOTA.write_text(json.dumps(ss.kuota, indent=1))
    except OSError:
        pass                                                # folder tidak bisa ditulis: tetap berlaku selama aplikasi terbuka


# ------------------------------------------------------------------ komponen
def pasang_gaya():
    """Warna + gaya.css + skrip.js. Dipanggil sekali di awal tiap render."""
    G.pakai_rona("porto")
    ss["_no_panel"] = 0
    var = "".join(f"--{k}:{v};" for k, v in WARNA.items())
    folder = Path(__file__).parent
    st.html(f"<style>:root{{{var}--lambang:url(\"{LAMBANG}\");}}{(folder / 'gaya.css').read_text(encoding='utf-8')}</style>")
    st.html(f"<script>{(folder / 'skrip.js').read_text(encoding='utf-8')}</script>", unsafe_allow_javascript=True)


def _html(isi):
    st.markdown(isi, unsafe_allow_html=True)


def _tebal(t):
    """Teks aman untuk HTML; **tebal** tetap jadi tebal."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(str(t)))


def wadah(nama=None, **k):
    """Panel isi."""
    ss["_no_panel"] = ss.get("_no_panel", 0) + 1
    return st.container(border=True, key=f"panel_{nama or ss['_no_panel']}", **k)


def grafik(fig, key, judul=None, ket=None, **k):
    """Grafik; kalau `judul` diisi, baris judul dan tombol PPT ikut digambar."""
    if judul:
        P.kepala(judul, key, fig, ket=ket)
    return st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False, "locale": "id"}, **k)


def interpretasi(poin, judul="Interpretasi", usulan=False):
    if not poin:
        return
    baris = ""
    for s, t in poin:
        s = "usul" if usulan and s == "info" else s
        lambang, nama = STATUS[s]
        baris += f'<div class="poin s-{s}"><div class="tanda" aria-hidden="true">{lambang}</div><div class="teks"><span class="status">{nama}.</span>{_tebal(t)}</div></div>'
    _html(f'<div class="baca">{f"""<div class="kop">{escape(judul)}</div>""" if judul else ""}{baris}</div>')


def susun(df, persen=(), bulat=(), total=False, baris="", baris_bulat=(), satuan="Rp M"):
    """DataFrame angka menjadi P.Tabel berformat Indonesia (titik ribuan, koma desimal)."""
    d = df.copy()
    d.columns = [lbl(c) if isinstance(c, pd.Timestamp) else str(c) for c in d.columns]
    d.index = [lbl(i) if isinstance(i, pd.Timestamp) else str(i) for i in d.index]
    f = {c: pct if c in persen else A.bulat if c in bulat else A.angka for c in d.columns}
    khusus = set(baris_bulat)
    out = pd.DataFrame({c: [(A.bulat if i in khusus and c not in persen else f[c])(v) for i, v in zip(d.index, d[c])] for c in d.columns}, index=d.index, dtype=object)
    out.insert(0, baris or " ", d.index.astype(object), allow_duplicates=True)
    kaki = None
    if total:
        s = d.sum(numeric_only=True)
        s[[c for c in persen if c in d]] = np.nan
        for k, v in (total if isinstance(total, dict) else {}).items():
            s[k] = v
        kaki = ["Total", *(f[c](s[c]) for c in d.columns)]
    return P.Tabel(out, teks=[0], total=kaki, satuan=satuan)


def pasang_tabel(t: P.Tabel, key, judul=None, ket=None, tinggi=None):
    """Tampilkan P.Tabel. Yang barisnya sangat banyak memakai tabel bawaan Streamlit supaya tetap ringan."""
    if judul:
        P.kepala(judul, key, tab=t, ket=ket)
    if len(t) <= P.MAKS_HTML:
        return t.html(tinggi or (640 if len(t) > 26 else None))
    d = t.d.copy()
    d.columns = t.kolom
    if t.total:
        d.loc["Total"] = t.total
    ruang = {n: int(min(230, max(P.lebar_teks(n), *(P.lebar_teks(v) for v in d[n].head(400))) * 14 + 22)) for n in t.kolom}
    st.dataframe(d, width="stretch", height=tinggi or 600, key=key, hide_index=True, lazy=False,
                 column_config={n: st.column_config.TextColumn(width=ruang[n], pinned=j == 0, alignment="left" if j in t.teks else "right") for j, n in enumerate(t.kolom)})


def tabel(df, key=None, judul=None, ket=None, tinggi=None, **k):
    pasang_tabel(susun(df, **k), key, judul, ket, tinggi)


def pilih_mode() -> bool:
    """Tombol Angka asli / Persen. Pilihannya diingat saat pindah halaman. True = persen."""
    return st.segmented_control("Tampilkan grafik sebagai", ["Angka asli", "Persen"], default="Angka asli", key="mode", required=True, persist_state="session",
                                help="Mengubah ukuran batang dan garis di grafik. Label dan tabel selalu memuat angka dan persennya.") == "Persen"


def _kartu_ro(p):
    def label(x):
        return "".join(f'<span class="lekat{"" if penting else " redup"}">{escape(t)}</span>' for t, penting in x)
    e = escape
    atas = (f'<div class="atas"><div><div class="nama">{e(str(p["ro"]))}</div><div class="sub">{e(p["sub"])}</div>'
            + (f'<div class="tempel" style="display:flex;gap:.3rem;margin-top:.35rem">{label(p["lekat"])}</div>' if p["lekat"] else "") + f'</div><div class="besar">{p["nilai"]}</div></div>')
    unit = "".join(f'<div class="unit"><div class="n">{e(str(u["nama"]))}</div><div class="v">{u["nilai"]}</div>'
                   f'<div class="k">{e(str(u["area"]) + ", " if u["area"] else "")}{u["akun"]}</div><div class="p">{e(u["persen"])}</div>'
                   + (f'<div class="tempel">{label(u["lekat"])}</div>' if u["lekat"] else "") +
                   f'<div class="batang"><i style="width:{u["porsi"]:.0f}%"></i></div></div>' for u in p["unit"])
    sisa = f'<div class="sisa">dan {p["sisa"]} {p["tingkat"].lower()} lain, lihat tabel</div>' if p["sisa"] > 0 else ""
    return f'<div class="ro">{atas}{unit}{sisa}</div>'


def keterangan(poin, judul="Di mana kejadiannya", buka=6, rona="kol2"):
    """Kartu per regional dari kpp_narasi.siapa()."""
    if not poin:
        return
    if judul:
        st.markdown(f"**{judul}**")
    warna = G.RONA[rona]

    def grid(x):
        _html(f'<div class="kena" style="--rona:{warna}">{"".join(map(_kartu_ro, x))}</div>')
    grid(poin[:buka])
    if len(poin) > buka:
        with st.expander(f"Lihat {len(poin) - buka} regional lain"):
            grid(poin[buka:])


def tabel_rinci(d, persen=(), bulat=(), key=None, maks=2000, tinggi=None, judul=None):
    """Tabel campuran teks dan angka. Yang tampil dibatasi, unduhannya tetap lengkap."""
    x = d.head(maks)
    teks = [j for j, c in enumerate(x.columns) if not pd.api.types.is_numeric_dtype(x[c])]
    f = [str if j in teks else pct if c in persen else A.bulat if c in bulat else A.angka for j, c in enumerate(x.columns)]
    isi = pd.DataFrame({c: [g(v) for v in x[c]] for c, g in zip(x.columns, f)}, dtype=object)
    pasang_tabel(P.Tabel(isi, teks=teks), key, judul, tinggi=tinggi)
    if len(d) > maks:
        st.caption(f"Menampilkan {A.bulat(maks)} dari {A.bulat(len(d))} baris. Unduh untuk melihat semuanya.")


def unduh(d, nama, key):
    """Tombol unduh Excel; filenya baru dibuat saat diklik."""
    def buat():
        import io
        b = io.BytesIO()
        with pd.ExcelWriter(b, engine="xlsxwriter", datetime_format="dd/mm/yyyy") as w:
            d.to_excel(w, index=False, sheet_name="Data")
            sh = w.sheets["Data"]
            sh.freeze_panes(1, 0)
            sh.autofilter(0, 0, len(d), len(d.columns) - 1)
            for i, c in enumerate(d.columns):
                sh.set_column(i, i, min(45, max([len(str(c))] + [len(str(v)) for v in d[c].head(200)]) + 2))
        return b.getvalue()
    st.download_button("Unduh daftar (Excel)", buat, ("CONTOH_" if ss.get("contoh") else "") + nama + ".xlsx", icon=":material/download:", key=key, on_click="ignore",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def kartu(judul, fig=None, isi_tabel=None, poin=None, key="", ket=None, kanan=None, rata=True, **opsi_tabel):
    """Kartu standar: judul, tab Grafik/Tabel, lalu interpretasi."""
    hasil = None
    isi_tabel = susun(isi_tabel, **opsi_tabel) if isi_tabel is not None else None
    with wadah(key or None, height="stretch" if rata else "content"):
        P.kepala(judul, key, fig, isi_tabel, ket)
        if fig is not None and isi_tabel is not None:
            a, b = st.tabs(["Grafik", "Tabel"])
            with a:
                hasil = grafik(fig, key, **(kanan or {}))
            with b:
                pasang_tabel(isi_tabel, f"t_{key}")
        elif fig is not None:
            hasil = grafik(fig, key, **(kanan or {}))
        elif isi_tabel is not None:
            pasang_tabel(isi_tabel, f"t_{key}")
        interpretasi(poin)
    return hasil


def delta(d, kode, nominal=None):
    """Teks delta untuk kartu angka, mis. '+5,1% MoM'."""
    if d is None or not len(d):
        return None
    v = d["Selisih"].iloc[0] if nominal else d["%"].iloc[0]
    if not ada(v):
        return None
    return f"{tanda(v, nominal) if nominal else tanda(v, pct, d=1)} {kode}"


def judul_halaman(judul, k=None, ket=""):
    """Kepala halaman: judul, keterangan, posisi, dan filter yang aktif."""
    ss["_ket_ppt"] = f"Posisi {lbl(k.posisi)}. {k.teks_filter}." if k is not None else ""
    cip = "" if k is None else f'<div class="cip"><span class="utama">Posisi {lbl(k.posisi)}</span>' + "".join(f"<span>{escape(t)}</span>" for t in k.teks_filter.split("; ")) + "</div>"
    _html(f'<div class="kepala"><div><div class="judul" role="heading" aria-level="1">{escape(judul)}</div>' + (f'<div class="ket">{escape(ket)}</div>' if ket else "") + f"</div>{cip}</div>")
    if k is not None and ss.get("contoh"):
        _html('<div class="simulasi"><b>Data contoh (simulasi).</b> Total per RO, plafond, dan bulan disamakan dengan pivot, tetapi baris rincinya acak. Jangan dikutip untuk laporan.</div>')


def tanpa_data(jenis="Portofolio atau Booking KPP"):
    st.info(f"Data {jenis} belum ada. Upload dulu di halaman **Upload & Cek Data**.", icon=":material/upload_file:")


# ------------------------------------------------------------------ data aktif
def pasang_data(porto: D.Dataset | None, booking: D.Dataset | None, contoh=False):
    ss.porto, ss.booking, ss.contoh = porto, booking, contoh
    ss.versi = ss.get("versi", 0) + 1
    for k in [k for k in ss if str(k).startswith("f_")]:
        del ss[k]


def bulan_tersedia():
    b = set()
    for d in (ss.get("porto"), ss.get("booking")):
        if d is not None:
            b |= set(pd.DatetimeIndex(d.df["Bulan"].unique()))
    return sorted(b, reverse=True)


def _opsi(kol, batas: dict):
    """Isi pilihan filter; Area mengikuti Regional, Outlet mengikuti Area."""
    out = set()
    for d in (ss.get("porto"), ss.get("booking")):
        if d is None:
            continue
        x = d.df[kol]
        if batas:
            m = np.ones(len(d.df), bool)
            for c, v in batas.items():
                m &= d.df[c].isin(v).to_numpy()
            x = x[m]
        out |= set(x.cat.categories[np.unique(x.cat.codes.to_numpy())[np.unique(x.cat.codes.to_numpy()) >= 0]])
    return sorted(out)


def panel_samping():
    """Filter + pengaturan. Selalu dirender supaya pilihannya tidak hilang saat pindah halaman."""
    sb = st.sidebar
    if ss.get("porto") is None and ss.get("booking") is None:
        return
    with sb:
        st.markdown("#### Filter")
        bln = bulan_tersedia()
        acuan = ss.porto if ss.porto is not None else ss.booking
        if "f_posisi" not in ss:
            ss.f_posisi = pd.Timestamp(acuan.df["Bulan"].max())
        st.selectbox("Posisi data (per akhir bulan)", bln, key="f_posisi", format_func=lbl,
                     help="Bulan yang sedang dilihat. Semua angka dihitung per bulan ini, dan data sesudahnya diabaikan. "
                          "Contoh: pilih Okt 26, maka OS adalah posisi akhir Oktober, MoM dibanding September, YTD dari Januari sampai Oktober.")
        batas = {}
        for kol, nama in FILTER:
            kunci = f"f_{kol}"
            opsi = _opsi(kol, {c: v for c, v in batas.items() if c in ("Regional", "Area")} if kol in ("Area", "Outlet") else {})
            if kunci in ss:
                ss[kunci] = [v for v in ss[kunci] if v in opsi]
            pilih = st.multiselect(nama, opsi, key=kunci, placeholder="Semua", format_func=A.nama_plafond if kol == "Plafond" else str)
            if pilih:
                batas[kol] = pilih
        st.selectbox("Rentang grafik tren", list(RENTANG), index=1, key="f_rentang", format_func=RENTANG.get,
                     help="Seberapa jauh ke belakang grafik tren ditampilkan, dihitung mundur dari Posisi data. Tidak mengubah angka MoM, YTD, atau YoY.")
        mulai = [b for b in sorted(bln) if b <= ss.f_posisi]
        if ss.f_rentang == "pilih":
            if ss.get("f_mulai") not in mulai:
                ss.f_mulai = mulai[0]
            st.selectbox("Mulai dari bulan", mulai, key="f_mulai", format_func=lbl)
        st.caption(f"Data tersedia {lbl(min(bln))} sampai {lbl(max(bln))} ({len(bln)} bulan).")
        if batas and st.button("Hapus semua filter", icon=":material/filter_alt_off:", width="stretch", on_click=_reset):
            pass
        with st.expander("Kuota & batas pantau", icon=":material/tune:"):
            th = ss.f_posisi.year
            if "kuota" not in ss:
                ss.kuota = _muat_kuota()
            if f"p_kuota_{th}" not in ss:
                ss[f"p_kuota_{th}"] = ss.kuota.get(th, 0.0)
            st.number_input(f"Kuota KPP {th} (Rp miliar)", min_value=0.0, step=50.0, key=f"p_kuota_{th}", format="%.2f", on_change=_simpan_kuota, args=(th,),
                            help="Mengikuti tahun di Posisi data. Isi sekali per tahun, nilainya tersimpan.")
            st.number_input("Batas NPF (%)", 0.1, 100.0, 5.0, .5, key="p_npf", help="5% adalah batas umum pengawasan OJK untuk rasio pembiayaan bermasalah.")
            st.number_input("Batas Kol 2 (%)", 0.1, 100.0, 3.0, .5, key="p_kol2", help="Asumsi awal. Ganti sesuai batas internal.")
            st.number_input("Batas FAR (%)", 0.1, 100.0, 5.0, .5, key="p_far", help="Asumsi awal. Ganti sesuai batas internal.")
            st.caption("Batas ini menentukan label Baik, Waspada, dan Perlu tindakan di bagian interpretasi.")


def _reset():
    for kol, _ in FILTER:
        ss[f"f_{kol}"] = []


def konteks() -> SimpleNamespace | None:
    """Data yang sudah difilter dan dipotong sampai posisi terpilih."""
    pf, bk = ss.get("porto"), ss.get("booking")
    if pf is None and bk is None:
        return None
    pilih = {kol: tuple(ss.get(f"f_{kol}") or ()) for kol, _ in FILTER}
    posisi = pd.Timestamp(ss.f_posisi)
    tanda_ = (ss.versi, posisi, tuple(pilih.items()))
    if ss.get("_tanda") != tanda_:
        def saring(df, dasar):
            m = (df["Bulan"] <= posisi).to_numpy() & dasar
            for c, v in pilih.items():
                if v:
                    m &= df[c].isin(v).to_numpy()
            return df[m]
        ss._bk = saring(bk.df, np.ones(len(bk.df), bool)) if bk is not None else None
        ss._pf = saring(pf.df, pf.df["Dipakai"].to_numpy()) if pf is not None else None
        ss._tanda = tanda_
    awal = min(d.df["Bulan"].min() for d in (pf, bk) if d is not None)
    semua = A.rentang_bulan(awal, posisi)
    n = ss.get("f_rentang", 12)
    tren = {"semua": semua, "tahun": semua[semua.year == posisi.year], "pilih": semua[semua >= pd.Timestamp(ss.get("f_mulai") or awal)]}.get(n)
    tren = semua[-n:] if tren is None else tren
    aktif = {c: v for c, v in pilih.items() if v}
    nama = dict(FILTER)
    teks = "; ".join(f"{nama[c]}: {', '.join(A.nama_plafond(x) if c == 'Plafond' else str(x) for x in v) if len(v) <= 2 else f'{len(v)} dipilih'}" for c, v in aktif.items()) or "Nasional, semua segmen"
    k = SimpleNamespace(
        bk=ss._bk, pf=ss._pf, posisi=posisi, semua=semua, bulan=tren, difilter=bool(aktif), teks_filter=teks, tahun=posisi.year,
        bk_nas=bk.df if bk is not None else None, awal_bk=bk.df["Bulan"].min() if bk is not None else None,
        bulan_pf=pd.DatetimeIndex(pf.df["Bulan"].unique()) if pf is not None else pd.DatetimeIndex([]),
        batas={"NPF": ss.get("p_npf", 5.0), "Kol2": ss.get("p_kol2", 3.0), "FAR": ss.get("p_far", 5.0)},
        kuota=ss.get("kuota", KUOTA_AWAL).get(posisi.year, 0.0))
    k.ada_bk = k.bk is not None
    k.ada_pf = k.pf is not None and posisi in k.bulan_pf
    if k.ada_pf:
        k.pos = k.pf[k.pf["Bulan"] == posisi]
        k.dp = A.deret_porto(k.pf, semua, k.bulan_pf)
        k.bp = A.banding_porto(k.pf, posisi, k.bulan_pf)
    if k.ada_bk:
        k.db = A.deret_booking(k.bk, semua)
        k.bb, k.potong = A.banding_booking(k.bk, posisi, k.awal_bk, bk_acuan=k.bk_nas)
        k.u = A.utilisasi(k.bk_nas, posisi, k.kuota)
    return k
