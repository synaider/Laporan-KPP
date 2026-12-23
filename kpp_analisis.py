"""
Semua rumus Pemantauan KPP. Tidak ada kode tampilan di sini, jadi mudah diperiksa.

Satuan nilai mengikuti sumbernya: Rp miliar (Cair_M, OSPSAK_M, CKPN_M).
Booking adalah arus (dijumlah antarbulan), Portofolio adalah saldo (posisi akhir bulan).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from kpp_data import BARU

BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


# ------------------------------------------------------------------ format angka
def _id(s: str) -> str:
    return s.replace(",", "#").replace(".", ",").replace("#", ".")


def ada(v) -> bool:
    return v is not None and np.isfinite(v)


def angka(v, d=2) -> str:
    return _id(f"{v:,.{d}f}") if ada(v) else "–"


def bulat(v) -> str:
    return angka(v, 0)


def rp(v) -> str:
    return f"{'-' if v < 0 else ''}Rp {angka(abs(v))} M" if ada(v) else "–"


def pct(v, d=2) -> str:
    """v sudah dalam persen. Nilai kecil ditulis '<0,01%' supaya tidak terbaca nol."""
    if ada(v) and 0 < v < .5 * 10 ** -d:
        return f"<{angka(10 ** -d, d)}%"
    return f"{angka(v, d)}%" if ada(v) else "–"


def tanda(v, f=angka, **k) -> str:
    return ("+" if v > 0 else "") + f(v, **k) if ada(v) else "–"


def lbl(b) -> str:
    b = pd.Timestamp(b)
    return f"{BLN[b.month - 1]} {b:%y}"


def lbl_rentang(bs) -> str:
    return lbl(bs[0]) if len(bs) == 1 else f"{lbl(bs[0])}–{lbl(bs[-1])}"


def nama_plafond(s) -> str:
    return re.sub(r"^\s*\d+\.\s*", "", str(s)).replace("<=", "≤")


def bagi(a, b):
    """a / b * 100, aman untuk pembagi nol."""
    if np.isscalar(a) and np.isscalar(b):
        return a / b * 100 if b else np.nan
    a, b = pd.Series(a, dtype=float), pd.Series(b, dtype=float)
    return (a / b.where(b != 0)) * 100


# ------------------------------------------------------------------ deret bulanan
def rentang_bulan(awal, akhir) -> pd.DatetimeIndex:
    return pd.date_range(awal, akhir, freq="ME")


def mundur(b, n) -> pd.Timestamp:
    return pd.Timestamp(b) - pd.offsets.MonthEnd(n)


def deret_booking(bk: pd.DataFrame, bulan: pd.DatetimeIndex) -> pd.DataFrame:
    d = bk.groupby("Bulan")[["Cair", "NoA"]].sum().reindex(bulan, fill_value=0.0)
    d["Kumulatif"] = d["Cair"].cumsum()
    d["YTD"] = d.groupby(d.index.year)["Cair"].cumsum()
    d["Tiket"] = d["Cair"] / d["NoA"].where(d["NoA"] > 0) * 1000        # Rp juta per akun
    return d


NILAI_PORTO = ["OS", "NoA", "CKPN", "OS Kol2", "OS NPF", "OS FAR", "OS DPD30",
               "NoA Kol2", "NoA NPF", "NoA FAR", "NoA DPD30"]


def rasio(d: pd.DataFrame) -> pd.DataFrame:
    for k in ("Kol2", "NPF", "FAR", "DPD30"):
        d[f"% {k}"] = bagi(d[f"OS {k}"], d["OS"])
    d["% CKPN"] = bagi(d["CKPN"], d["OS"])
    d["Coverage"] = bagi(d["CKPN"], d["OS NPF"])
    return d


def deret_porto(pf: pd.DataFrame, bulan: pd.DatetimeIndex, ada_bulan=None) -> pd.DataFrame:
    """Bulan yang tidak ada di file = NaN; bulan yang ada tapi kosong setelah difilter = 0."""
    d = pf.groupby("Bulan")[NILAI_PORTO].sum().reindex(bulan)
    if ada_bulan is not None:
        d.loc[d.index.isin(ada_bulan)] = d.loc[d.index.isin(ada_bulan)].fillna(0.0)
    d = rasio(d)
    d["Δ OS"] = d["OS"].diff()
    d["MoM %"] = bagi(d["OS"].diff(), d["OS"].shift(1))
    return d


def kualitas_per(pf_pos: pd.DataFrame, dim) -> pd.DataFrame:
    """Kualitas pada satu posisi, dirinci per dimensi."""
    return rasio(pf_pos.groupby(dim, observed=True)[NILAI_PORTO].sum())


# ------------------------------------------------- pembanding MoM / QoQ / YoY / YTD / MTD
def jendela_booking(p) -> dict[str, tuple[list, list | None, str]]:
    """kode: (bulan berjalan, bulan pembanding, penjelasan)"""
    p = pd.Timestamp(p)
    awal_q = mundur(p, (p.month - 1) % 3)
    q = list(rentang_bulan(awal_q, p))
    y = list(rentang_bulan(pd.Timestamp(p.year, 1, 31), p))
    r3 = [mundur(p, i) for i in (2, 1, 0)]
    return {
        "MTD": ([p], None, "booking bulan berjalan"),
        "MoM": ([p], [mundur(p, 1)], "bulan ini vs bulan lalu"),
        "QTD": (q, [mundur(b, 3) for b in q], "triwulan berjalan vs periode sama triwulan lalu"),
        "3 bln": (r3, [mundur(b, 3) for b in r3], "3 bulan terakhir vs 3 bulan sebelumnya"),
        "YoY": ([p], [mundur(p, 12)], "bulan ini vs bulan yang sama tahun lalu"),
        "YTD": (y, [mundur(b, 12) for b in y], "sejak Januari vs periode sama tahun lalu"),
    }


def jendela_porto(p) -> dict[str, tuple[pd.Timestamp, str]]:
    p = pd.Timestamp(p)
    return {
        "MoM / MTD": (mundur(p, 1), "vs akhir bulan lalu"),
        "QTD": (mundur(p, (p.month - 1) % 3 + 1), "vs akhir triwulan lalu"),
        "3 bln": (mundur(p, 3), "vs 3 bulan lalu"),
        "YTD": (pd.Timestamp(p.year - 1, 12, 31), "vs akhir Desember tahun lalu"),
        "YoY": (mundur(p, 12), "vs bulan yang sama tahun lalu"),
    }


def banding_booking(bk, posisi, awal, nilai="Cair", dim=None, bk_acuan=None):
    """
    Pertumbuhan booking. Hasil per kode: Kini, Lalu, Selisih, % (satu baris per isi `dim`, atau satu baris total).

    Kalau bulan posisi belum penuh dan datanya harian, bulan pembanding dipotong di
    tanggal yang sama supaya adil. `bk_acuan` = data tanpa filter untuk mengecek hal itu.
    """
    acuan = bk if bk_acuan is None else bk_acuan
    tgl = acuan.loc[acuan["Bulan"] == posisi, "Tanggal"]
    batas = tgl.max().day if len(tgl) else 31
    lalu = acuan.loc[acuan["Bulan"] == mundur(posisi, 1), "Tanggal"]
    potong = bool(len(tgl)) and tgl.max() < posisi and lalu.nunique() > 1

    kunci = bk[dim] if dim else pd.Series("Total", index=bk.index)
    p = bk.groupby([kunci, "Bulan"], observed=True)[nilai].sum().unstack("Bulan", fill_value=0.0)
    ps = p
    if potong:
        m = bk["Tanggal"].dt.day <= batas
        ps = bk[m].groupby([kunci[m], "Bulan"], observed=True)[nilai].sum().unstack("Bulan", fill_value=0.0).reindex(p.index, fill_value=0.0)

    def jml(tabel, bulan):
        return tabel.reindex(columns=pd.DatetimeIndex(bulan), fill_value=0.0).sum(axis=1)

    out = {}
    for kode, (kini, dulu, ket) in jendela_booking(posisi).items():
        d = pd.DataFrame({"Kini": jml(p, kini)})
        cat = ""
        if dulu is None:
            d["Lalu"] = np.nan
        elif max(dulu) < awal:
            d["Lalu"], cat = np.nan, f"belum ada data {lbl_rentang(dulu)}"
        else:
            d["Lalu"] = jml(p, dulu[:-1]) + jml(ps, dulu[-1:]) if len(dulu) > 1 else jml(ps, dulu)
            if min(dulu) < awal:
                cat = f"pembanding baru ada sejak {lbl(awal)}"
        d["Selisih"] = d["Kini"] - d["Lalu"]
        d["%"] = bagi(d["Selisih"], d["Lalu"])
        sd = f" s.d. tgl {batas}" if potong else ""                    # bulan berjalan belum penuh
        d.attrs = {"kini": lbl_rentang(kini) + sd, "lalu": lbl_rentang(dulu) + sd if dulu else "", "ket": ket, "catatan": cat}
        out[kode] = d
    return out, potong


def banding_porto(pf, posisi, ada_bulan, nilai="OS", dim=None):
    kunci = pf[dim] if dim else pd.Series("Total", index=pf.index)
    p = pf.groupby([kunci, "Bulan"], observed=True)[nilai].sum().unstack("Bulan", fill_value=0.0)
    kini = p[posisi] if posisi in p else pd.Series(0.0, index=p.index)
    out = {}
    for kode, (b, ket) in jendela_porto(posisi).items():
        d = pd.DataFrame({"Kini": kini})
        tersedia = b in ada_bulan
        d["Lalu"] = (p[b] if b in p else 0.0) if tersedia else np.nan
        d["Selisih"] = d["Kini"] - d["Lalu"]
        d["%"] = bagi(d["Selisih"], d["Lalu"])
        d.attrs = {"kini": lbl(posisi), "lalu": lbl(b), "ket": ket, "catatan": "" if tersedia else f"belum ada posisi {lbl(b)}"}
        out[kode] = d
    return out


# ------------------------------------------------------------------ roll rate
ALUR = [("Kol 1 → Kol 2", ["1"], ["2A", "2B", "2C", "2"]),
        ("Kol 2A → 2B", ["2A"], ["2B"]),
        ("Kol 2B → 2C", ["2B"], ["2C"]),
        ("Kol 2C → NPF", ["2C"], ["NPF"])]
URUT_KOL = ["1", "2A", "2B", "2C", "2", "NPF"]


def roll_rate(pf, bulan, ada_bulan, basis="OS") -> dict[str, pd.DataFrame]:
    """
    Rumus di papan tulis:  downgrade ke bucket tujuan di bulan n  /  saldo bucket asal di bulan n-1.
    Pembilang dibaca dari KolCIF_BulanLalu -> KolCIF pada baris bulan n.
    """
    bulan = pd.DatetimeIndex(bulan)
    luas = pd.DatetimeIndex([mundur(bulan[0], 1)]).append(bulan)
    saldo = pf.groupby(["Bulan", "Kol R"], observed=True)[basis].sum().unstack(fill_value=0.0).reindex(luas)
    punya = luas.isin(ada_bulan)
    saldo.loc[punya] = saldo.loc[punya].fillna(0.0)               # bulan yang tidak ada di file tetap NaN
    pindah = pf.groupby(["Bulan", "Lalu R", "Kol R"], observed=True)[basis].sum()

    def ambil(asal, tujuan):
        s = pd.Series(0.0, index=bulan)
        for a in asal:
            for t in tujuan:
                try:
                    s = s.add(pindah.xs((a, t), level=("Lalu R", "Kol R")).reindex(bulan, fill_value=0.0))
                except KeyError:
                    pass
        return s

    def dasar(asal):
        return saldo.reindex(columns=asal).sum(axis=1, min_count=1).shift(1).reindex(bulan)

    out = {}
    for nama, asal, tujuan in ALUR + [("Kol 2 → Kol 1 (membaik)", ["2A", "2B", "2C", "2"], ["1"])]:
        b, d = ambil(asal, tujuan), dasar(asal)
        b = b.where(d.notna())
        out[nama] = pd.DataFrame({"Pindah": b, "Basis": d, "Rate": bagi(b, d)})
    return out


def matriks_migrasi(pf, posisi, ada_bulan, basis="OS"):
    """Baris = kolektibilitas bulan lalu, kolom = bulan ini. Hasil: nilai, persen terhadap saldo bulan lalu."""
    kini = pf[pf["Bulan"] == posisi]
    m = kini.groupby(["Lalu R", "Kol R"], observed=True)[basis].sum().unstack(fill_value=0.0)
    kol = [k for k in URUT_KOL if k in m.columns]
    brs = [k for k in URUT_KOL if k in m.index] + ([BARU] if BARU in m.index else [])
    m = m.reindex(index=brs, columns=kol, fill_value=0.0)
    lalu = mundur(posisi, 1)
    if lalu not in ada_bulan:
        return m, None
    s = pf[pf["Bulan"] == lalu].groupby("Kol R", observed=True)[basis].sum()
    persen = m.drop(index=BARU, errors="ignore").copy()
    return m, persen.div(s.reindex(persen.index), axis=0) * 100


# ------------------------------------------------------------------ ticket size
def ticket_vs_kualitas(bk, pf_pos, dim="Plafond") -> pd.DataFrame:
    """Booking kumulatif s.d. posisi disandingkan dengan kualitas portofolio pada posisi itu."""
    a = bk.groupby(dim, observed=True)[["NoA", "Cair"]].sum().rename(columns={"NoA": "NoA Cair"})
    b = kualitas_per(pf_pos, dim).rename(columns={"NoA": "NoA Aktif"})
    return a.join(b, how="outer").fillna({c: 0.0 for c in ["NoA Cair", "Cair", "NoA Aktif", "OS", "OS Kol2", "OS NPF", "OS DPD30", "OS FAR"]}).sort_index()


# ------------------------------------------------------------------ kuota
def utilisasi(bk_nasional, posisi, kuota):
    """Kuota berlaku per tahun, jadi pembandingnya booking YTD nasional tanpa filter."""
    t = pd.Timestamp(posisi).year
    d = bk_nasional[(bk_nasional["Bulan"].dt.year == t) & (bk_nasional["Bulan"] <= posisi)]
    per = d.groupby("Bulan")["Cair"].sum()
    ytd = float(per.sum())
    laju = float(per.reindex([mundur(posisi, i) for i in range(3)], fill_value=0.0).mean())
    sisa = kuota - ytd
    return {"ytd": ytd, "kuota": kuota, "sisa": sisa, "%": ytd / kuota * 100 if kuota else np.nan,
            "laju": laju, "bulan_habis": sisa / laju if laju > 0 and sisa > 0 else (0.0 if sisa <= 0 else np.nan),
            "bulan_sisa": 12 - pd.Timestamp(posisi).month}


# ------------------------------------------------------------------ pivot
def pivot_tahun(bk, dim) -> pd.DataFrame:
    """Pivot seperti di sheet Pivot Booking KPP: baris = dimensi, kolom = tahun."""
    p = bk.assign(Tahun=bk["Bulan"].dt.year).groupby([dim, "Tahun"], observed=True)["Cair"].sum().unstack(fill_value=0.0)
    p.columns = [str(c) for c in p.columns]
    p["Total"] = p.sum(axis=1)
    p["Porsi %"] = bagi(p["Total"], pd.Series(p["Total"].sum(), index=p.index))
    return p


def pivot_bulan(df, dim, nilai, bulan) -> pd.DataFrame:
    p = df.groupby([dim, "Bulan"], observed=True)[nilai].sum().unstack(fill_value=0.0)
    return p.reindex(columns=pd.DatetimeIndex(bulan), fill_value=0.0)


# ------------------------------------------------------------------ monitoring: siapa & di mana
MASALAH = {"NPF": "NPF", "Kol 2": "Kol2", "DPD lebih dari 30": "DPD30", "FAR": "FAR"}
TINGKAT = {"Regional": ["Regional"], "Area": ["Regional", "Area"], "Outlet": ["Regional", "Area", "Outlet"]}
_URUT = {"1": 0, "2A": 1, "2": 1, "2B": 2, "2C": 3, "NPF": 4}
KEJADIAN = {**{n: (a, t) for n, a, t in ALUR},
            "Semua penurunan": (["1", "2A", "2", "2B", "2C"], None),
            "Membaik": (["2A", "2", "2B", "2C", "NPF"], None)}


def _polos(x):
    """Indeks kategori -> teks biasa, supaya pencocokan antar tabel aman walau salah satunya kosong."""
    i = x.index
    if isinstance(i, pd.MultiIndex):
        x.index = pd.MultiIndex.from_arrays([i.get_level_values(n).astype(object) for n in range(i.nlevels)], names=i.names)
    else:
        x.index = pd.Index(i.astype(object), name=i.name)
    return x


def daftar_masalah(pf, posisi, ada_bulan, kode, tingkat) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Unit (regional / area / outlet) yang punya masalah `kode` pada posisi itu.
    Kolom Lama = berapa bulan berturut-turut masalahnya ada. Hasil kedua = unit yang bulan lalu bermasalah dan kini bersih.
    """
    kol = TINGKAT[tingkat]
    t = rasio(_polos(pf[pf["Bulan"] == posisi].groupby(kol, observed=True)[NILAI_PORTO].sum()))
    lalu_b = mundur(posisi, 1)
    per = _polos(pf[pf[f"NoA {kode}"] > 0].groupby([*kol, "Bulan"], observed=True)[f"OS {kode}"].sum().unstack("Bulan"))
    if lalu_b in ada_bulan:
        lalu = per[lalu_b] if lalu_b in per else pd.Series(np.nan, index=per.index)
        t["Lalu"] = lalu.reindex(t.index).fillna(0.0)
    else:
        lalu = pd.Series(dtype=float)
        t["Lalu"] = np.nan
    t["Selisih"] = t[f"OS {kode}"] - t["Lalu"]
    urut = [b for b in pd.date_range(min(ada_bulan), posisi, freq="ME")[::-1]]
    ada_ = per.reindex(columns=pd.DatetimeIndex(urut)).notna().to_numpy()
    lama = pd.Series(np.cumprod(ada_, axis=1).sum(axis=1) if ada_.size else [], index=per.index, dtype=float)
    t["Lama"] = lama.reindex(t.index).fillna(0)
    r = t["Selisih"] / t["Lalu"].where(t["Lalu"] > 0)
    t["Status"] = np.select([t["Lalu"].isna(), t["Lalu"] == 0, r > .02, r < -.02], ["–", "Baru", "Bertambah", "Berkurang"], "Tetap")
    pulih = pd.DataFrame({"Lalu": lalu[lalu > 0]}) if len(lalu) else pd.DataFrame(columns=["Lalu"])
    kena = t[t[f"NoA {kode}"] > 0].sort_values(f"OS {kode}", ascending=False)
    pulih = pulih[~pulih.index.isin(kena.index)]
    return kena, pulih


def saring_kejadian(pf, bulan, jenis) -> pd.DataFrame:
    """Baris Portofolio yang kolektibilitasnya berpindah pada bulan-bulan itu."""
    d = pf[pf["Bulan"].isin(bulan)]
    if d.empty:
        return d
    asal, tujuan = KEJADIAN[jenis]
    if tujuan:
        return d[d["Lalu R"].isin(asal).to_numpy() & d["Kol R"].isin(tujuan).to_numpy()]
    x = pd.to_numeric(d["Lalu R"].astype(object).map(_URUT)).to_numpy(float)
    y = pd.to_numeric(d["Kol R"].astype(object).map(_URUT)).to_numpy(float)
    return d[(y > x) if jenis == "Semua penurunan" else (y < x)]


def kejadian(pf, bulan, ada_bulan, jenis, tingkat) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Ringkasan per unit + baris rincinya.
    Persen = nilai yang berpindah ÷ saldo bucket asal unit itu di bulan sebelumnya (rumus roll rate, dijumlah kalau lebih dari satu bulan).
    """
    bulan = [b for b in bulan if mundur(b, 1) in ada_bulan]
    baris = saring_kejadian(pf, bulan, jenis)
    kol = TINGKAT[tingkat]
    dasar = pf[pf["Bulan"].isin([mundur(b, 1) for b in bulan]) & pf["Kol R"].isin(KEJADIAN[jenis][0])]
    b0 = _polos(dasar.groupby(kol, observed=True)[["NoA", "OS"]].sum())
    t = _polos(baris.groupby(kol, observed=True)[["NoA", "OS"]].sum())
    t = t[t["NoA"] > 0]
    t["Basis NoA"], t["Basis OS"] = b0["NoA"].reindex(t.index), b0["OS"].reindex(t.index)
    t["% OS"], t["% NoA"] = bagi(t["OS"], t["Basis OS"]), bagi(t["NoA"], t["Basis NoA"])
    t["Bulan"] = _polos(baris.groupby(kol, observed=True)["Bulan"].nunique()).reindex(t.index)
    t.attrs = {"basis_os": b0["OS"].sum(), "basis_noa": b0["NoA"].sum(), "basis_ro": dasar.groupby("Regional", observed=True)["OS"].sum().to_dict()}
    return t.sort_values("OS", ascending=False), baris


def pola_kejadian(pf, bulan, ada_bulan, jenis, dim, nilai="OS", persen=False) -> pd.DataFrame:
    """Matriks unit x bulan untuk melihat kejadian yang berulang."""
    bulan = pd.DatetimeIndex([b for b in bulan if mundur(b, 1) in ada_bulan])
    p = _polos(saring_kejadian(pf, bulan, jenis).groupby([dim, "Bulan"], observed=True)[nilai].sum().unstack(fill_value=0.0)).reindex(columns=bulan, fill_value=0.0)
    if not persen or p.empty:
        return p
    d = _polos(pf[pf["Kol R"].isin(KEJADIAN[jenis][0])].groupby([dim, "Bulan"], observed=True)[nilai].sum().unstack(fill_value=0.0))
    d = d.reindex(index=p.index, columns=pd.DatetimeIndex([mundur(b, 1) for b in bulan]), fill_value=0.0)
    return pd.DataFrame(np.where(d > 0, p.to_numpy() / np.where(d > 0, d, 1) * 100, 0.0), index=p.index, columns=bulan)


# ------------------------------------------------------------------ booking tinggi vs kualitas memburuk
KELOMPOK = ["Booking tinggi, memburuk", "Booking rendah, memburuk", "Booking tinggi, terjaga", "Booking rendah, terjaga"]
ARAH = ["Membaik", "Tetap", "Memburuk"]
TARAF = ["Booking tinggi", "Booking rendah", "Tidak ada booking"]
PEKA = .005                     # perubahan sampai Rp 5 juta atau 0,005 poin persen dianggap tetap


def booking_vs_kualitas(bk, pf, posisi, acuan, kode, tingkat, persen=False, batas="rata") -> pd.DataFrame:
    """
    Per unit: booking setelah `acuan` sampai `posisi`, disandingkan dengan perubahan kualitas dari `acuan` ke `posisi`.
    Keduanya dihitung sendiri-sendiri lalu dicocokkan lewat nama unit, bukan per rekening.

    Ubah = selisih rasio dalam poin persen (persen=True) atau selisih nominal OS bermasalah dalam Rp M.
    Booking tinggi = di atas rata-rata unit yang booking pada periode itu, atau 25% teratas (batas="atas").
    """
    kol = TINGKAT[tingkat]
    a = _polos(bk[(bk["Bulan"] > acuan) & (bk["Bulan"] <= posisi)].groupby(kol, observed=True)[["Cair", "NoA"]].sum()).rename(columns={"NoA": "NoA Cair"})
    ukur = ["OS", f"OS {kode}", f"NoA {kode}"]
    kini, lalu = (_polos(pf[pf["Bulan"] == b].groupby(kol, observed=True)[ukur].sum()) for b in (posisi, acuan))
    kini.columns, lalu.columns = ["OS", "Kini", "Akun Kini"], ["OS Lalu", "Lalu", "Akun Lalu"]
    t = pd.concat([a, kini, lalu], axis=1).fillna(0.0)
    t = t[(t[["Cair", "OS", "OS Lalu"]] > 0).any(axis=1)]
    t["% Kini"], t["% Lalu"] = bagi(t["Kini"], t["OS"]).fillna(0.0), bagi(t["Lalu"], t["OS Lalu"]).fillna(0.0)
    t["Selisih"], t["Selisih %"] = t["Kini"] - t["Lalu"], t["% Kini"] - t["% Lalu"]
    t["Ubah"] = t["Selisih %" if persen else "Selisih"]
    t["Arah"] = np.select([t["Ubah"] > PEKA, t["Ubah"] < -PEKA], ["Memburuk", "Membaik"], "Tetap")
    ada_booking = t.loc[t["Cair"] > 0, "Cair"]
    garis_ = float(ada_booking.quantile(.75) if batas == "atas" else ada_booking.mean()) if len(ada_booking) else 0.0
    t["Taraf"] = np.select([t["Cair"] > garis_, t["Cair"] > 0], TARAF[:2], TARAF[2])
    buruk, tinggi = t["Arah"] == "Memburuk", t["Taraf"] == TARAF[0]
    t["Kelompok"] = np.select([buruk & tinggi, buruk, tinggi], KELOMPOK[:3], KELOMPOK[3])
    t.attrs = {"batas": garis_}
    return t.sort_values("Cair", ascending=False)


def matriks_booking(t) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Jumlah unit dan nilai booking menurut taraf booking (baris) dan arah kualitas (kolom)."""
    g = t.groupby(["Taraf", "Arah"])["Cair"].agg(["size", "sum"])
    n, v = (g[c].unstack(fill_value=0).reindex(index=TARAF, columns=ARAH, fill_value=0).astype(float) for c in ("size", "sum"))
    return n, v
