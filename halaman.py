"""Isi tiap halaman. Urutannya mengikuti papan tulis."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import kpp_analisis as A
import kpp_data as D
import kpp_grafik as G
import kpp_laporan as L
import kpp_narasi as N
from kpp_analisis import ada, angka, bulat, lbl, nama_plafond, pct, rp, tanda
from kpp_ppt import Tabel, kepala
from tampilan import (delta, grafik, interpretasi, judul_halaman, kartu, keterangan, konteks, pasang_data, pasang_tabel, pilih_mode, ss, susun, tabel,
                      tabel_rinci, tanpa_data, unduh, wadah)

FOLDER = Path(__file__).parent
DIM = {"Regional": "Regional", "Area": "Area", "Outlet": "Outlet", "Ticket size": "Plafond", "Jenis nasabah": "Nasabah", "Sektor ekonomi": "Sektor"}


HAL = {}                    # diisi app.py: tujuan tautan antar halaman


def _porsi(s):
    return A.bagi(s, pd.Series(s.sum(), index=s.index))


RONA_M = {"NPF": "npf", "Kol2": "kol2", "DPD30": "dpd", "FAR": "far"}          # warna tiap ukuran kualitas
RONA_J = {"Kol 1 → Kol 2": "kol2", "Kol 2A → 2B": "dpd", "Kol 2B → 2C": "dpd", "Kol 2C → NPF": "npf", "Semua penurunan": "npf", "Membaik": "porto"}


def _os_ro(k):
    return k.pos.groupby("Regional", observed=True)["OS"].sum().to_dict()


def _judul(teks, persen, satuan="Rp M"):
    return f"{teks} ({'%' if persen else satuan})"


def _plaf(x):
    x = x.copy()
    x.index = [nama_plafond(i) for i in x.index]
    return x


# =================================================================== 1. UPLOAD
def _baca(berkas, kotak):
    simpanan = ss.setdefault("_berkas", {})
    if berkas.file_id not in simpanan:
        info = kotak.empty()
        info.info(f"Membaca {berkas.name} …")
        try:
            simpanan[berkas.file_id] = D.baca_file(berkas.getvalue(), berkas.name, lambda n: info.info(f"Membaca {berkas.name}: {bulat(n)} baris …"))
        finally:
            info.empty()
    return simpanan[berkas.file_id]


def _proses(f_porto, f_booking):
    id_ = tuple(sorted(f.file_id for f in f_porto)) + ("|",) + tuple(sorted(f.file_id for f in f_booking))
    if ss.get("_terakhir") == id_:
        return
    kotak = st.container()
    try:
        a = [(f.name, _baca(f, kotak)) for f in f_porto]
        b = [(f.name, _baca(f, kotak)) for f in f_booking]
        hasil = {}
        for jenis, utama, cadangan in (("porto", a, b), ("booking", b, a)):
            # kotak yang sesuai didahulukan; kalau kosong, ambil dari file di kotak satunya (file gabungan / tertukar)
            isi = [(n, h[jenis]) for n, h in utama if jenis in h] or [(n, h[jenis]) for n, h in cadangan if jenis in h]
            hasil[jenis] = D.siapkan(jenis, [h for _, h in isi], [n for n, _ in isi]) if isi else None
        pasang_data(hasil["porto"], hasil["booking"])
        ss._terakhir = id_
        aktif = {f.file_id for f in [*f_porto, *f_booking]}
        ss._berkas = {k: v for k, v in ss._berkas.items() if k in aktif}
        st.rerun()
    except D.DataError as e:
        st.error(str(e), icon=":material/error:")


def _contoh():
    f = FOLDER / "contoh_data" / "CONTOH_Gabungan.xlsx"
    h = D.baca_file(f.read_bytes(), f.name)
    pasang_data(D.siapkan("porto", [h["porto"]], [f.name]), D.siapkan("booking", [h["booking"]], [f.name]), contoh=True)
    ss._terakhir = None


def _hapus():
    pasang_data(None, None)
    ss._berkas, ss._terakhir = {}, None
    ss.nomor_unggah = ss.get("nomor_unggah", 0) + 1


def upload():
    judul_halaman("Upload & Cek Data", ket="Upload Excel, cek isinya di tabel, lalu buka halaman analisis di panel kiri.")
    n = ss.get("nomor_unggah", 0)
    tipe = ["xlsx", "xlsb", "xlsm", "xls", "csv"]
    GABUNG, PISAH = "Satu file gabungan", "Dua file terpisah"
    mode = st.segmented_control("Bentuk file Excel kamu", [GABUNG, PISAH], default=GABUNG, key="v_mode") or GABUNG
    if mode == GABUNG:
        with wadah():
            st.markdown("##### File gabungan (Portofolio + Booking KPP)")
            f1 = st.file_uploader("Satu Excel yang berisi sheet Portofolio dan sheet Booking KPP", tipe, accept_multiple_files=True, key=f"u_gabung_{n}")
            st.caption("Kedua sheet dikenali otomatis dari judul kolomnya. Sheet lain seperti Pivot Portofolio, Pivot Booking KPP, dan Sheet1 dilewati, jadi tidak perlu dihapus.")
        f2 = []
    else:
        a, b = st.columns(2)
        with a, wadah():
            st.markdown("##### Portofolio")
            f1 = st.file_uploader("Kolom penanda: OSPSAK_M, KolCIF, Flag_DPD", tipe, accept_multiple_files=True, key=f"u_porto_{n}")
        with b, wadah():
            st.markdown("##### Booking KPP")
            f2 = st.file_uploader("Kolom penanda: Cair_M, Kelompok_Pencairan", tipe, accept_multiple_files=True, key=f"u_book_{n}")
        st.caption("Data yang dipecah per bulan bisa diupload beberapa file sekaligus di kotak yang sama.")
    if f1 or f2:
        _proses(f1, f2)

    pf, bk = ss.get("porto"), ss.get("booking")
    if pf is None and bk is None:
        st.button("Coba dengan data contoh", icon=":material/science:", on_click=_contoh, type="primary")
        return
    x, y = st.columns([5, 1], vertical_alignment="center")
    if ss.get("contoh"):
        x.warning("Sedang memakai **data contoh (simulasi)**. Upload file asli untuk menggantinya.", icon=":material/science:")
    else:
        x.success("Data siap. " + "; ".join(f"{D.NAMA[d.jenis]}: {', '.join(d.sumber)}" for d in (pf, bk) if d is not None), icon=":material/check_circle:")
    y.button("Hapus data", icon=":material/delete:", on_click=_hapus, width="stretch")
    if pf is None or bk is None:
        st.info(f"Data {'Portofolio' if pf is None else 'Booking KPP'} belum ada. Halaman yang membutuhkannya akan kosong dulu.", icon=":material/info:")
    if pf is not None and bk is not None and pf.df["Bulan"].max() != bk.df["Bulan"].max():
        st.warning(f"Bulan terakhir kedua data berbeda: Portofolio {lbl(pf.df['Bulan'].max())}, Booking {lbl(bk.df['Bulan'].max())}.", icon=":material/warning:")

    ada_ds = [d for d in (pf, bk) if d is not None]
    for tab, ds in zip(st.tabs([D.NAMA[d.jenis] for d in ada_ds]), ada_ds):
        with tab:
            _lihat(ds)


def _lihat(ds):
    df = ds.df
    nilai = "Cair" if ds.jenis == "booking" else "OS"
    bln = sorted(df["Bulan"].unique())
    c = st.columns(4)
    c[0].metric("Jumlah baris", bulat(len(df)), border=True, height="stretch")
    c[1].metric("Periode", f"{lbl(bln[0])} – {lbl(bln[-1])}", border=True, height="stretch")
    c[2].metric("Regional / Area / Outlet", " / ".join(bulat(df[k].nunique()) for k in ("Regional", "Area", "Outlet")), border=True, height="stretch")
    if ds.jenis == "booking":
        c[3].metric("Total Cair_M", rp(df["Cair"].sum()), border=True, height="stretch")
    else:
        c[3].metric(f"OSPSAK_M posisi {lbl(bln[-1])}", rp(df.loc[df["Dipakai"] & (df["Bulan"] == bln[-1]), "OS"].sum()), border=True, height="stretch")

    with wadah():
        st.markdown(f"##### Isi data {D.NAMA[ds.jenis]}")
        p, q, r = st.columns([1, 1, 2])
        b = p.selectbox("Bulan", [None, *bln[::-1]], format_func=lambda v: "Semua bulan" if v is None else lbl(v), key=f"l_bln_{ds.jenis}")
        ro = q.selectbox("Regional", [None, *df["Regional"].cat.categories], format_func=lambda v: "Semua regional" if v is None else v, key=f"l_ro_{ds.jenis}")
        cari = r.text_input("Cari outlet, area, atau sektor", key=f"l_cari_{ds.jenis}", placeholder="mis. Denpasar")
        m = np.ones(len(df), bool)
        if b is not None:
            m &= (df["Bulan"] == b).to_numpy()
        if ro is not None:
            m &= (df["Regional"] == ro).to_numpy()
        if cari.strip():
            z = np.zeros(len(df), bool)
            for k in ("Outlet", "Area", "Sektor"):
                kat = df[k].cat.categories
                z |= df[k].isin(kat[kat.astype(str).str.contains(cari.strip(), case=False, regex=False)]).to_numpy()
            m &= z
        lihat = ds.tampil if m.all() else ds.tampil[m]
        satuan = {"NoA": 0, "Cair": 6, "OS": 9, "CKPN": 9}
        conf = {"FicMisDate": st.column_config.DateColumn(format="DD/MM/YYYY")}
        for k, d in satuan.items():
            if k in D.SKEMA[ds.jenis]:
                conf[D.SKEMA[ds.jenis][k][0]] = st.column_config.NumberColumn(format="localized", step=1 if d == 0 else 10.0 ** -d)
        st.dataframe(lihat, height=480, width="stretch", hide_index=True, column_config=conf, key=f"l_tabel_{ds.jenis}")
        s = df.loc[m]
        st.caption(f"Menampilkan {bulat(len(s))} dari {bulat(len(df))} baris. Akun: {bulat(s['NoA'].sum())}. {D.SKEMA[ds.jenis][nilai][0]}: {angka(s[nilai].sum())}"
                   + (" (jumlah lintas bulan, bukan saldo; pilih satu bulan untuk melihat posisi)." if ds.jenis == "porto" and b is None else ".")
                   + " Klik judul kolom untuk mengurutkan, ikon di kanan atas tabel untuk mencari atau mengunduh.")

    a, b_ = st.columns([1, 1])
    with a, wadah():
        interpretasi(D.periksa(ds), "Hasil pemeriksaan otomatis")
    with b_, wadah():
        t = D.total_kontrol(ds)
        if ds.jenis == "booking":
            tabel(t.rename(columns={"NoA": "Akun", "Cair": "Cair (Rp M)"}), bulat=["Akun"], total=True, baris="Bulan", key="kontrol_b", judul=f"Total per bulan, {D.NAMA[ds.jenis]}", ket="Cocokkan dengan Grand Total di pivot.")
        else:
            tabel(t.rename(columns={"NoA": "Akun", "OS Kol2": "Kol 2", "OS NPF": "NPF", "OS FAR": "FAR"}), bulat=["Akun"], baris="Posisi", key="kontrol_p", judul=f"Total per bulan, {D.NAMA[ds.jenis]}", ket="Cocokkan dengan Grand Total di pivot.")


# =================================================================== 2. RINGKASAN
def _sari(k):
    """Bahan yang dipakai bersama oleh Ringkasan dan laporan Excel."""
    s = {}
    if k.ada_bk:
        for d in ("Regional", "Area", "Sektor", "Nasabah", "Plafond"):
            s[d] = k.bk.groupby(d, observed=True)["Cair"].sum()
        s["noa_plaf"] = k.bk.groupby("Plafond", observed=True)["NoA"].sum()
    if k.ada_pf:
        s["kual_ro"] = A.kualitas_per(k.pos, "Regional")
        s["rr"] = A.roll_rate(k.pf, k.semua, k.bulan_pf, "OS")
        s["rr_noa"] = A.roll_rate(k.pf, k.semua, k.bulan_pf, "NoA")
    if k.ada_bk and k.ada_pf:
        s["tiket"] = A.ticket_vs_kualitas(k.bk, k.pos)
        kini = k.dp.loc[k.posisi].copy()
        kini["NoA 2C"] = k.pos.loc[k.pos["Kol R"] == "2C", "NoA"].sum()
        s["langkah"] = N.langkah(s["Regional"], s["kual_ro"], s["tiket"], s["Sektor"], s["Nasabah"], k.u, kini, k.batas, k.tahun)
    return s


def ringkasan():
    k = konteks()
    if k is None:
        judul_halaman("Pemantauan KPP")
        return tanpa_data()
    judul_halaman("Pemantauan KPP", k, "Pertumbuhan, kualitas, dan langkah berikutnya untuk Kredit Program Perumahan.")
    persen = pilih_mode()
    s = _sari(k)
    n = 12
    c = st.columns(4)
    if k.ada_pf:
        p = k.dp.loc[k.posisi]
        c[0].metric("Outstanding", rp(p["OS"]), delta(k.bp["MoM / MTD"], "MoM"), border=True, height="stretch", chart_data=k.dp["OS"].tail(n).fillna(0).round(2).tolist(), chart_type="area")
        noa = A.banding_porto(k.pf, k.posisi, k.bulan_pf, "NoA")
        c[1].metric("Akun aktif", bulat(p["NoA"]), delta(noa["MoM / MTD"], "MoM"), border=True, height="stretch", chart_data=k.dp["NoA"].tail(n).fillna(0).tolist(), chart_type="area")
    if k.ada_bk:
        c[2].metric(f"Booking {lbl(k.posisi)}", rp(k.db["Cair"].iloc[-1]), delta(k.bb["MoM"], "MoM"), border=True, height="stretch", chart_data=k.db["Cair"].tail(n).round(2).tolist(), chart_type="bar")
        c[3].metric("Booking sejak awal", rp(k.db["Kumulatif"].iloc[-1]), f"{bulat(k.db['NoA'].sum())} akun", delta_color="off", delta_arrow="off", border=True, height="stretch",
                    chart_data=k.db["Kumulatif"].tail(n).round(2).tolist(), chart_type="area")
    c = st.columns(4)
    if k.ada_pf:
        for kol, nama in zip(c, ("Kol2", "NPF", "FAR")):
            r = k.dp[f"% {nama}"]
            beda = r.iloc[-1] - r.iloc[-2] if len(r) > 1 else np.nan
            stabil = not ada(beda) or abs(beda) < .005
            kol.metric(f"Rasio {'Kol 2' if nama == 'Kol2' else nama}", pct(r.iloc[-1]), "stabil MoM" if stabil else f"{tanda(beda)} poin MoM", delta_color="off" if stabil else "inverse", delta_arrow="off" if stabil else "auto", border=True, height="stretch",
                       help={"Kol2": "OS Kol 2 dibagi total OS", "NPF": "OS Kol 3, 4, 5 dibagi total OS (gross)", "FAR": "OS dengan Flag FAR dibagi total OS"}[nama])
    if k.ada_bk:
        c[3].metric(f"Utilisasi kuota {k.tahun}", pct(k.u["%"], 1), f"{rp(k.u['ytd'])} dari {rp(k.kuota)}" if k.kuota else None, delta_color="off", delta_arrow="off", border=True, height="stretch",
                    help="Selalu nasional, tidak ikut filter, karena kuota diberikan untuk bank secara total.")

    st.markdown("### Q1. Seberapa besar pertumbuhan dan penetrasi KPP?")
    a, b = st.columns(2)
    if k.ada_pf:
        with a:
            kartu("Outstanding (Rp M)", G.garis(k.dp["OS"].reindex(k.bulan)), key="r_os", poin=N.tren_os(k.dp, k.bp)[:3])
    if k.ada_bk:
        with b:
            kartu(_judul("Penetrasi per regional, booking sejak awal", persen), G.batang_dua(s["Regional"], _porsi(s["Regional"]), persen, sorot=3, tiap=22, tinggi=300, rona="booking"), key="r_ro", poin=N.wilayah(s["Regional"], "regional", 3))

    if k.ada_pf:
        st.markdown("### Q2. Apakah kualitasnya masih terjaga?")
        a, b = st.columns(2)
        with a:
            kartu(_judul("Kol 2" if not persen else "Rasio Kol 2 terhadap OS", persen), G.garis(k.dp["% Kol2" if persen else "OS Kol2"].reindex(k.bulan), "%" if persen else "Rp M", rona="kol2"), key="r_k2", poin=N.kualitas(k.dp, k.batas))
        with b:
            d = s["rr"]["Kol 1 → Kol 2"]["Rate" if persen else "Pindah"].reindex(k.bulan)
            kartu(_judul("Turun dari Kol 1 ke Kol 2", persen), G.garis(d, "%" if persen else "Rp M", rona="kol2"), key="r_rr", poin=N.roll(s["rr"], s["rr_noa"], k.posisi)[:1] + N.roll(s["rr"], s["rr_noa"], k.posisi)[-2:])
        if "monitor" in HAL:
            st.page_link(HAL["monitor"], label="Lihat regional, area, dan outlet mana yang kena di halaman Monitoring", icon=":material/arrow_forward:")
    if "langkah" in s:
        st.markdown("### Q3. Langkah apa yang selanjutnya dilakukan?")
        with wadah():
            interpretasi(s["langkah"], judul=None, usulan=True)
            st.caption("Usulan ini dibuat dari angka di data dan ikut berubah saat filter diganti. Tetap padukan dengan informasi lapangan.")
    _laporan(k, s)


# =================================================================== 3. PENYALURAN
def penyaluran():
    k = konteks()
    if k is None or not k.ada_bk:
        judul_halaman("Penyaluran")
        return tanpa_data("Booking KPP")
    G.pakai_rona("booking")
    judul_halaman("Penyaluran", k, "Ke mana KPP disalurkan: wilayah, nasabah, sektor, plafond, dan pemakaian kuota. Sumber: Booking KPP.")
    if k.bk.empty:
        return st.info("Tidak ada booking pada filter ini.")
    bb, u = k.bb, k.u
    c = st.columns(4)
    kini = {x: bb[x]["Kini"].iloc[0] for x in bb}
    c[0].metric(f"MTD {bb['MTD'].attrs['kini']}", rp(kini["MTD"]), delta(bb["MoM"], "MoM"), border=True, height="stretch")
    c[1].metric(f"QTD {bb['QTD'].attrs['kini']}", rp(kini["QTD"]), delta(bb["QTD"], "QoQ"), border=True, height="stretch", help="Dibanding jumlah bulan yang sama di triwulan sebelumnya.")
    yoy = delta(bb["YTD"], "YoY") if not bb["YTD"].attrs["catatan"] else None
    c[2].metric(f"YTD {bb['YTD'].attrs['kini']}", rp(kini["YTD"]), yoy, border=True, height="stretch", help=bb["YTD"].attrs["catatan"] or "Dibanding periode yang sama tahun lalu.")
    c[3].metric("Sejak awal program", rp(k.db["Kumulatif"].iloc[-1]), f"{bulat(k.db['NoA'].sum())} akun", delta_color="off", delta_arrow="off", border=True, height="stretch")
    if k.potong:
        st.caption(f"Bulan {lbl(k.posisi)} belum penuh. MoM dan YoY membandingkan tanggal yang sama di bulan pembanding.")

    per_ro = k.bk.groupby("Regional", observed=True)["Cair"].sum()

    st.markdown("### Tren")
    pakai = st.segmented_control("Ukuran", ["Nominal", "Jumlah akun", "Rata-rata per akun"], default="Nominal", key="v_booking", label_visibility="collapsed") or "Nominal"
    kol, sat, d = {"Nominal": ("Cair", "Rp M", 2), "Jumlah akun": ("NoA", "akun", 0), "Rata-rata per akun": ("Tiket", "Rp juta", 0)}[pakai]
    db = k.db.reindex(k.bulan)
    a, b = st.columns(2)
    with a:
        kartu(f"Booking per bulan ({sat})", G.kolom(db[kol], sat, d), db[["NoA", "Cair", "Tiket"]].rename(columns={"NoA": "Akun", "Cair": "Cair (Rp M)", "Tiket": "Rata-rata (Rp juta)"}),
              N.tren_booking(k.db, bb), "b_bln", bulat=["Akun"], baris="Bulan")
    with b:
        g = A.bagi(k.db["Cair"].diff(), k.db["Cair"].shift(1)).replace([np.inf, -np.inf], np.nan)
        t = pd.DataFrame({"Selisih (Rp M)": k.db["Cair"].diff(), "MoM %": g})
        if k.potong:                       # bulan berjalan: pakai perbandingan tanggal yang sama, seperti kartu MTD
            t.loc[k.posisi] = [bb["MoM"]["Selisih"].iloc[0], bb["MoM"]["%"].iloc[0]]
        t = t.reindex(k.bulan)
        kartu("Pertumbuhan booking MoM (%)", G.kolom_selisih(t["MoM %"], tinggi=300), t, [
            ("info", "Booking adalah arus bulanan, jadi naik turunnya lebih tajam daripada OS. Lihat arah beberapa bulan, bukan satu bulan saja.")], "b_mom", persen=["MoM %"], baris="Bulan")

    persen = pilih_mode()
    st.markdown("### Utilisasi kuota")
    y = k.bk_nas[(k.bk_nas["Bulan"].dt.year == k.tahun) & (k.bk_nas["Bulan"] <= k.posisi)].groupby("Bulan")["Cair"].sum()
    y = y.reindex(A.rentang_bulan(pd.Timestamp(k.tahun, 1, 31), k.posisi), fill_value=0.0)
    t = pd.DataFrame({"Booking": y, "Kumulatif": y.cumsum()})
    if k.kuota:
        t["Utilisasi %"] = t["Kumulatif"] / k.kuota * 100
    pk = persen and bool(k.kuota)
    kartu(_judul(f"Booking kumulatif {k.tahun} terhadap kuota nasional", pk), G.garis(t["Utilisasi %" if pk else "Kumulatif"], "%" if pk else "Rp M", batas=100.0 if pk else k.kuota or None, nama_batas="Kuota", tinggi=320), t, N.kuota(u, k.tahun), "b_kuota",
          ket="Tidak ikut filter, karena kuota berlaku untuk bank secara total." if k.difilter else None, persen=["Utilisasi %"], baris="Bulan")

    st.markdown("### Penetrasi wilayah")
    a, b = st.columns(2)
    with a:
        piv = A.pivot_tahun(k.bk, "Regional").sort_values("Total", ascending=False)
        ev = kartu(_judul("Booking: top 3 regional", persen), G.batang_dua(per_ro, _porsi(per_ro), persen, sorot=3), piv, N.wilayah(per_ro, "regional", 3), "b_ro",
                   ket="Klik salah satu batang untuk melihat area di regional itu.", kanan={"on_select": "rerun", "selection_mode": "points"},
                   persen=["Porsi %"], total={"Porsi %": 100.0}, baris="Regional")
    pilih_ro = [p.get("y") for p in ev.selection.points] if ev and ev.selection.points else []
    with b:
        x = k.bk[k.bk["Regional"].isin(pilih_ro)] if pilih_ro else k.bk
        per_area = x.groupby("Area", observed=True)["Cair"].sum()
        n = min(12, len(per_area))
        kartu(_judul("Booking: top 5 area", persen) + (f" di {pilih_ro[0]}" if pilih_ro else ""), G.batang_dua(per_area, _porsi(per_area), persen, maks=n, sorot=5),
              A.pivot_tahun(x, "Area").sort_values("Total", ascending=False), N.wilayah(per_area, "area", 5), "b_area",
              ket=f"Grafik memuat {n} area terbesar dari {len(per_area)}. Daftar lengkap di tab Tabel." if n < len(per_area) else None, persen=["Porsi %"], total={"Porsi %": 100.0}, baris="Area")
    a, b = st.columns(2)
    with a:
        o = k.bk[k.bk["Cair"] > 0].groupby("Bulan").agg(Outlet=("Outlet", "nunique"), Area=("Area", "nunique")).reindex(k.semua, fill_value=0)
        pernah = k.bk["Outlet"].nunique()
        kartu("Outlet yang booking tiap bulan", G.kolom(o["Outlet"].reindex(k.bulan), "outlet", 0), o.reindex(k.bulan), [
            ("info", f"{bulat(o['Outlet'].iloc[-1])} outlet booking di {lbl(k.posisi)}, dari {bulat(pernah)} outlet yang pernah menyalurkan KPP ({pct(o['Outlet'].iloc[-1] / pernah * 100, 0)}). "
                     "Outlet yang belum pernah menyalurkan tidak ada di data ini.")], "b_out", bulat=["Outlet", "Area"], baris="Bulan")
    with b:
        per_o = k.bk.groupby(["Outlet"], observed=True)[["NoA", "Cair"]].sum().sort_values("Cair", ascending=False)
        per_o["Porsi %"] = _porsi(per_o["Cair"])
        kartu(_judul("Booking: top 10 outlet", persen), G.batang_dua(per_o["Cair"], per_o["Porsi %"], persen, dp=2, maks=10, tinggi=300, tiap=24), per_o, None, "b_top_o", bulat=["NoA"], persen=["Porsi %"], baris="Outlet")

    st.markdown("### Profil nasabah")
    nas_ro = k.bk.groupby(["Regional", "Nasabah"], observed=True)["Cair"].sum().unstack(fill_value=0.0)
    nas_bln = k.bk.groupby(["Bulan", "Nasabah"], observed=True)["Cair"].sum().unstack(fill_value=0.0).reindex(k.bulan, fill_value=0.0)
    nas = k.bk.groupby("Nasabah", observed=True)["Cair"].sum()
    a, b = st.columns(2)
    with a:
        kartu(_judul("Existing to Bank dan New to Bank per bulan", persen), G.tumpuk(nas_bln, persen=persen), A.pivot_tahun(k.bk, "Nasabah"), N.nasabah(nas, nas_ro), "b_nas",
              persen=["Porsi %"], total={"Porsi %": 100.0}, baris="Nasabah")
    with b:
        atas = nas_ro.loc[per_ro.nlargest(3).index.intersection(nas_ro.index)]
        x = nas_ro.assign(Total=nas_ro.sum(axis=1)).sort_values("Total", ascending=False)
        area5 = k.bk.groupby(["Area", "Nasabah"], observed=True)["Cair"].sum().unstack(fill_value=0.0)
        area5 = area5.loc[area5.sum(axis=1).nlargest(5).index]
        kartu(_judul("Profil nasabah di top 3 regional", persen), G.tumpuk_datar(atas, persen=persen), x, None, "b_nas_ro", rata=False, total=True, baris="Regional")
        kartu(_judul("Profil nasabah di top 5 area", persen), G.tumpuk_datar(area5, persen=persen), area5.assign(Total=area5.sum(axis=1)), None, "b_nas_area", rata=False, total=True, baris="Area")

    st.markdown("### Sektor ekonomi dan plafond")
    a, b = st.columns(2)
    with a:
        sek = k.bk.groupby("Sektor", observed=True)["Cair"].sum()
        kartu(_judul("Booking per sektor ekonomi", persen), G.batang_dua(sek[sek > 0], _porsi(sek[sek > 0]), persen), A.pivot_tahun(k.bk, "Sektor").sort_values("Total", ascending=False), N.sektor(sek), "b_sek",
              persen=["Porsi %"], total={"Porsi %": 100.0}, baris="Sektor")
    with b:
        pl = k.bk.groupby("Plafond", observed=True)[["Cair", "NoA"]].sum()
        piv = A.pivot_tahun(k.bk, "Plafond")
        piv.insert(0, "Akun", pl["NoA"])
        kartu(_judul("Booking per plafond", persen), G.batang_dua(_plaf(pl["Cair"]), _plaf(_porsi(pl["Cair"])), persen, urut=False, tiap=44), _plaf(piv), N.plafond(pl["Cair"], pl["NoA"]), "b_plaf", rata=False,
              persen=["Porsi %"], bulat=["Akun"], total={"Porsi %": 100.0}, baris="Plafond")
        kartu(_judul("Akun booking per plafond", persen, "jumlah"), G.batang_dua(_plaf(pl["NoA"]), _plaf(_porsi(pl["NoA"])), persen, "akun", 0, urut=False, tiap=36), key="b_plaf_noa", rata=False)


# =================================================================== 4. PORTOFOLIO
def _perlu_pf(judul, k):
    judul_halaman(judul, k if k is not None and k.pf is not None else None)
    if k is None or k.pf is None:
        tanpa_data("Portofolio")
    elif not k.ada_pf:
        st.warning(f"Tidak ada posisi Portofolio untuk {lbl(k.posisi)}. Pilih posisi lain di panel kiri.")
    else:
        st.info("Tidak ada outstanding pada filter ini.")


SNAP = {"OS": "Outstanding (Rp M)", "NoA": "Akun aktif", "OS Kol2": "OS Kol 2 (Rp M)", "OS NPF": "OS NPF (Rp M)", "OS FAR": "OS FAR (Rp M)", "OS DPD30": "OS DPD lebih dari 30 (Rp M)", "CKPN": "CKPN (Rp M)"}


def _snapshot(k):
    brs = {}
    for kol, nama in SNAP.items():
        b = A.banding_porto(k.pf, k.posisi, k.bulan_pf, kol)
        r = {"Posisi": b["MoM / MTD"]["Kini"].iloc[0]}
        for kode, d in b.items():
            r[f"Δ {kode}"], r[f"{kode} %"] = d["Selisih"].iloc[0], d["%"].iloc[0]
        brs[nama] = r
    return pd.DataFrame(brs).T


def _snap_ro(k, dim="Regional"):
    q = A.kualitas_per(k.pos, dim)
    b = A.banding_porto(k.pf, k.posisi, k.bulan_pf, "OS", dim)
    t = pd.DataFrame({"Akun": q["NoA"], "OS": q["OS"], "Porsi %": A.bagi(q["OS"], pd.Series(q["OS"].sum(), index=q.index))})
    for kode in ("MoM / MTD", "YTD", "YoY"):
        t[f"Δ {kode}"], t[f"{kode} %"] = b[kode]["Selisih"], b[kode]["%"]
    for n in ("Kol2", "NPF", "FAR", "DPD30"):
        t[{"Kol2": "Kol 2", "DPD30": "DPD lebih dari 30"}.get(n, n) + " (Rp M)"] = q[f"OS {n}"]
        t[{"Kol2": "Kol 2", "DPD30": "DPD lebih dari 30"}.get(n, n) + " %"] = q[f"% {n}"]
    return t


def _total_snap(k, t):
    r = k.dp.loc[k.posisi]
    out = {"Porsi %": 100.0, "Kol 2 %": r["% Kol2"], "NPF %": r["% NPF"], "FAR %": r["% FAR"], "DPD lebih dari 30 %": r["% DPD30"]}
    for kode in ("MoM / MTD", "YTD", "YoY"):
        out[f"{kode} %"] = k.bp[kode]["%"].iloc[0]
        if not ada(k.bp[kode]["Selisih"].iloc[0]):
            out[f"Δ {kode}"] = np.nan
    return out


def portofolio():
    k = konteks()
    if k is None or not k.ada_pf or k.pos.empty:
        return _perlu_pf("Portofolio", k)
    judul_halaman("Portofolio", k, "Perkembangan saldo dan kualitasnya, nasional maupun per regional. Sumber: Portofolio.")
    p, bp = k.dp.loc[k.posisi], k.bp
    c = st.columns([1.25, 1.35, .7, .85, 1.05])
    c[0].metric("Outstanding", rp(p["OS"]), delta(bp["MoM / MTD"], "MoM"), border=True, height="stretch")
    c[1].metric("YTD", tanda(bp["YTD"]["Selisih"].iloc[0], rp), border=True, height="stretch", help=f"Kenaikan OS {bp['YTD'].attrs['ket']} ({bp['YTD'].attrs['lalu']}).")
    c[2].metric("YoY", tanda(bp["YoY"]["%"].iloc[0], pct, d=1) if ada(bp["YoY"]["%"].iloc[0]) else "n/a", border=True, height="stretch", help=bp["YoY"].attrs["catatan"] or bp["YoY"].attrs["ket"])
    c[3].metric("Akun aktif", bulat(p["NoA"]), border=True, height="stretch")
    c[4].metric("CKPN terhadap OS", pct(p["% CKPN"]), border=True, height="stretch")
    if bp["YoY"].attrs["catatan"]:
        st.caption(f"YoY belum tersedia ({bp['YoY'].attrs['catatan']}) dan akan terisi sendiri begitu datanya lengkap 12 bulan.")

    x, y = st.columns([1, 2])
    with x:
        lihat = st.segmented_control("Tampilan", ["Nasional", "Per regional"], default="Nasional", required=True, key="v_porto")
    with y:
        persen = pilih_mode()
    d = k.dp.reindex(k.bulan)
    if lihat == "Nasional":
        st.markdown("### Tren OS")
        a, b = st.columns(2)
        with a:
            kartu("Outstanding (Rp M)", G.garis(d["OS"]), d[["NoA", "OS", "CKPN"]].rename(columns={"NoA": "Akun"}), N.tren_os(k.dp, bp), "p_os", bulat=["Akun"], baris="Posisi")
        with b:
            kartu("Akun aktif", G.garis(d["NoA"], "akun", 0), key="p_noa", isi_tabel=d[["NoA"]].rename(columns={"NoA": "Akun"}), bulat=["Akun"], baris="Posisi")
        st.markdown("### Tren kualitas")
        c = st.columns(3)
        for kol, n, nama in zip(c, ("Kol2", "NPF", "FAR"), ("Kol 2", "NPF", "FAR")):
            with kol:
                kartu(_judul(f"Rasio {nama}" if persen else f"OS {nama}", persen), G.garis(d[f"% {n}" if persen else f"OS {n}"], "%" if persen else "Rp M", tinggi=260, rona=RONA_M[n]), d[[f"NoA {n}", f"OS {n}", f"% {n}"]].rename(columns={f"NoA {n}": "Akun", f"OS {n}": "OS (Rp M)", f"% {n}": "Rasio %"}),
                      key=f"p_{n}", bulat=["Akun"], persen=["Rasio %"], baris="Posisi")
        with wadah():
            interpretasi(N.kualitas(k.dp, k.batas), "Interpretasi kualitas")
            kode = A.MASALAH[st.segmented_control("Regional yang kena", list(A.MASALAH), default="Kol 2", required=True, key="v_kena")]
            kena, _ = A.daftar_masalah(k.pf, k.posisi, k.bulan_pf, kode, "Outlet")
            if kena.empty:
                st.markdown("Tidak ada kejadian pada posisi ini.")
            keterangan(N.siapa(kena, "Outlet", f"OS {kode}", f"NoA {kode}", f"% {kode}", "dari OS outlet", maks=3, basis_ro=_os_ro(k), dari_ro="dari OS regional"), buka=4, rona=RONA_M[kode])
            _tautan()
        st.markdown("### Tren pertumbuhan MoM")
        a, b = st.columns(2)
        with a:
            kartu("Pertumbuhan OS MoM (%)", G.kolom_selisih(d["MoM %"]), d[["Δ OS", "MoM %"]], key="p_mom", persen=["MoM %"], baris="Posisi")
        with b:
            kartu("Kenaikan OS MoM (Rp M)", G.kolom_selisih(d["Δ OS"], "Rp M"), key="p_dos", isi_tabel=d[["OS", "Δ OS"]], baris="Posisi")
        st.markdown(f"### Snapshot posisi {lbl(k.posisi)}")
        with wadah():
            t = _snapshot(k)
            tabel(t, persen=[c for c in t.columns if c.endswith("%")], baris="Ukuran", key="p_snap", judul=f"Snapshot nasional, posisi {lbl(k.posisi)}", baris_bulat=["Akun aktif"])
            st.caption("Δ = selisih nominal terhadap pembanding. Pembanding: " + "; ".join(f"{a} {b.attrs['ket']} ({b.attrs['lalu']})" for a, b in bp.items())
                       + ". Untuk saldo, MTD sama dengan MoM karena keduanya diukur dari akhir bulan lalu.")
    else:
        st.markdown("### Tren per regional")
        ukur = st.selectbox("Ukuran", ["Outstanding", "Kol 2", "NPF", "DPD lebih dari 30", "FAR", "Pertumbuhan MoM"], key="v_ro")
        os_ = A.pivot_bulan(k.pf, "Regional", "OS", k.semua)
        os_.loc[:, ~k.semua.isin(k.bulan_pf)] = np.nan
        sat = "%" if persen else "Rp M"
        if ukur == "Outstanding":
            x = os_ / os_.sum() * 100 if persen else os_
            nama = "Porsi outstanding per regional" if persen else "Outstanding per regional"
        elif ukur == "Pertumbuhan MoM":
            x = os_.diff(axis=1)
            x = x / os_.shift(1, axis=1).where(lambda v: v > 0) * 100 if persen else x
            nama = "Pertumbuhan OS MoM per regional"
        else:
            x = A.pivot_bulan(k.pf, "Regional", f"OS {A.MASALAH[ukur]}", k.semua)
            x = x / os_.where(os_ > 0) * 100 if persen else x.where(os_.notna())
            nama = f"{'Rasio' if persen else 'OS'} {ukur} per regional"
        x = x.reindex(columns=k.bulan)
        if ukur == "Pertumbuhan MoM":
            y = x.dropna(axis=1, how="all")
            kartu(_judul(nama, persen), G.peta_panas(y.clip(lower=0), sat, 1, label=y.shape[1] <= 14, maks=float(np.nanquantile(y.to_numpy(), .9)) if y.size else None), x, None, "p_ro_mom",
                  ket="Makin mencolok warnanya, makin tinggi. Warna dibatasi di persentil 90 supaya bulan-bulan awal tidak mendominasi; nilai negatif ditampilkan 0 di grafik dan nilai aslinya ada di tab Tabel.",
                  persen=[lbl(c) for c in x.columns] if persen else [], total=not persen, baris="Regional")
        else:
            sama = st.toggle("Samakan skala antar regional", value=True, key="v_skala", help="Aktif: besar kecilnya regional bisa dibandingkan. Nonaktif: pola tiap regional lebih terlihat.")
            kartu(_judul(nama, persen), G.panel(x, sat, sama=sama, rona=RONA_M.get(A.MASALAH.get(ukur), "porto")), x, None, "p_ro_panel", persen=[lbl(c) for c in x.columns] if persen else [], total=not persen, baris="Regional")
        st.markdown(f"### Snapshot per regional, posisi {lbl(k.posisi)}")
        t = _snap_ro(k)
        with wadah():
            tabel(t, persen=[c for c in t.columns if c.endswith("%")], bulat=["Akun"], total=_total_snap(k, t), baris="Regional", key="p_snap_ro", judul=f"Snapshot per regional, posisi {lbl(k.posisi)} (Rp M)")
        a, b = st.columns(2)
        q = A.kualitas_per(k.pos, "Regional")
        with a:
            kartu(_judul("Outstanding per regional", persen), G.batang_dua(q["OS"], _porsi(q["OS"]), persen, sorot=3), key="p_ro_os", poin=N.wilayah(q["OS"], "regional", 3)[:1])
        with b:
            kartu(_judul("Kol 2 per regional", persen), G.batang_dua(q["OS Kol2"], q["% Kol2"], persen, dp=2, rona="kol2"), key="p_ro_k2", poin=N.kualitas_wilayah(q, "regional"))
        with st.expander("Snapshot per area"):
            t = _snap_ro(k, "Area")
            tabel(t.sort_values("OS", ascending=False), persen=[c for c in t.columns if c.endswith("%")], bulat=["Akun"], baris="Area", key="p_snap_area", judul=f"Snapshot per area, posisi {lbl(k.posisi)} (Rp M)")


# =================================================================== 5. ROLL RATE
def rollrate():
    k = konteks()
    if k is None or not k.ada_pf or k.pos.empty:
        return _perlu_pf("Roll Rate", k)
    judul_halaman("Roll Rate", k, "Seberapa banyak pembiayaan yang turun kolektibilitas dari bulan ke bulan. Sumber: Portofolio.")
    x, y = st.columns([1, 2])
    with x:
        b = {"Nominal OS": "OS", "Jumlah akun": "NoA"}[st.segmented_control("Hitung menurut", ["Nominal OS", "Jumlah akun"], default="Nominal OS", required=True, key="v_basis")]
    with y:
        persen = pilih_mode()
    rr, noa = A.roll_rate(k.pf, k.semua, k.bulan_pf, b), A.roll_rate(k.pf, k.semua, k.bulan_pf, "NoA")
    st.caption("Rumus: downgrade ke bucket tujuan di bulan n ÷ saldo bucket asal di bulan n-1. Perpindahan dibaca dari KolCIF_BulanLalu ke KolCIF.")
    f, sat = (bulat, "akun") if b == "NoA" else (angka, "Rp M")
    alur = [a[0] for a in A.ALUR]
    c = st.columns(4)
    for kol, n in zip(c, alur):
        r, q = rr[n].loc[k.posisi], noa[n].loc[k.posisi]
        utama = (pct(r["Rate"]) if persen else rp(r["Pindah"]) if b == "OS" else f"{bulat(r['Pindah'])} akun") if ada(r["Rate"]) else "n/a"
        kol.metric(n, utama, (f"{bulat(q['Pindah'])} dari {bulat(q['Basis'])} akun" + ("" if persen else f" ({pct(r['Rate'])})")) if ada(q["Basis"]) else None,
                   delta_color="off", delta_arrow="off", border=True, height="stretch")
    for i in range(0, 4, 2):
        for kol, n in zip(st.columns(2), alur[i:i + 2]):
            d = rr[n].reindex(k.bulan)
            with kol:
                kartu(_judul(f"Roll rate {n}" if persen else f"Turun {n}", persen, sat), G.garis(d["Rate" if persen else "Pindah"], "%" if persen else sat, 2 if persen or b == "OS" else 0, tinggi=280, rona=RONA_J[n]), d.rename(columns={"Pindah": f"Downgrade ({sat})", "Basis": f"Saldo bulan lalu ({sat})", "Rate": "Roll rate %"}), key=f"rr_{n}",
                      persen=["Roll rate %"], bulat=[f"Downgrade ({sat})", f"Saldo bulan lalu ({sat})"] if b == "NoA" else [], baris="Bulan")
    with wadah():
        interpretasi(N.roll(rr, noa, k.posisi))
        pil = st.segmented_control("Siapa saja yang turun bulan ini", [*alur, "Semua penurunan"], default=alur[0], required=True, key="v_siapa_rr")
        t, _ = A.kejadian(k.pf, [k.posisi], k.bulan_pf, pil, "Outlet")
        if t.empty:
            st.markdown(f"Tidak ada kejadian {pil} di {lbl(k.posisi)}.")
        keterangan(N.siapa(t, "Outlet", "OS", "NoA", "% OS", "dari saldo asal", maks=4, basis_ro=t.attrs["basis_ro"], dari_ro="dari saldo asal regional"), rona=RONA_J[pil])
        _tautan()
    if st.toggle("Tampilkan keempat roll rate dalam satu grafik", key="v_gabung", help="Seperti sketsa di papan tulis."):
        kartu(_judul("Roll rate gabungan", persen, sat), G.banyak_garis(pd.DataFrame({n: rr[n]["Rate" if persen else "Pindah"] for n in alur}).reindex(k.bulan), "%" if persen else sat, 2 if persen or b == "OS" else 0, tinggi=460), key="rr_semua")

    st.markdown(f"### Perpindahan kolektibilitas {lbl(A.mundur(k.posisi, 1))} ke {lbl(k.posisi)}")
    a, c = st.columns(2)
    m, ps = A.matriks_migrasi(k.pf, k.posisi, k.bulan_pf, b)
    beri = lambda x: x.rename(index=lambda i: "Akun baru" if i == D.BARU else i if i == "NPF" else f"Kol {i}", columns=lambda i: i if i == "NPF" else f"Kol {i}")
    with a:
        if ps is None:
            st.info("Butuh posisi bulan sebelumnya.")
        else:
            isi = beri(ps) if persen else beri(m)
            puncak = float(m.drop(columns="1", errors="ignore").to_numpy().max(initial=0)) or None      # None = pakai nilai terbesar
            kartu(_judul("Ke mana saldo bulan lalu bergerak" if b == "OS" else "Ke mana akun bulan lalu bergerak", persen, sat),
                  G.peta_panas(isi, "%" if persen else sat, 1 if persen else 2 if b == "OS" else 0, sumbu_x="Bulan ini", sumbu_y="Bulan lalu", tiap=48, maks=100 if persen else puncak), beri(m), None, "rr_mat",
                  ket="Dibaca per baris. Kalau jumlah satu baris di bawah 100%, sisanya sudah diangsur atau lunas." if persen else "Dibaca per baris. Warna diukur dari kolom selain Kol 1, supaya perpindahan yang nilainya kecil tetap terlihat.", bulat=[f"Kol {x}" for x in A.URUT_KOL] + ["NPF"] if b == "NoA" else [], total=True, baris="Bulan lalu", satuan=sat)
    with c:
        per = {}
        for r, g in k.pf.groupby("Regional", observed=True):
            x = A.roll_rate(g, [k.posisi], k.bulan_pf, b)["Kol 1 → Kol 2"].iloc[0]
            per[r] = x
        t = pd.DataFrame(per).T
        poin = []
        if t["Rate"].max() > 0:
            i = t["Rate"].idxmax()
            poin = [("waspada", f"Aliran ke Kol 2 tertinggi di {i} ({pct(t.loc[i, 'Rate'])}). {int((t['Rate'] > 0).sum())} dari {len(t)} regional punya downgrade bulan ini.")]
        elif t["Rate"].notna().any():
            poin = [("baik", "Tidak ada downgrade dari Kol 1 bulan ini.")]
        kartu(_judul("Turun dari Kol 1 ke Kol 2 per regional", persen, sat), G.batang_dua(t["Pindah"].fillna(0), t["Rate"].fillna(0), persen, sat, 2 if b == "OS" else 0, dp=2, rona="kol2"), t.rename(columns={"Pindah": f"Downgrade ({sat})", "Basis": f"Kol 1 bulan lalu ({sat})", "Rate": "Roll rate %"}), poin, "rr_ro",
              persen=["Roll rate %"], baris="Regional")
    mut = k.pos[k.pos["Mutasi"].notna()].groupby("Mutasi", observed=True)[["NoA", "OS"]].sum()
    if len(mut):
        with st.expander("Rekap kolom Keterangan_Mutasi"):
            tabel(mut.rename(columns={"NoA": "Akun", "OS": "OS (Rp M)"}), bulat=["Akun"], total=True, baris="Keterangan_Mutasi", key="rr_mut", judul=f"Rekap Keterangan_Mutasi {lbl(k.posisi)}")


# =================================================================== 6. TICKET SIZE
def tiket():
    k = konteks()
    if k is None or not k.ada_pf or k.pos.empty:
        return _perlu_pf("Ticket Size vs Kualitas", k)
    judul_halaman("Ticket Size vs Kualitas", k, "Kelompok plafond mana yang paling berisiko.")
    x, y = st.columns([1, 2])
    menurut = x.selectbox("Bandingkan menurut", ["Ticket size", "Regional", "Area", "Jenis nasabah", "Sektor ekonomi"], key="v_tiket")
    with y:
        persen = pilih_mode()
    dim = DIM[menurut]
    pl = dim == "Plafond"
    bk = k.bk if k.ada_bk else k.pf.iloc[:0].assign(Cair=0.0)
    t = A.ticket_vs_kualitas(bk, k.pos, dim)
    x = _plaf(t) if pl else t.sort_values("OS", ascending=False)
    kol = {"NoA Cair": "NoA cair", "Cair": "Cair", "NoA Aktif": "NoA aktif", "OS": "OS", "OS Kol2": "Kol 2", "% Kol2": "Kol 2 %", "OS NPF": "NPF", "% NPF": "NPF %", "OS DPD30": "DPD lebih dari 30", "% DPD30": "DPD lebih dari 30 %",
           "OS FAR": "FAR", "% FAR": "FAR %"}
    v = x[list(kol)].rename(columns=kol)
    r = k.dp.loc[k.posisi]
    with wadah():
        tabel(v, persen=["Kol 2 %", "NPF %", "DPD lebih dari 30 %", "FAR %"], bulat=["NoA cair", "NoA aktif"], total={"Kol 2 %": r["% Kol2"], "NPF %": r["% NPF"], "DPD lebih dari 30 %": r["% DPD30"], "FAR %": r["% FAR"]}, baris=menurut, key="q_tab", judul=f"{menurut} dan kualitas, posisi {lbl(k.posisi)} (Rp M)")
        st.caption("NoA cair dan Cair diambil dari Booking KPP (kumulatif sampai posisi ini). Kolom lain dari Portofolio pada posisi ini. Keduanya disandingkan per kelompok, bukan digabung per baris.")
        interpretasi(N.tiket(t, pl))
    akun = k.pos.groupby([dim, "Grup Kol"], observed=True)[["NoA", "OS"]].sum().unstack(fill_value=0.0)
    q = x if len(x) <= 14 else x.head(14)
    ket = None if len(x) <= 14 else f"Grafik memuat 14 {menurut.lower()} dengan OS terbesar."
    tiap = 40 if len(q) <= 6 else 28
    for a, b in ((("% Kol2", "Kol 2", "OS Kol2", "NoA Kol2"), ("% DPD30", "DPD lebih dari 30", "OS DPD30", "NoA DPD30")), (("% NPF", "NPF", "OS NPF", "NoA NPF"), ("OS", "Outstanding", None, None))):
        for kl, (c, nama, o, n) in zip(st.columns(2), (a, b)):
            with kl:
                info = pd.Series({i: f"{bulat(q.loc[i, n])} akun" for i in q.index}) if o else None
                nilai, por = (q[o], q[c].fillna(0)) if o else (q["OS"], _porsi(x["OS"]).reindex(q.index))
                kartu(_judul(f"{nama} per {menurut.lower()}", persen), G.batang_dua(nilai, por, persen, dp=2 if o else 1, urut=False, info=info, tiap=tiap, rona=RONA_M[c[2:]] if o else "porto"), key=f"q_{c}", ket=ket)
    st.markdown("### Rincian akun dan OS per kolektibilitas")
    g = pd.DataFrame({f"{a} {b}": akun[(b, a)] for a in ("KOL 1", "KOL 2", "NPF", "Tanpa Kol") for b in ("NoA", "OS") if (b, a) in akun})
    g["Total NoA"], g["Total OS"] = akun["NoA"].sum(axis=1), akun["OS"].sum(axis=1)
    g = _plaf(g) if pl else g
    with wadah():
        tabel(g, bulat=[c for c in g if c.endswith("NoA")], total=True, baris=menurut, key="q_kol", judul=f"Akun dan OS per kolektibilitas menurut {menurut.lower()}, posisi {lbl(k.posisi)} (OS dalam Rp M)")
    if pl:
        st.markdown("### Di mana kombinasi yang paling berisiko?")
        o = k.pos.groupby(["Regional", "Plafond"], observed=True)[["OS", "OS Kol2", "OS NPF"]].sum()
        z = o["OS Kol2"] + o["OS NPF"]
        z = (z / o["OS"].where(o["OS"] > 0) * 100 if persen else z).unstack()
        z.columns = [nama_plafond(c) for c in z.columns]
        kartu(_judul("Kol 2 + NPF, regional × ticket size", persen), G.peta_panas(z, "%" if persen else "Rp M", 2, rona="kol2"), z, None, "q_heat", ket="Makin mencolok warnanya, makin tinggi. Kotak kosong berarti tidak ada OS.",
              persen=list(z.columns) if persen else [], total=not persen, baris="Regional")


# =================================================================== BOOKING TINGGI vs KUALITAS MEMBURUK
JANGKA = {"Bulan ini": 1, "3 bulan terakhir": 3, "Tahun berjalan": 0, "12 bulan terakhir": 12}


def _tabel_bvk(t, tingkat, nama, acuan, posisi):
    kol = A.TINGKAT[tingkat]
    r = t.reset_index()[[*kol, "Cair", "NoA Cair", "OS", "Lalu", "Kini", "Selisih", "% Lalu", "% Kini", "Selisih %", "Kelompok"]]
    r[kol] = r[kol].astype(str)
    r.columns = [*kol, "Booking (Rp M)", "Akun booking", "OS (Rp M)", f"{nama} {lbl(acuan)} (Rp M)", f"{nama} {lbl(posisi)} (Rp M)", "Selisih (Rp M)", f"{nama} {lbl(acuan)} %", f"{nama} {lbl(posisi)} %", "Selisih (poin persen)", "Kelompok"]
    return r


def booking_kualitas():
    k = konteks()
    if k is None or not (k.ada_pf and k.ada_bk) or k.pos.empty:
        judul_halaman("Booking vs Kualitas", k)
        return tanpa_data() if k is None else st.info("Halaman ini butuh data Booking KPP dan posisi Portofolio di bulan yang dipilih, dengan filter yang ada isinya.")
    judul_halaman("Booking vs Kualitas", k, "Unit mana yang booking-nya tinggi tetapi kualitasnya memburuk.")
    a, b, c = st.columns(3)
    with a:
        tingkat = st.segmented_control("Lihat sampai tingkat", list(A.TINGKAT), default="Outlet", required=True, key="v_xt", persist_state="session")
    with b:
        persen = pilih_mode()
    with c:
        atas = st.segmented_control("Booking dianggap tinggi kalau", ["Di atas rata-rata", "25% teratas"], default="Di atas rata-rata", required=True, key="v_xb", persist_state="session") == "25% teratas"
    a, b = st.columns([1.15, 1.6])
    with a:
        nama = st.segmented_control("Kualitas dilihat dari", ["FAR", "Kol 2", "NPF", "DPD lebih dari 30"], default="FAR", required=True, key="v_xm", persist_state="session",
                                    help="FAR mencakup Kol 2, NPF, dan restrukturisasi, jadi paling lengkap untuk melihat pemburukan.")
    with b:
        jangka = st.segmented_control("Periode", list(JANGKA), default="3 bulan terakhir", required=True, key="v_xp", persist_state="session", help="Booking dijumlah selama periode ini. Kualitas dibandingkan antara awal dan akhir periode.")
    acuan = A.mundur(k.posisi, JANGKA[jangka] or k.posisi.month)
    if acuan not in k.bulan_pf:
        return st.info(f"Periode ini butuh posisi {lbl(acuan)} di file Portofolio sebagai pembanding. Pilih periode yang lebih pendek.")
    kd, u, periode = A.MASALAH[nama], tingkat.lower(), A.lbl_rentang(A.rentang_bulan(A.mundur(k.posisi, 0) if JANGKA[jangka] == 1 else acuan + pd.offsets.MonthEnd(1), k.posisi))
    t = A.booking_vs_kualitas(k.bk, k.pf, k.posisi, acuan, kd, tingkat, persen, "atas" if atas else "rata")
    total = t["Cair"].sum()
    for kl, n in zip(st.columns(4), A.KELOMPOK):
        x = t[t["Kelompok"] == n]
        kl.metric(n, f"{bulat(len(x))} {u}", f"booking {rp(x['Cair'].sum())} ({pct(x['Cair'].sum() / total * 100 if total else 0, 1)})", delta_color="off", delta_arrow="off", border=True, height="stretch")

    satuan = "poin persen" if persen else "Rp M"
    with wadah():
        v = t[(t["Cair"] > 0) | (t["Arah"] != "Tetap")].copy()                      # tanpa booking dan tanpa perubahan: tidak ada yang perlu digambar
        asli = v.index
        v.index = _label_unit(v, tingkat)
        info = pd.Series([f"<b>{i}</b>" + ("" if tingkat == "Regional" else f"<br>{', '.join(map(str, j[:-1]))}") + f"<br>Booking {rp(r['Cair'])}, {bulat(r['NoA Cair'])} akun<br>{nama} {rp(r['Lalu'])} → {rp(r['Kini'])}<br>Rasio {pct(r['% Lalu'])} → {pct(r['% Kini'])}<br>OS {rp(r['OS'])}"
                          for i, j, (_, r) in zip(v.index, asli, v.iterrows())], index=v.index, dtype=object)
        if v.empty:
            st.success(f"Tidak ada booking maupun perubahan {nama} pada {periode}.", icon=":material/check_circle:")
        else:
            batas = t.attrs["batas"]
            grafik(G.sebaran(v, batas, "Batas 25% teratas" if atas else f"Rata-rata per {u}", f"Booking {periode} (Rp M)", f"Perubahan {'rasio ' if persen else ''}{nama} ({satuan})", info), "x_sebar",
                   f"Booking dan perubahan {nama} per {u}, {periode}", ket="Kanan = booking makin tinggi. Atas = kualitas makin memburuk. Titik makin besar = OS makin besar. Arahkan kursor ke titik untuk rinciannya.")
        interpretasi(N.booking_kualitas(t, tingkat, nama, periode, persen))
        beda = (t["Cair"] > 0) & (t["OS"] == 0)
        st.caption("Booking dan Portofolio dicocokkan lewat nama unit, bukan per rekening. Grafik ini menunjukkan unit yang perlu dicek, bukan bukti bahwa booking tinggi menyebabkan pemburukan. Pembiayaan yang memburuk bisa saja cair sebelum periode ini."
                   + (f" {bulat(beda.sum())} {u} punya booking tetapi tidak ada di Portofolio {lbl(k.posisi)}; cek apakah namanya ditulis berbeda." if beda.any() else ""))

    n, nilai = A.matriks_booking(t)
    pc = nilai / total * 100 if total else nilai * 0
    isi = pd.DataFrame({c: [f"<b>{bulat(n.at[i, c])} {u}</b><br>" + (f"{pct(pc.at[i, c], 1)} booking" if persen else rp(nilai.at[i, c])) for i in n.index] for c in n}, index=n.index)
    tab = pd.DataFrame({**{f"{c} ({u})": n[c] for c in n}, **{f"{c} (Rp M)": nilai[c] for c in n}})
    kiri, kanan = st.columns(2) if tingkat != "Regional" else (st.container(), None)
    with kiri:
        kartu(_judul(f"Matriks booking dan perubahan {nama}, {periode}", persen), G.peta_panas(pc if persen else nilai, "%" if persen else "Rp M", isi=isi, tiap=88, tandai=("Booking tinggi", "Memburuk")), tab, None, "x_matriks",
              ket="Makin pekat, makin besar nilai booking-nya. Kotak berbingkai merah yang perlu dicek dulu.", bulat=[f"{c} ({u})" for c in n], total=True, baris="Taraf booking")
    if kanan is not None:
        ro = pd.Series(t.index.get_level_values(0), index=t.index).astype(str)
        kena = ro[t["Kelompok"] == A.KELOMPOK[0]].value_counts()
        with kanan:
            jt = f"Regional dengan {u} booking tinggi yang memburuk, {periode}"
            if kena.empty:
                with wadah("x_ro", height="stretch"):
                    st.markdown(f"##### {jt}")
                    interpretasi([("baik", f"Tidak ada {u} booking tinggi yang {nama}-nya memburuk.")], None)
            else:
                g = pd.DataFrame({"n": kena, "semua": ro.value_counts().reindex(kena.index), "cair": t.loc[t["Kelompok"] == A.KELOMPOK[0]].groupby(ro)["Cair"].sum().reindex(kena.index)})
                g = g.sort_values(["n", "cair"], ascending=False)
                kartu(_judul(jt, persen, f"jumlah {u}"), G.batang_dua(g["n"].astype(float), g["n"] / g["semua"] * 100, persen, u, 0, tiap=30, urut=persen, info=g["cair"].map(lambda q: f"booking {rp(q)}")),
                      pd.DataFrame({f"Jumlah {u}": g["n"], f"Dari {u}": g["semua"], "Porsi %": g["n"] / g["semua"] * 100, "Booking (Rp M)": g["cair"]}), None, "x_ro",
                      ket=f"Persen = dibagi jumlah {u} di regional itu.", persen=["Porsi %"], bulat=[f"Jumlah {u}", f"Dari {u}"], total={"Porsi %": g["n"].sum() / g["semua"].sum() * 100}, baris="Regional")

    st.markdown(f"### Daftar {u} per kelompok")
    pil = st.segmented_control("Kelompok", [*A.KELOMPOK, "Semua"], default=A.KELOMPOK[0], required=True, key="v_xk", persist_state="session")
    x = t if pil == "Semua" else t[t["Kelompok"] == pil]
    x = x.sort_values("Ubah" if "memburuk" in pil else "Cair", ascending=False)
    with wadah():
        if x.empty:
            st.success(f"Tidak ada {u} di kelompok ini.", icon=":material/check_circle:")
        else:
            r = _tabel_bvk(x, tingkat, nama, acuan, k.posisi)
            tabel_rinci(r if pil == "Semua" else r.drop(columns="Kelompok"), persen=[q for q in r if q.endswith("%")], bulat=["Akun booking"], key="x_tab", judul=f"{pil if pil != 'Semua' else f'Semua {u}'}: {nama}, {periode}")
            unduh(r, f"Booking_vs_{kd}_{tingkat}_{k.posisi:%Y-%m}", "x_unduh")


# =================================================================== 7. PERTUMBUHAN
def pertumbuhan():
    k = konteks()
    if k is None:
        judul_halaman("Pertumbuhan")
        return tanpa_data()
    judul_halaman("Pertumbuhan", k, "MTD, MoM, QTD, 3 bulan, YTD, dan YoY untuk setiap ukuran dan rincian.")
    ukur = {}
    if k.ada_bk:
        ukur |= {"Booking: nominal cair (Rp M)": ("bk", "Cair"), "Booking: jumlah akun": ("bk", "NoA")}
    if k.ada_pf:
        ukur |= {"Portofolio: outstanding (Rp M)": ("pf", "OS"), "Portofolio: akun aktif": ("pf", "NoA"), "Portofolio: OS Kol 2 (Rp M)": ("pf", "OS Kol2"), "Portofolio: OS NPF (Rp M)": ("pf", "OS NPF"),
                 "Portofolio: OS FAR (Rp M)": ("pf", "OS FAR"), "Portofolio: OS DPD lebih dari 30 (Rp M)": ("pf", "OS DPD30"), "Portofolio: CKPN (Rp M)": ("pf", "CKPN")}
    if not ukur:
        return st.warning("Tidak ada data pada posisi ini.")
    a, b = st.columns(2)
    m = a.selectbox("Ukuran", list(ukur), key="v_ukur")
    dn = b.selectbox("Rincian", list(DIM), key="v_dim")
    sumber, nilai = ukur[m]
    dim = DIM[dn]
    akun = nilai == "NoA"
    f = bulat if akun else angka
    if sumber == "bk":
        total, _ = A.banding_booking(k.bk, k.posisi, k.awal_bk, nilai, bk_acuan=k.bk_nas)
        rinci, _ = A.banding_booking(k.bk, k.posisi, k.awal_bk, nilai, dim, bk_acuan=k.bk_nas)
    else:
        total = A.banding_porto(k.pf, k.posisi, k.bulan_pf, nilai)
        rinci = A.banding_porto(k.pf, k.posisi, k.bulan_pf, nilai, dim)
    G.pakai_rona("booking" if sumber == "bk" else RONA_M.get(nilai[3:], "porto"))
    with wadah():
        t = pd.DataFrame({kd: {"Periode": d.attrs["kini"], "Nilai": f(d["Kini"].iloc[0]) if len(d) else "–", "Pembanding": d.attrs["lalu"] or "–", "Nilai pembanding": f(d["Lalu"].iloc[0]) if len(d) else "–",
                               "Selisih": tanda(d["Selisih"].iloc[0], f) if len(d) else "–", "Tumbuh": tanda(d["%"].iloc[0], pct, d=1) if len(d) else "–",
                               "Keterangan": d.attrs["ket"] + (f" ({d.attrs['catatan']})" if d.attrs["catatan"] else "")} for kd, d in total.items()}).T
        t.insert(0, "Jenis", t.index)
        pasang_tabel(Tabel(t.astype(str), teks=[0, 1, 3, 7]), "g_total", f"{m.replace(': ', ' ')}: semua pembanding")
    pilihan = [x for x in rinci if not (sumber == "bk" and x == "MTD")]
    kode = st.segmented_control("Pembanding", pilihan, default=pilihan[0], key=f"v_kode_{sumber}") or pilihan[0]
    d = rinci[kode]
    poin = N.pertumbuhan(d, kode, dn, f if akun else rp)
    x = _plaf(d) if dim == "Plafond" else d
    x.attrs = d.attrs
    sah = x["Selisih"].dropna()
    a, b = st.columns(2)
    if sah.empty:
        with wadah():
            interpretasi(poin)
    else:
        pot = sah if len(sah) <= 16 else pd.concat([sah.nlargest(11), sah.nsmallest(5)])
        ket = None if len(sah) <= 16 else "Grafik memuat 11 kenaikan terbesar dan 5 terendah. Lengkapnya di tabel bawah."
        with a:
            kartu(f"{m.split(' (')[0].replace(': ', ' ')}: selisih {kode} per {dn.lower()} ({'akun' if akun else 'Rp M'})", G.batang_selisih(pot[~pot.index.duplicated()], "akun" if akun else "Rp M", 0 if akun else 2), key="g_sel", poin=poin, ket=ket)
        with b:
            pr = x["%"].replace([np.inf, -np.inf], np.nan).dropna().reindex(pot.index).dropna()
            pr = pr[~pr.index.duplicated()]
            if len(pr):
                kartu(f"{m.split(' (')[0].replace(': ', ' ')}: tumbuh {kode} per {dn.lower()} (%)", G.batang_selisih(pr, "%", 1), key="g_pct", ket=ket, poin=[
                    ("info", "Persentase besar sering muncul karena basisnya kecil. Baca bersama selisih nominal di sebelah kiri.")])
    g = pd.DataFrame({"Posisi" if sumber == "pf" else "Bulan ini": next(iter(rinci.values()))["Kini"]})
    for kd, r in rinci.items():
        if sumber == "bk" and kd in ("QTD", "YTD", "3 bln"):
            g[f"{kd}"] = r["Kini"]
        if not (sumber == "bk" and kd == "MTD"):
            g[f"Δ {kd}"], g[f"{kd} %"] = r["Selisih"], r["%"]
    g = g.sort_values(g.columns[0], ascending=False) if dim != "Plafond" else _plaf(g)
    with wadah():
        ps = [c for c in g if c.endswith("%")]
        tabel(g, persen=ps, bulat=[c for c in g if c not in ps] if akun else [], baris=dn, key="g_rinci", judul=f"{m.replace(': ', ' ')}: rincian per {dn.lower()}")


# =================================================================== 8. PIVOT BEBAS
def pivot():
    k = konteks()
    if k is None:
        judul_halaman("Pivot Bebas")
        return tanpa_data()
    judul_halaman("Pivot Bebas", k, "Susun pivot sendiri lengkap dengan grafiknya, tanpa membuka Excel.")
    persen = pilih_mode()
    sumber = [n for n, a in (("Booking KPP", k.ada_bk), ("Portofolio", k.pf is not None)) if a]
    c = st.columns(4)
    s = c[0].selectbox("Sumber", sumber, key="v_ps")
    bk = s == "Booking KPP"
    df = k.bk if bk else k.pf
    ukur = {"Cair (Rp M)": "Cair", "Jumlah akun": "NoA"} if bk else {"OS (Rp M)": "OS", "Jumlah akun": "NoA", "CKPN (Rp M)": "CKPN", "OS Kol 2 (Rp M)": "OS Kol2", "OS NPF (Rp M)": "OS NPF", "OS FAR (Rp M)": "OS FAR"}
    baris = dict(DIM) if bk else {**DIM, "Kolektibilitas": "Grup Kol", "KolCIF": "Kol", "Flag FAR": "FAR", "Flag DPD": "DPD"}
    b = c[1].selectbox("Baris", list(baris), key=f"v_pb_{bk}")
    pil = [x for x in (["Bulan", "Tahun"] if bk else ["Bulan"]) + list(baris) if x != b]
    kl = c[2].selectbox("Kolom", pil, key=f"v_pk_{bk}_{b}")
    u = c[3].selectbox("Nilai", list(ukur), key=f"v_pu_{bk}")
    nilai = ukur[u]
    waktu = kl in ("Bulan", "Tahun")
    if not bk and not waktu:
        df = df[df["Bulan"] == k.posisi]
        st.caption(f"Portofolio adalah saldo, jadi pivot tanpa kolom Bulan hanya memakai posisi {lbl(k.posisi)}.")
    if kl == "Bulan":
        st.caption(f"Kolom bulan mengikuti Rentang grafik tren di panel kiri: {A.lbl_rentang(k.bulan)}" + (". Total dihitung dari bulan yang tampil." if bk else "."))
    if df.empty:
        return st.info("Tidak ada data pada filter ini.")
    kk = df["Bulan"] if kl == "Bulan" else df["Bulan"].dt.year.astype(str).rename("Tahun") if kl == "Tahun" else df[baris[kl]]
    p = df.groupby([df[baris[b]], kk], observed=True)[nilai].sum().unstack(fill_value=0.0)
    if kl == "Bulan":
        p = p.reindex(columns=k.bulan, fill_value=0.0)
    if baris[b] == "Plafond":
        p = _plaf(p)
    if kl == "Ticket size":
        p.columns = [nama_plafond(x) for x in p.columns]
    jumlah = bk or not waktu
    akhir = p.sum(axis=1) if jumlah else p.iloc[:, -1]
    if baris[b] != "Plafond":
        p = p.loc[akhir.sort_values(ascending=False).index]
    akhir = akhir.reindex(p.index)
    d = 0 if nilai == "NoA" else 2
    sat = "akun" if nilai == "NoA" else "Rp M"
    G.pakai_rona("booking" if bk else RONA_M.get(nilai[3:], "porto"))
    # persen: porsi terhadap total kolom; khusus ukuran kualitas = rasio terhadap OS baris dan kolom yang sama
    rasio_ = nilai in ("OS Kol2", "OS NPF", "OS FAR", "CKPN")
    if rasio_:
        dasar = df.groupby([df[baris[b]], kk], observed=True)["OS"].sum().unstack(fill_value=0.0)
        if kl == "Bulan":
            dasar = dasar.reindex(columns=k.bulan, fill_value=0.0)
        dasar = _plaf(dasar) if baris[b] == "Plafond" else dasar
        dasar.columns = p.columns
        dasar = dasar.reindex(p.index)
        pp, ket_p = p / dasar.where(dasar > 0) * 100, "Persen = rasio terhadap OS pada baris dan kolom yang sama."
        tot_kol = p.sum() / dasar.sum().where(dasar.sum() > 0) * 100
        tot_brs = p.sum(axis=1) / dasar.sum(axis=1).where(dasar.sum(axis=1) > 0) * 100
        porsi = tot_brs if jumlah else pp.iloc[:, -1]
    else:
        pp, ket_p = p / p.sum().where(p.sum() > 0) * 100, "Persen = porsi terhadap total tiap kolom."
        tot_kol = pp.sum()
        tot_brs = _porsi(p.sum(axis=1))
        porsi = _porsi(akhir)
    nm = [lbl(x) if isinstance(x, pd.Timestamp) else str(x) for x in p.columns]
    with wadah():
        jt = f"{u}: {b.lower()} × {kl.lower()}" + (" (%)" if persen else "") + ("" if jumlah or waktu else f", posisi {lbl(k.posisi)}")
        if persen:
            t = pp.assign(Total=tot_brs) if jumlah else pp
            t = t.copy()
            t.columns = [*nm, "Total"] if jumlah else nm
            akh = dict(zip(nm, tot_kol)) | ({"Total": (p.to_numpy().sum() / dasar.to_numpy().sum() * 100 if rasio_ else 100.0)} if jumlah else {})
            tabel(t, persen=list(t.columns), total=akh, baris=b, key="pv_tab", judul=jt)
            st.caption(ket_p)
        else:
            t = p.assign(Total=akhir) if jumlah else p
            tabel(t, bulat=[*nm, "Total"] if d == 0 else [], total=True, baris=b, key="pv_tab", judul=jt)
    n = min(20, len(p))
    ket = " ".join(x for x in (f"{n} teratas dari {len(p)}." if n < len(p) else "", ket_p) if x)
    kartu(_judul(f"{u.split(' (')[0]} per {b.lower()}" + ("" if jumlah else f", posisi {lbl(k.posisi)}"), persen, sat), G.batang_dua(akhir.head(n), porsi.head(n), persen, sat, d, dp=2 if rasio_ else 1), key="pv_bar", ket=ket)
    if kl == "Bulan":
        _tren_besar(p, pp, persen, sat, d, b, rasio_, f"{bk}_{b}")
    else:
        z = (pp if persen else p).head(n).iloc[:, :12]
        kartu(_judul("Peta kombinasi", persen, sat), G.peta_panas(z, "%" if persen else sat, 1 if persen else d), key="pv_heat", ket="Makin mencolok warnanya, makin besar.")


def _tren_besar(p, pp, persen, sat, d, b, rasio_, kunci):
    """Grafik tren selebar halaman. Bisa memuat semua baris."""
    semua = [str(i) for i in p.index]
    kd = f"v_pt_{kunci}"
    if kd in ss:
        ss[kd] = [v for v in ss[kd] if v in semua]
    with wadah():
        kop = st.container()
        x, y, z = st.columns([2.2, 1, 1], vertical_alignment="bottom")
        gaya = x.segmented_control("Bentuk", ["Satu grafik", "Panel terpisah"], default="Satu grafik", required=True, key="v_bentuk",
                                   help="Satu grafik: semua garis ditumpuk supaya mudah dibandingkan. Panel terpisah: satu grafik kecil per baris, lebih jelas kalau garisnya banyak.")
        y.button("Pilih semua", icon=":material/select_all:", width="stretch", on_click=lambda: ss.update({kd: semua}))
        z.button("5 teratas saja", icon=":material/filter_5:", width="stretch", on_click=lambda: ss.update({kd: semua[:5]}))
        if kd not in ss:
            ss[kd] = semua if len(semua) <= 15 else semua[:10]
        pilih = st.multiselect(f"{b} yang ditampilkan ({len(semua)} tersedia, boleh semua)", semua, key=kd, placeholder="Pilih minimal satu")
        if not pilih:
            return st.info("Pilih minimal satu.")
        q = (pp if persen else p).copy()
        q.index = semua
        q = q.loc[[i for i in semua if i in set(pilih)]]
        s_, dd = ("%", 2 if rasio_ else 1) if persen else (sat, d)
        jt = _judul(f"Tren per bulan menurut {b.lower()}", persen, sat)
        tab = susun(q, persen=list(q.columns) if persen else [], bulat=list(q.columns) if d == 0 and not persen else [], baris=b)
        if gaya == "Panel terpisah":
            m = q.head(60)
            sama = st.toggle("Samakan skala antar panel", value=True, key="v_skala_pv")
            fig = G.panel(m, s_, dd, sama=sama)
            grafik(fig, "pv_panel")
            if len(q) > 60:
                st.caption(f"Menampilkan 60 dari {len(q)} pilihan. Persempit lewat filter di panel kiri untuk melihat sisanya.")
        else:
            fig = G.banyak_garis(q.T, s_, dd, tinggi=620 if len(q) > 5 else 480, urutan=semua)
            grafik(fig, "pv_line")
            if len(q) > 5:
                st.caption("Klik nama di legenda untuk menyembunyikan satu garis, klik dua kali untuk menampilkan garis itu saja."
                           + (" Garis abu-abu adalah baris di luar 15 teratas; arahkan kursor untuk melihat namanya." if len(semua) > 15 and any(semua.index(i) >= 15 for i in q.index) else ""))
        with kop:
            kepala(jt, "pv_tren", fig, tab)


# =================================================================== MONITORING
def _tautan():
    if "monitor" in HAL:
        st.page_link(HAL["monitor"], label="Lihat daftar lengkapnya di halaman Monitoring", icon=":material/arrow_forward:")


def _label_unit(t, tingkat):
    """Nama pendek untuk grafik; nama outlet yang kembar diberi nama areanya."""
    if tingkat == "Regional":
        return [str(i) for i in t.index]
    nama = pd.Series([str(i[-1]) for i in t.index])
    kembar = nama.duplicated(keep=False)
    return [f"{n} ({i[-2]})" if d else n for n, i, d in zip(nama, t.index, kembar)]


def monitoring():
    k = konteks()
    if k is None or not k.ada_pf or k.pos.empty:
        return _perlu_pf("Monitoring", k)
    judul_halaman("Monitoring", k, "Regional, area, dan outlet mana yang bermasalah, dan siapa yang baru turun kolektibilitas. Sumber: Portofolio.")
    x, y, z = st.columns(3)
    with x:
        tingkat = st.segmented_control("Lihat sampai tingkat", list(A.TINGKAT), default="Outlet", required=True, key="v_mt", persist_state="session")
    with y:
        persen = pilih_mode()
    with z:
        akun = st.segmented_control("Hitung menurut", ["Nominal OS", "Jumlah akun"], default="Nominal OS", required=True, key="v_mb", persist_state="session") == "Jumlah akun"
    kol, u = A.TINGKAT[tingkat], tingkat.lower()
    n_unit = k.pos.groupby(kol, observed=True)["NoA"].sum().gt(0).sum()
    os_total, noa_total = k.pos["OS"].sum(), k.pos["NoA"].sum()

    hasil = {n: A.daftar_masalah(k.pf, k.posisi, k.bulan_pf, kd, tingkat) for n, kd in A.MASALAH.items()}
    for c, (n, kd) in zip(st.columns(4), A.MASALAH.items()):
        t = hasil[n][0]
        c.metric(f"{tingkat} dengan {n}", f"{bulat(len(t))} dari {bulat(n_unit)}", f"{bulat(t[f'NoA {kd}'].sum())} akun, {rp(t[f'OS {kd}'].sum())} ({pct(t[f'OS {kd}'].sum() / os_total * 100)})",
                 delta_color="off", delta_arrow="off", border=True, height="stretch")

    # ---------------------------------------------------- A. posisi masalah
    st.markdown(f"### {tingkat} mana yang bermasalah per {lbl(k.posisi)}?")
    n = st.segmented_control("Jenis masalah", list(A.MASALAH), default="Kol 2", required=True, key="v_mm", persist_state="session")
    kd = A.MASALAH[n]
    kena, pulih = hasil[n]
    kena = kena.assign(**{"% akun": A.bagi(kena[f"NoA {kd}"], kena["NoA"])})
    with wadah():
        jt = _judul(f"{n} per {u}", persen, "akun" if akun else "Rp M")
        if kena.empty:
            st.markdown(f"##### {jt}")
            st.success(f"Tidak ada {u} dengan {n} pada posisi dan filter ini.", icon=":material/check_circle:")
        else:
            v = kena.copy()
            v.index = _label_unit(kena, tingkat)
            nil, por = (v[f"NoA {kd}"], v["% akun"]) if akun else (v[f"OS {kd}"], v[f"% {kd}"])
            info = pd.Series({i: ("" if tingkat == "Regional" else f"{', '.join(map(str, a[:-1]))}<br>") + f"{bulat(b[f'NoA {kd}'])} dari {bulat(b['NoA'])} akun<br>Status: {b['Status']}, {bulat(b['Lama'])} bulan berturut-turut"
                              for i, a, (_, b) in zip(v.index, [x if isinstance(x, tuple) else (x,) for x in kena.index], v.iterrows())})
            m = min(25, len(v))
            grafik(G.batang_dua(nil, por, persen, "akun" if akun else "Rp M", 0 if akun else 2, dp=2, maks=m, info=info, tiap=28, rona=RONA_M[kd]), "m_batang", jt)
            st.caption(f"Persen = {n} dibagi total {'akun' if akun else 'OS'} {u} itu." + (f" Grafik memuat {m} tertinggi dari {len(v)}." if m < len(v) else ""))
        interpretasi(N.masalah(kena, pulih, int(n_unit), tingkat, n, kd, os_total))
        keterangan(N.siapa(kena, tingkat, f"OS {kd}", f"NoA {kd}", f"% {kd}", f"dari OS {u}",
                           lambda b: [x for x in ((None if b["Status"] == "–" else ("Baru", True) if b["Status"] == "Baru" else (f"Saldo {b['Status'].lower()}", False)),
                                                  (f"{bulat(b['Lama'])} bulan berturut-turut", b["Lama"] >= 3) if b["Lama"] > 1 else None) if x],
                           basis_ro=_os_ro(k), dari_ro="dari OS regional"), rona=RONA_M[kd])
        if len(kena):
            r = kena.reset_index()[[*kol, "NoA", "OS", f"NoA {kd}", "% akun", f"OS {kd}", f"% {kd}", "Lalu", "Selisih", "Status", "Lama"]]
            r.columns = [*kol, "Total akun", "Total OS (Rp M)", f"Akun {n}", f"Akun {n} %", f"OS {n} (Rp M)", f"OS {n} %", "Bulan lalu (Rp M)", "Selisih (Rp M)", "Status", "Berturut-turut (bulan)"]
            r[kol] = r[kol].astype(str)
            tabel_rinci(r, persen=[c for c in r if c.endswith("%")], bulat=["Total akun", f"Akun {n}", "Berturut-turut (bulan)"], key="m_tab", judul=f"Daftar {u} dengan {n}, posisi {lbl(k.posisi)}")
            unduh(r, f"Monitoring_{kd}_{tingkat}_{k.posisi:%Y-%m}", "m_unduh")

    # ---------------------------------------------------- B. kejadian perpindahan
    st.markdown("### Siapa yang turun kolektibilitas?")
    jenis = st.segmented_control("Jenis kejadian", list(A.KEJADIAN), default="Kol 1 → Kol 2", required=True, key="v_mj", persist_state="session")
    per = st.segmented_control("Periode kejadian", ["Bulan ini", "3 bulan terakhir", "Tahun berjalan", "Sesuai rentang tren"], default="Bulan ini", required=True, key="v_mp", persist_state="session")
    bulan = {"Bulan ini": k.semua[-1:], "3 bulan terakhir": k.semua[-3:], "Tahun berjalan": k.semua[k.semua.year == k.tahun], "Sesuai rentang tren": k.bulan}[per]
    bulan = [b for b in bulan if b in k.bulan_pf and A.mundur(b, 1) in k.bulan_pf]
    if not bulan:
        return st.info("Kejadian turun atau naik butuh posisi bulan sebelumnya. Pilih posisi lain, atau pastikan bulan sebelumnya ada di file Portofolio.")
    t, baris = A.kejadian(k.pf, bulan, k.bulan_pf, jenis, tingkat)
    periode = A.lbl_rentang(bulan)
    with wadah():
        jt = _judul(f"{jenis} per {u}, {periode}", persen, "akun" if akun else "Rp M")
        if t.empty:
            st.markdown(f"##### {jt}")
        else:
            v = t.copy()
            v.index = _label_unit(t, tingkat)
            nil, por = (v["NoA"], v["% NoA"]) if akun else (v["OS"], v["% OS"])
            info = pd.Series({i: ("" if tingkat == "Regional" else f"{', '.join(map(str, a[:-1]))}<br>") + f"{bulat(b['NoA'])} akun, {rp(b['OS'])}<br>Terjadi di {bulat(b['Bulan'])} bulan"
                              for i, a, (_, b) in zip(v.index, [x if isinstance(x, tuple) else (x,) for x in t.index], v.iterrows())})
            m = min(25, len(v))
            grafik(G.batang_dua(nil, por, persen, "akun" if akun else "Rp M", 0 if akun else 2, dp=2, maks=m, info=info, tiap=28, rona=RONA_J[jenis]), "m_kejadian", jt)
            st.caption(f"Persen = yang berpindah dibagi saldo asalnya di {u} itu pada bulan sebelumnya." + (f" Grafik memuat {m} tertinggi dari {len(v)}." if m < len(v) else ""))
        interpretasi(N.peristiwa(t, jenis, tingkat, periode))
        keterangan(N.siapa(t, tingkat, "OS", "NoA", "% OS", "dari saldo asal", (lambda b: [(f"Terjadi {bulat(b['Bulan'])} bulan", True)] if b["Bulan"] > 1 else []) if len(bulan) > 1 else None,
                           basis_ro=t.attrs["basis_ro"], dari_ro="dari saldo asal regional"), rona=RONA_J[jenis])
        if len(baris):
            b = baris.assign(Dari=baris["Kol Lalu"], Ke=baris["Kol"], BulanT=[lbl(x) for x in baris["Bulan"]]).sort_values(["Bulan", "OS"], ascending=[False, False])
            kunci = ["Regional", "Area", "Outlet", "Bulan"]
            os_o = k.pf[k.pf["Bulan"].isin(bulan)].groupby(kunci, observed=True)["OS"].sum().to_dict()
            b["porsi"] = [v / os_o[i] * 100 if os_o.get(i) else np.nan for i, v in zip(b[kunci].itertuples(index=False, name=None), b["OS"])]
            r = b[["BulanT", "Regional", "Area", "Outlet", "Dari", "Ke", "DPD", "Plafond", "Nasabah", "Sektor", "NoA", "OS", "porsi", "CKPN"]].copy()
            r.columns = ["Bulan", "Regional", "Area", "Outlet", "Kol bulan lalu", "Kol sekarang", "DPD", "Ticket size", "Nasabah", "Sektor ekonomi", "Akun", "OS (Rp M)", "Porsi OS outlet %", "CKPN (Rp M)"]
            for c in r.columns[:10]:
                r[c] = r[c].astype(str)
            tabel_rinci(r, persen=["Porsi OS outlet %"], bulat=["Akun"], key="m_rinci", judul=f"Daftar kejadian {jenis}, {periode} ({bulat(len(r))} baris)")
            st.caption("Data Portofolio tidak memuat nama nasabah atau nomor rekening, jadi rincian terdalam adalah outlet, ticket size, jenis nasabah, dan sektor.")
            unduh(r, f"Kejadian_{jenis.replace(' → ', '_ke_').replace(' ', '_')}_{k.posisi:%Y-%m}", "m_unduh2")

    # ---------------------------------------------------- C. pola antar bulan
    st.markdown("### Di mana kejadiannya berulang?")
    pola = A.pola_kejadian(k.pf, k.bulan, k.bulan_pf, jenis, tingkat, "NoA" if akun else "OS", persen)
    asli = A.pola_kejadian(k.pf, k.bulan, k.bulan_pf, jenis, tingkat, "NoA" if akun else "OS")
    if asli.empty or not asli.to_numpy().any():
        with wadah():
            interpretasi([("baik" if jenis != "Membaik" else "info", f"Tidak ada kejadian {jenis} sepanjang rentang tren.")])
    else:
        sering = (asli > 0).sum(axis=1)
        urut = pd.DataFrame({"n": sering, "v": asli.sum(axis=1)}).sort_values(["n", "v"], ascending=False).index
        m = min(25, int((sering > 0).sum()))
        q = pola.loc[urut[:m]]
        poin = [("waspada" if sering.max() > 1 and jenis != "Membaik" else "info", f"Paling sering: {', '.join(f'{i} ({sering[i]} bulan)' for i in urut[:3] if sering[i])} dari {asli.shape[1]} bulan yang bisa dihitung.")]
        bln = asli.sum()
        poin.append(("info", f"Bulan dengan kejadian terbesar: {lbl(bln.idxmax())} ({f'{bulat(bln.max())} akun' if akun else rp(bln.max())})."))
        kartu(_judul(f"{jenis} per {u} dari bulan ke bulan", persen, "akun" if akun else "Rp M"), G.peta_panas(q, "%" if persen else "akun" if akun else "Rp M", 2 if persen or not akun else 0, label=q.shape[1] <= 14, rona=RONA_J[jenis]), q, poin, "m_pola",
              ket="Diurutkan dari yang paling sering kejadian. Makin mencolok warnanya, makin besar." + (f" Memuat {m} teratas." if m < (sering > 0).sum() else ""), persen=[lbl(c) for c in q.columns] if persen else [],
              bulat=[lbl(c) for c in q.columns] if akun and not persen else [], baris=tingkat)


# =================================================================== 9. TENTANG KPP
def tentang():
    judul_halaman("Tentang KPP", ket="Regulasi, definisi, dan mulai efektif. Diperiksa 22 Desember 2026.")
    with wadah():
        st.markdown("##### Apa itu KPP")
        st.markdown("Kredit Program Perumahan (KPP) adalah pembiayaan modal kerja atau investasi bagi UMKM, perorangan maupun badan usaha, untuk mendukung program prioritas "
                    "perumahan. Sebagian marginnya disubsidi pemerintah. Program ini punya dua sisi.")
        sisi = [("Sisi permintaan", "UMKM yang membeli, membangun, atau merenovasi rumah pendukung usaha.",
                 [("Plafon", "Di atas Rp10 juta s.d. Rp500 juta"), ("Margin ke nasabah", "6% efektif per tahun"), ("Jangka waktu", "Subsidi paling lama 5 tahun")]),
                ("Sisi penyediaan", "Pengembang, kontraktor, dan pedagang bahan bangunan.",
                 [("Plafon", "Di atas Rp500 juta s.d. Rp5 miliar per pencairan"), ("Margin ke nasabah", "Pasar dikurangi subsidi 5%"), ("Jangka waktu", "Modal kerja 4 tahun, investasi 5 tahun")])]
        st.markdown('<div class="sisi">' + "".join(f'<div><div class="j">{j}</div><div class="u">{u}</div>' + "".join(f'<div class="f"><span>{x}</span><span>{y}</span></div>' for x, y in f) + "</div>"
                                                   for j, u, f in sisi) + "</div>", unsafe_allow_html=True)
        st.caption("Kelompok plafond di data ini berhenti di 500 juta, jadi isinya sesuai dengan sisi permintaan. Efektif di BSI sejak Desember 2025, sesuai papan tulis dan bulan pertama di data.")

    def daftar(isi):
        st.markdown('<div class="aturan">' + "".join(f'<div><b>{n}</b><p>{k}</p><a href="{u}" target="_blank" rel="noopener">{t}</a></div>' for n, k, t, u in isi) + "</div>", unsafe_allow_html=True)
    a, b = st.columns(2)
    with a, wadah():
        st.markdown("##### Regulasi yang mengatur")
        daftar([("Permenko Perekonomian No. 13 Tahun 2025", "Pedoman pelaksanaan KPP", "Buka di BPK", "https://peraturan.bpk.go.id/Details/327506"),
                ("Permen PKP No. 13 Tahun 2025", "Kriteria penerima dan ekosistem KPP", "Buka di JDIH", "https://jdih.kemenkoinfra.go.id/index.php/permen-pkp-132025-kriteria-penerima-dan-ekosistem-kredit-program-perumahan-"),
                ("PMK No. 65 Tahun 2025", "Tata cara subsidi bunga dan margin KPP", "Buka di JDIH Kemenkeu", "https://jdih.kemenkeu.go.id/download/a1ff897d-ab72-4781-bf8f-bcc331a02260/2025pmkeuangan065.pdf")])
        st.caption("Perubahan atas Permenko 13/2025 tidak ditemukan saat diperiksa. Pastikan lagi di JDIH sebelum dikutip di dokumen resmi.")
    with b, wadah():
        st.markdown("##### Kuota")
        daftar([("Nasional 2026: Rp50 triliun", "Naik dari Rp36 triliun pada Juli 2026", "CNN Indonesia", "https://www.cnnindonesia.com/ekonomi/20260706112800-92-1377337/pemerintah-dongkrak-plafon-kredit-perumahan-jadi-rp50-t"),
                ("BSI 2026: Rp1,850 triliun", "Realisasi Januari sampai Oktober 2026 Rp1,630 triliun atau 88,11%", "Indonesia Housing", "https://indonesiahousing.id/bsi-realisasikan-8811-kuota-kpp-pembiayaan-capai-rp165-triliun/")])
    with wadah():
        st.markdown("##### Kebijakan internal BSI")
        st.caption("Tidak tersedia di sumber publik, jadi perlu diisi sendiri. Catatan disimpan di file catatan_kebijakan.md di folder aplikasi.")
        f = FOLDER / "catatan_kebijakan.md"
        isi = st.text_area("Catatan kebijakan", f.read_text(encoding="utf-8") if f.exists() else "", height=160, label_visibility="collapsed",
                           placeholder="Contoh: nomor SK/juknis, limit kewenangan, syarat agunan, target per RO")
        if st.button("Simpan catatan", icon=":material/save:"):
            f.write_text(isi, encoding="utf-8")
            st.toast("Catatan tersimpan.")


# =================================================================== LAPORAN EXCEL
def _laporan(k, s):
    st.markdown("### Unduh laporan")
    with wadah():
        st.caption("Satu file Excel berisi interpretasi, semua pivot, dan grafiknya, sesuai posisi dan filter yang sedang aktif.")
        a, b = st.columns([1, 3])
        if a.button("Siapkan laporan Excel", icon=":material/table_view:", width="stretch"):
            with st.spinner("Menyusun laporan …"):
                ss._lap = (ss._tanda, k.kuota, tuple(k.batas.values()), buat_laporan(k, s))
        lap = ss.get("_lap")
        if lap and lap[:3] == (ss._tanda, k.kuota, tuple(k.batas.values())):
            b.download_button("Unduh", lap[3], f"{'CONTOH_' if ss.get('contoh') else ''}Pemantauan_KPP_{k.posisi:%Y-%m}.xlsx", icon=":material/download:", type="primary",
                              mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def buat_laporan(k, s) -> bytes:
    nar, tab, ring = {}, [], []

    def tot(df, **ganti):
        x = df.copy()
        x.index = x.index.astype(str)
        x.loc["Total"] = x.sum(numeric_only=True)
        for c, v in ganti.items():
            x.loc["Total", c] = v
        return x
    if k.ada_pf:
        p = k.dp.loc[k.posisi]
        ring += [("Outstanding", f"{rp(p['OS'])}, {bulat(p['NoA'])} akun, MoM {tanda(k.bp['MoM / MTD']['%'].iloc[0], pct, d=1)}"),
                 ("Kualitas", f"Kol 2 {pct(p['% Kol2'])} · NPF {pct(p['% NPF'])} · FAR {pct(p['% FAR'])}")]
    if k.ada_bk:
        ring += [("Booking", f"MTD {rp(k.bb['MTD']['Kini'].iloc[0])} · YTD {rp(k.bb['YTD']['Kini'].iloc[0])} · sejak awal {rp(k.db['Kumulatif'].iloc[-1])}"),
                 ("Utilisasi kuota (nasional)", f"{pct(k.u['%'], 1)} dari {rp(k.kuota)}" if k.kuota else "kuota belum diisi")]
        nar["Q1 · Pertumbuhan dan penetrasi"] = (N.tren_os(k.dp, k.bp) if k.ada_pf else []) + N.tren_booking(k.db, k.bb) + N.wilayah(s["Regional"], "regional", 3) + N.wilayah(s["Area"], "area", 5) + N.kuota(k.u, k.tahun)
        nar["Profil penyaluran"] = N.nasabah(s["Nasabah"]) + N.sektor(s["Sektor"]) + N.plafond(s["Plafond"], s["noa_plaf"])
    if k.ada_pf:
        nar["Q2 · Kualitas"] = N.kualitas(k.dp, k.batas) + N.kualitas_wilayah(s["kual_ro"], "regional") + N.roll(s["rr"], s["rr_noa"], k.posisi) + (N.tiket(s["tiket"]) if "tiket" in s else [])
    if "langkah" in s:
        nar["Q3 · Langkah selanjutnya"] = s["langkah"]

    if k.ada_bk:
        d = k.db[["NoA", "Cair", "Kumulatif", "Tiket"]].rename(columns={"NoA": "Akun", "Tiket": "Rata-rata (Rp juta)"})
        tab.append(dict(nama="Booking per Bulan", judul="Booking per bulan (Rp M)", df=d, baris="Bulan", grafik="column", seri=["Cair"], bulat=["Akun"]))
        for dim, nm in (("Regional", "Booking Regional"), ("Area", "Booking Area"), ("Sektor", "Booking Sektor"), ("Nasabah", "Booking Nasabah"), ("Plafond", "Booking Plafond")):
            x = A.pivot_tahun(k.bk, dim)
            x = _plaf(x) if dim == "Plafond" else x.sort_values("Total", ascending=False)
            tab.append(dict(nama=nm, judul=f"{nm} (Rp M)", df=tot(x), baris=dim, grafik="column" if dim in ("Plafond", "Nasabah") else "bar", seri=["Total"], persen=["Porsi %"]))
        for dim, n in (("Regional", 3), ("Area", 5)):
            x = k.bk.groupby([dim, "Nasabah"], observed=True)["Cair"].sum().unstack(fill_value=0.0)
            x = x.loc[x.sum(axis=1).nlargest(n).index]
            tab.append(dict(nama=f"Top {n} {dim} x Nasabah", judul=f"Top {n} {dim.lower()} menurut jenis nasabah (Rp M)", df=tot(x.assign(Total=x.sum(axis=1))), baris=dim, grafik="column", seri=[str(c) for c in x.columns]))
    if k.ada_pf:
        d = k.dp[["NoA", "OS", "Δ OS", "MoM %", "OS Kol2", "% Kol2", "OS NPF", "% NPF", "OS FAR", "% FAR", "CKPN", "% CKPN"]].rename(columns={"NoA": "Akun"})
        tab.append(dict(nama="Tren Portofolio", judul="Outstanding (Rp M)", df=d, baris="Posisi", grafik="line", seri=["OS"], persen=[c for c in d if "%" in c], bulat=["Akun"]))
        t = _snapshot(k)
        tab.append(dict(nama="Snapshot", judul=f"Snapshot {lbl(k.posisi)}", df=t, baris="Ukuran", persen=[c for c in t if c.endswith("%")]))
        t = _snap_ro(k)
        x = tot(t, **_total_snap(k, t))
        tab.append(dict(nama="Snapshot Regional", judul=f"Outstanding per regional {lbl(k.posisi)} (Rp M)", df=x, baris="Regional", grafik="bar", seri=["OS"], persen=[c for c in t if c.endswith("%")], bulat=["Akun"]))
        tab.append(dict(nama="OS Regional per Bulan", judul="OS regional per bulan (Rp M)", df=tot(A.pivot_bulan(k.pf, "Regional", "OS", k.semua)), baris="Regional"))
        rr = pd.DataFrame({n: s["rr"][n]["Rate"] for n in s["rr"]})
        tab.append(dict(nama="Roll Rate", judul="Roll rate (%, basis OS)", df=rr, baris="Bulan", grafik="line", seri=[a[0] for a in A.ALUR], persen=list(rr.columns)))
    if k.ada_pf:
        for n, kd in (("NPF", "NPF"), ("Kol 2", "Kol2"), ("DPD lebih dari 30", "DPD30")):
            t, _ = A.daftar_masalah(k.pf, k.posisi, k.bulan_pf, kd, "Outlet")
            if len(t):
                x = t.reset_index()[["Outlet", "Area", "Regional", "NoA", "OS", f"NoA {kd}", f"OS {kd}", f"% {kd}", "Selisih", "Status", "Lama"]].astype({"Outlet": str, "Area": str, "Regional": str}).set_index("Outlet")
                x.columns = ["Area", "Regional", "Total akun", "Total OS", f"Akun {n}", f"OS {n}", f"{n} %", "Selisih MoM", "Status", "Bulan berturut-turut"]
                tab.append(dict(nama=f"Outlet {n}", judul=f"Outlet dengan {n}, posisi {lbl(k.posisi)}", df=x, baris="Outlet", persen=[f"{n} %"], bulat=["Total akun", f"Akun {n}", "Bulan berturut-turut"]))
        if A.mundur(k.posisi, 1) in k.bulan_pf:
            t, brs = A.kejadian(k.pf, [k.posisi], k.bulan_pf, "Semua penurunan", "Outlet")
            if len(brs):
                x = brs.sort_values("OS", ascending=False)[["Outlet", "Area", "Regional", "Kol Lalu", "Kol", "DPD", "Plafond", "Nasabah", "Sektor", "NoA", "OS"]]
                x = x.astype({c: str for c in x.columns[:9]}).set_index("Outlet")
                x.columns = ["Area", "Regional", "Kol bulan lalu", "Kol sekarang", "DPD", "Ticket size", "Nasabah", "Sektor", "Akun", "OS"]
                tab.append(dict(nama="Turun Kolektibilitas", judul=f"Kejadian turun kolektibilitas {lbl(k.posisi)} (Rp M)", df=x, baris="Outlet", bulat=["Akun"]))
                nar["Outlet yang turun kolektibilitas bulan ini"] = N.peristiwa(t, "Semua penurunan", "Outlet", lbl(k.posisi))
    if k.ada_pf and k.ada_bk:
        n_bln = next((i for i in (3, 1) if A.mundur(k.posisi, i) in k.bulan_pf), None)
        if n_bln:
            ac = A.mundur(k.posisi, n_bln)
            t = A.booking_vs_kualitas(k.bk, k.pf, k.posisi, ac, "FAR", "Outlet")
            x = t[t["Arah"] == "Memburuk"]
            pr = A.lbl_rentang(A.rentang_bulan(ac + pd.offsets.MonthEnd(1), k.posisi))
            nar["Booking tinggi dan kualitas memburuk"] = N.booking_kualitas(t, "Outlet", "FAR", pr, False)
            if len(x):
                r = _tabel_bvk(x, "Outlet", "FAR", ac, k.posisi).set_index("Outlet")
                tab.append(dict(nama="Booking vs Kualitas", judul=f"Outlet yang FAR-nya memburuk dan booking-nya, {pr}", df=r, baris="Outlet", persen=[c for c in r if c.endswith("%")], bulat=["Akun booking"]))
    if "tiket" in s:
        t = s["tiket"][["NoA Cair", "Cair", "NoA Aktif", "OS", "OS Kol2", "% Kol2", "OS NPF", "% NPF", "OS DPD30", "% DPD30"]]
        r = k.dp.loc[k.posisi]
        x = tot(_plaf(t), **{f"% {n}": r[f"% {n}"] for n in ("Kol2", "NPF", "DPD30")})
        tab.append(dict(nama="Ticket Size vs Kualitas", judul="Rasio Kol 2 per ticket size (%)", df=x, baris="Ticket size", grafik="column", seri=["% Kol2"], persen=[c for c in t if c.startswith("%")], bulat=["NoA Cair", "NoA Aktif"]))
    sub = f"Posisi {lbl(k.posisi)} · {k.teks_filter} · nilai dalam Rp miliar" + (" · DATA CONTOH (SIMULASI)" if ss.get("contoh") else "")
    return L.buat("Pemantauan KPP", sub, ring, nar, tab)
