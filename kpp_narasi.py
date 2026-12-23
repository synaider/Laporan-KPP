"""
Interpretasi otomatis. Kalimatnya disusun dari angka hasil hitungan (ikut filter),
jadi berubah sendiri setiap data atau filter diganti.

Tiap poin = (status, teks). Status: baik / waspada / kritis / info.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import kpp_analisis as A
from kpp_analisis import ada, angka, bulat, lbl, nama_plafond, pct, rp, tanda


def _porsi(s: pd.Series) -> pd.Series:
    return A.bagi(s, pd.Series(s.sum(), index=s.index)).sort_values(ascending=False)


def _daftar(x) -> str:
    x = [str(i) for i in x]
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " dan " + x[-1]


# ---------------------------------------------------------------- penyaluran
def tren_booking(d: pd.DataFrame, bnd: dict) -> list:
    out = []
    pos = d.index[-1]
    if d["Cair"].sum() == 0:
        return [("info", "Tidak ada booking pada filter ini.")]
    m = bnd["MoM"].iloc[0] if len(bnd["MoM"]) else None
    if m is not None and ada(m["%"]):
        arah = "naik" if m["Selisih"] >= 0 else "turun"
        out.append(("baik" if m["Selisih"] >= 0 else "waspada",
                    f"Booking {bnd['MoM'].attrs['kini']} {rp(m['Kini'])}, {arah} {pct(abs(m['%']), 1)} dibanding {bnd['MoM'].attrs['lalu']} ({rp(m['Lalu'])})."))
    t = bnd["3 bln"].iloc[0]
    if ada(t["%"]) and not bnd["3 bln"].attrs["catatan"]:
        arah = "menguat" if t["Selisih"] >= 0 else "melemah"
        out.append(("baik" if t["Selisih"] >= 0 else "waspada",
                    f"Momentum tiga bulan terakhir {arah}: {rp(t['Kini'])} dibanding {rp(t['Lalu'])} pada tiga bulan sebelumnya ({tanda(t['%'], pct, d=1)})."))
    puncak = d["Cair"].idxmax()
    out.append(("info", f"Puncak booking ada di {lbl(puncak)} ({rp(d['Cair'].max())}). Rata-rata per bulan {rp(d['Cair'].mean())}."))
    y = bnd["YoY"].iloc[0]
    if ada(y["%"]):
        out.append(("info", f"Secara YoY, booking {lbl(pos)} {tanda(y['%'], pct, d=1)} dibanding {bnd['YoY'].attrs['lalu']}."))
    else:
        out.append(("info", f"YoY belum bisa dihitung: {bnd['YoY'].attrs['catatan'] or 'pembandingnya nol'}."))
    return out


def wilayah(per: pd.Series, tingkat: str, n: int) -> list:
    per = per[per > 0].sort_values(ascending=False)
    if per.empty:
        return [("info", "Tidak ada booking pada filter ini.")]
    if len(per) == 1:
        return [("info", f"Filter hanya memuat satu {tingkat}: {per.index[0]} ({rp(per.iloc[0])}).")]
    p = _porsi(per)
    if len(per) <= n:
        return [("info", f"Urutan {len(per)} {tingkat}: " + _daftar([f"{i} ({pct(v, 1)})" for i, v in p.items()]) + ".")]
    atas = p.head(n)
    out = [("info", f"{n} {tingkat} terbesar: " + _daftar([f"{i} ({pct(v, 1)})" for i, v in atas.items()])
            + f". Gabungannya {pct(atas.sum(), 1)} dari total.")]
    if len(per) > 2 * n:
        rata = n / len(per) * 100
        if atas.sum() > 1.5 * rata:
            out.append(("waspada", f"Penyaluran terpusat: kalau merata, {n} {tingkat} hanya memegang {pct(rata, 1)}."))
        bawah = p.tail(n)
        out.append(("info", "Penetrasi terendah: " + _daftar([f"{i} ({pct(v, 1)})" for i, v in bawah[::-1].items()])
                    + ". Ini ruang tumbuh terbesar kalau potensi pasarnya mendukung."))
    return out


def nasabah(per: pd.Series, per_wil: pd.DataFrame | None = None) -> list:
    if per.sum() == 0:
        return [("info", "Tidak ada booking pada filter ini.")]
    p = _porsi(per)
    baru = next((i for i in p.index if "new" in str(i).lower()), None)
    out = [("info", " dan ".join(f"{i} {pct(v, 1)} ({rp(per[i])})" for i, v in p.items()) + " dari total booking.")]
    if baru is not None:
        if p[baru] < 30:
            out.append(("waspada", f"Porsi New to Bank baru {pct(p[baru], 1)}. KPP lebih banyak dipakai nasabah lama, jadi perannya untuk akuisisi nasabah baru masih terbatas."))
        else:
            out.append(("baik", f"KPP ikut menarik nasabah baru: {pct(p[baru], 1)} booking berasal dari New to Bank."))
        if per_wil is not None and baru in per_wil and len(per_wil) > 2:
            r = A.bagi(per_wil[baru], per_wil.sum(axis=1)).dropna().sort_values(ascending=False)
            if len(r) > 1:
                out.append(("info", f"Porsi New to Bank tertinggi di {r.index[0]} ({pct(r.iloc[0], 1)}), terendah di {r.index[-1]} ({pct(r.iloc[-1], 1)})."))
    return out


def sektor(per: pd.Series) -> list:
    per = per[per > 0]
    if per.empty:
        return [("info", "Tidak ada booking pada filter ini.")]
    p = _porsi(per)
    out = [("waspada" if p.iloc[0] > 50 else "info",
            f"{p.index[0]} memegang {pct(p.iloc[0], 1)} booking"
            + (". Lebih dari separuh penyaluran bergantung pada satu sektor, jadi kualitasnya peka terhadap daya beli." if p.iloc[0] > 50 else "."))]
    if len(p) > 3:
        kecil = p[p < 1]
        out.append(("info", f"Tiga sektor teratas mencakup {pct(p.head(3).sum(), 1)}."
                    + (f" Ada {len(kecil)} sektor dengan porsi di bawah 1%." if len(kecil) else "")))
        kons = next((i for i in p.index if "konstruksi" in i.lower()), None)
        if kons is not None:
            out.append(("info", f"Sektor Konstruksi, yang paling dekat dengan ekosistem perumahan, baru {pct(p[kons], 2)} ({rp(per[kons])})."))
    return out


def plafond(per: pd.Series, noa: pd.Series) -> list:
    per = per[per > 0]
    if per.empty:
        return [("info", "Tidak ada booking pada filter ini.")]
    p = _porsi(per)
    tiket = per.sum() / noa.sum() * 1000 if noa.sum() else np.nan
    out = [("waspada" if p.iloc[0] > 50 else "info",
            f"Plafond {nama_plafond(p.index[0])} mendominasi dengan {pct(p.iloc[0], 1)} nilai booking"
            f" ({pct(noa.get(p.index[0], 0) / noa.sum() * 100, 1)} dari jumlah akun).")]
    out.append(("info", f"Rata-rata pencairan {angka(tiket, 0)} juta per akun."))
    return out


def kuota(u: dict, tahun: int) -> list:
    if not u["kuota"]:
        return [("info", f"Isi kuota {tahun} di panel kiri, bagian Kuota & batas pantau, untuk menghitung utilisasi.")]
    out = [("kritis" if u["%"] >= 100 else "waspada" if u["%"] >= 90 else "info",
            f"Booking YTD {tahun} {rp(u['ytd'])} sudah memakai {pct(u['%'], 1)} kuota. Sisa {rp(max(u['sisa'], 0))}.")]
    if u["sisa"] <= 0:
        out.append(("kritis", "Kuota sudah terlampaui. Pastikan ada tambahan kuota sebelum booking berikutnya."))
    elif ada(u["bulan_habis"]) and u["bulan_sisa"] > 0:
        cukup = u["bulan_habis"] >= u["bulan_sisa"]
        out.append(("info" if cukup else "waspada",
                    f"Dengan laju {rp(u['laju'])} per bulan (rata-rata 3 bulan), sisa kuota cukup untuk sekitar {angka(u['bulan_habis'], 1)} bulan, "
                    f"sementara tahun {tahun} tersisa {u['bulan_sisa']} bulan" + ("." if cukup else ". Ada risiko kuota habis sebelum tutup tahun.")))
    return out


# ---------------------------------------------------------------- portofolio
def tren_os(d: pd.DataFrame, bnd: dict) -> list:
    d = d.dropna(subset=["OS"])
    if d.empty or d["OS"].iloc[-1] == 0:
        return [("info", "Tidak ada outstanding pada filter ini.")]
    pos, k = d.index[-1], d.iloc[-1]
    m, y = bnd["MoM / MTD"].iloc[0], bnd["YTD"].iloc[0]
    out = []
    if ada(m["Selisih"]):
        out.append(("baik" if m["Selisih"] >= 0 else "waspada",
                    f"OS {lbl(pos)} {rp(k['OS'])} dari {bulat(k['NoA'])} akun, {tanda(m['%'], pct, d=1)} MoM ({tanda(m['Selisih'], rp)})."))
    else:
        out.append(("info", f"OS {lbl(pos)} {rp(k['OS'])} dari {bulat(k['NoA'])} akun."))
    if ada(y["%"]):
        out.append(("info", f"Sejak {bnd['YTD'].attrs['lalu']}, OS bertambah {rp(y['Selisih'])} atau {angka(y['Kini'] / y['Lalu'], 1)} kali lipat. "
                    "Persentase YTD terlihat sangat besar karena basis awalnya kecil, jadi kenaikan nominal lebih layak dijadikan acuan."
                    if y["%"] > 300 else f"YTD {tanda(y['%'], pct, d=1)} ({tanda(y['Selisih'], rp)})."))
    turun = d.index[d["Δ OS"] < 0]
    if len(turun):
        out.append(("waspada", "OS sempat turun di " + _daftar([lbl(b) for b in turun])
                    + ". Artinya angsuran dan pelunasan lebih besar daripada booking baru pada bulan itu."))
    g = d["MoM %"].dropna()
    if len(g) >= 6 and g.iloc[-3:].mean() < g.iloc[-6:-3].mean():
        out.append(("info", f"Laju tumbuh melandai: rata-rata MoM tiga bulan terakhir {pct(g.iloc[-3:].mean(), 1)}, sebelumnya {pct(g.iloc[-6:-3].mean(), 1)}."))
    elif len(g) >= 6:
        out.append(("baik", f"Laju tumbuh menguat: rata-rata MoM tiga bulan terakhir {pct(g.iloc[-3:].mean(), 1)}, sebelumnya {pct(g.iloc[-6:-3].mean(), 1)}."))
    return out


def _status(v, batas):
    return "kritis" if v >= batas else "waspada" if v >= .6 * batas else "baik"


def kualitas(d: pd.DataFrame, batas: dict) -> list:
    d = d.dropna(subset=["OS"])
    if d.empty or d["OS"].iloc[-1] == 0:
        return [("info", "Tidak ada outstanding pada filter ini.")]
    k = d.iloc[-1]
    out = []
    for kol, nama in (("NPF", "NPF"), ("Kol2", "Kol 2"), ("FAR", "FAR")):
        v = k[f"% {kol}"]
        out.append((_status(v, batas[kol]), f"{nama} {pct(v)} ({rp(k[f'OS {kol}'])}, {bulat(k[f'NoA {kol}'])} akun), batas pantau {pct(batas[kol], 1)}."))
    s = d["% Kol2"].dropna()
    naik = 0
    while naik + 1 < len(s) and s.iloc[-1 - naik] > s.iloc[-2 - naik]:
        naik += 1
    if naik >= 3:
        out.append(("waspada", f"Rasio Kol 2 naik {naik} bulan berturut-turut, dari {pct(s.iloc[-1 - naik])} ke {pct(s.iloc[-1])}. Levelnya bisa saja masih rendah, tetapi arahnya perlu dijaga."))
    muda = d["OS"].iloc[-4] / k["OS"] * 100 if len(d) >= 4 else np.nan
    if ada(muda) and muda < 85:
        out.append(("info", f"Portofolio masih muda: OS tiga bulan lalu baru {pct(muda, 0)} dari posisi sekarang. Rasio NPF ikut tertekan oleh OS baru yang belum sempat menunggak, "
                    "jadi roll rate lebih jujur dibaca daripada NPF saja."))
    if k["OS NPF"] > 0:
        c = k["Coverage"]
        out.append(("baik" if c >= 100 else "waspada", f"CKPN {rp(k['CKPN'])} ({pct(k['% CKPN'])} dari OS)"
                    + (", jauh di atas OS NPF." if c > 1000 else f", atau {angka(c / 100, 1)} kali OS NPF.")))
    return out


def kualitas_wilayah(t: pd.DataFrame, tingkat: str) -> list:
    t = t[t["OS"] > 0]
    if len(t) < 2:
        return []
    out = []
    nas = t["OS Kol2"].sum() / t["OS"].sum() * 100
    k2 = t["% Kol2"].sort_values(ascending=False)
    if k2.iloc[0] > 0:
        di_atas = k2[k2 > nas]
        out.append(("waspada", f"Kol 2 tertinggi di {k2.index[0]} ({pct(k2.iloc[0])}). {len(di_atas)} dari {len(t)} {tingkat} berada di atas rata-rata {pct(nas)}."))
        nihil = t.index[(t["OS Kol2"] == 0) & (t["OS NPF"] == 0)]
        if len(nihil):
            out.append(("baik", f"{len(nihil)} {tingkat} bersih tanpa Kol 2 maupun NPF" + (f": {_daftar(nihil)}." if len(nihil) <= 4 else ".")))
    else:
        out.append(("baik", f"Semua {tingkat} bersih tanpa Kol 2."))
    n = t.index[t["OS NPF"] > 0]
    if len(n):
        out.append(("waspada", f"NPF berasal dari {len(n)} {tingkat}: " + _daftar([f"{i} ({rp(t.loc[i, 'OS NPF'])})" for i in t.loc[n, 'OS NPF'].nlargest(3).index]) + "."))
    return out


# ---------------------------------------------------------------- roll rate
def roll(rr: dict, rr_noa: dict, posisi) -> list:
    out = []
    ada_basis = False
    for nama in [a[0] for a in A.ALUR]:
        d, n = rr[nama], rr_noa[nama]
        if posisi not in d.index or not ada(d.loc[posisi, "Rate"]):
            continue
        ada_basis = True
        r, basis_akun, akun = d.loc[posisi, "Rate"], n.loc[posisi, "Basis"], n.loc[posisi, "Pindah"]
        lalu = d["Rate"].shift(1).get(posisi)
        teks = f"{nama}: {pct(r)} ({bulat(akun)} dari {bulat(basis_akun)} akun)"
        if ada(lalu):
            teks += f", bulan lalu {pct(lalu)}"
        if basis_akun < 30:
            out.append(("info", teks + ". Basisnya kecil, jadi lihat jumlah akunnya, bukan persennya."))
        else:
            out.append(("waspada" if ada(lalu) and r > lalu else "baik", teks + "."))
    if not ada_basis:
        return [("info", "Roll rate butuh posisi bulan sebelumnya. Pastikan Portofolio berisi minimal dua bulan berurutan.")]
    s = rr["Kol 1 → Kol 2"]["Rate"].dropna()
    if len(s) >= 6:
        a, b = s.iloc[-3:].mean(), s.iloc[-6:-3].mean()
        if a > b:
            out.append(("waspada", f"Arus masuk ke Kol 2 meningkat: rata-rata tiga bulan terakhir {pct(a)}, sebelumnya {pct(b)}. Ini sinyal paling awal sebelum NPF bergerak."))
        else:
            out.append(("baik", f"Arus masuk ke Kol 2 terkendali: rata-rata tiga bulan terakhir {pct(a)}, sebelumnya {pct(b)}."))
    c = rr_noa["Kol 2 → Kol 1 (membaik)"]
    if posisi in c.index and ada(c.loc[posisi, "Rate"]):
        out.append(("info", f"Dari {bulat(c.loc[posisi, 'Basis'])} akun Kol 2 bulan lalu, {bulat(c.loc[posisi, 'Pindah'])} kembali lancar bulan ini."))
    return out


# ---------------------------------------------------------------- ticket size
def tiket(t: pd.DataFrame, plaf=True) -> list:
    t = t[t["OS"] > 0]
    if len(t) < 2:
        return [("info", "Butuh minimal dua kelompok untuk dibandingkan.")]
    f = nama_plafond if plaf else str
    out = []
    p = _porsi(t["OS"])
    out.append(("info", f"{f(p.index[0])} memegang {pct(p.iloc[0], 1)} OS dan {pct(t.loc[p.index[0], 'NoA Aktif'] / t['NoA Aktif'].sum() * 100, 1)} akun aktif."))
    k = t["% Kol2"].sort_values(ascending=False)
    if k.iloc[0] > 0:
        out.append(("waspada", f"Rasio Kol 2 tertinggi di {f(k.index[0])} ({pct(k.iloc[0])}, {bulat(t.loc[k.index[0], 'NoA Kol2'])} akun), terendah di {f(k.index[-1])} ({pct(k.iloc[-1])})."))
        nom = t["OS Kol2"].sort_values(ascending=False)
        if nom.index[0] != k.index[0]:
            out.append(("info", f"Secara nominal, Kol 2 terbesar justru di {f(nom.index[0])} ({rp(nom.iloc[0])}). Rasio menunjukkan tingkat risiko, nominal menunjukkan besar dampaknya."))
    d = t["% DPD30"].sort_values(ascending=False)
    if d.iloc[0] > 0:
        out.append(("waspada", f"Tunggakan lebih dari 30 hari paling tinggi di {f(d.index[0])} ({pct(d.iloc[0])}, {rp(t.loc[d.index[0], 'OS DPD30'])})."))
    if t["NoA Kol2"].sum() < 30:
        out.append(("info", f"Total akun Kol 2 baru {bulat(t['NoA Kol2'].sum())}. Perbedaan antar kelompok masih bisa kebetulan, jadi pakai sebagai petunjuk awal."))
    return out


# ---------------------------------------------------------------- pertumbuhan per dimensi
def pertumbuhan(t: pd.DataFrame, kode: str, dim: str, f) -> list:
    x = t.dropna(subset=["Selisih"])
    if x.empty:
        return [("info", f"{kode} belum bisa dihitung: {t.attrs.get('catatan') or 'pembandingnya tidak ada'}.")]
    s = x["Selisih"].sort_values(ascending=False)
    out = [("info", f"Total {kode}: {tanda(s.sum(), f)} ({x.attrs.get('lalu', '')} ke {x.attrs.get('kini', '')}).")]
    if s.iloc[0] > 0:
        out.append(("baik", f"Penyumbang kenaikan terbesar: {s.index[0]} ({tanda(s.iloc[0], f)})."))
    neg = s[s < 0]
    if len(neg):
        out.append(("waspada", f"{len(neg)} {dim.lower()} turun, terdalam {neg.index[-1]} ({tanda(neg.iloc[-1], f)})."))
    return out


# ---------------------------------------------------------------- langkah selanjutnya (Q3)
def langkah(per_ro: pd.Series, kual_ro: pd.DataFrame, tik: pd.DataFrame, per_sek: pd.Series, per_nas: pd.Series,
            u: dict, kini: pd.Series, batas: dict, tahun: int) -> list:
    out = []
    if kini["OS Kol2"] > 0:
        k = kual_ro["OS Kol2"].nlargest(3)
        k = k[k > 0]
        teks = (f"**Tagih dulu akun Kol 2.** Ada {bulat(kini['NoA Kol2'])} akun senilai {rp(kini['OS Kol2'])}; mulai dari {_daftar(k.index)} "
                f"yang memegang {pct(k.sum() / kini['OS Kol2'] * 100, 0)} nilainya.")
        if kini["NoA Kol2"] <= 100:
            teks += " Jumlahnya masih memungkinkan dipantau satu per satu."
        out.append(("kritis" if kini["% Kol2"] >= batas["Kol2"] else "waspada", teks))
    dc = kini.get("NoA 2C", 0)
    if dc:
        out.append(("kritis", f"**Cegah tambahan NPF.** {bulat(dc)} akun sudah di Kol 2C dan bisa menjadi NPF bulan depan. Prioritaskan restrukturisasi atau penagihan intensif."))
    if u["kuota"]:
        if u["sisa"] <= 0 or (ada(u["bulan_habis"]) and u["bulan_habis"] < max(u["bulan_sisa"], 0)):
            out.append(("waspada", f"**Amankan kuota.** Utilisasi {tahun} sudah {pct(u['%'], 1)}. Ajukan tambahan atau atur prioritas RO supaya booking tidak terhenti."))
        elif u["%"] >= 80:
            out.append(("info", f"**Siapkan kuota tahun depan.** Utilisasi {tahun} {pct(u['%'], 1)}; angka ini bisa jadi dasar pengajuan kuota {tahun + 1}."))
    p = _porsi(per_ro[per_ro > 0]) if (per_ro > 0).any() else pd.Series(dtype=float)
    if len(p) >= 6:
        bawah = [r for r in p.index[::-1] if kual_ro["% Kol2"].get(r, 0) <= kini["% Kol2"]][:3]
        if bawah:
            out.append(("info", f"**Dorong penetrasi di {_daftar(bawah)}.** Porsinya masih kecil ({pct(p[bawah].sum(), 1)} gabungan) dan Kol 2-nya tidak lebih buruk dari rata-rata."))
    if len(tik) >= 2 and tik["% Kol2"].max() > 0:
        r = tik["% Kol2"].idxmax()
        out.append(("info", f"**Tinjau akseptasi plafond {nama_plafond(r)}.** Rasio Kol 2-nya tertinggi ({pct(tik.loc[r, '% Kol2'])}). Cek kecukupan kapasitas bayar dan kelengkapan verifikasi usaha."))
    if len(per_sek) and per_sek.sum():
        s = _porsi(per_sek)
        if s.iloc[0] > 50:
            out.append(("info", f"**Kurangi ketergantungan sektor.** {s.index[0]} memegang {pct(s.iloc[0], 1)}. Tetapkan batas konsentrasi atau target sektor lain."))
    if len(per_nas) and per_nas.sum():
        s = _porsi(per_nas)
        n = next((i for i in s.index if "new" in str(i).lower()), None)
        if n is not None and s[n] < 30:
            out.append(("info", f"**Perluas nasabah baru.** Porsi New to Bank {pct(s[n], 1)}. Kerja sama dengan pengembang atau komunitas usaha bisa membuka sumber baru."))
    return out or [("baik", "Tidak ada hal mendesak pada filter ini. Lanjutkan pemantauan bulanan.")]


# ---------------------------------------------------------------- keterangan siapa & di mana
def _nama(i, tingkat):
    return i if tingkat == "Regional" else f"{i[-1]}"


def siapa(t: pd.DataFrame, tingkat: str, os_: str, noa: str, persen: str, dari: str, lekat=None, maks=5, basis_ro=None, dari_ro="") -> list[dict]:
    """
    Keterangan per regional: unit yang kena, selalu dengan angka dan persennya, urut dari nominal terbesar.
    `lekat(baris)` mengembalikan daftar (teks, penting) untuk label kecil, mis. [("Baru", True)].
    """
    if t.empty:
        return []
    ro = np.asarray(t.index if tingkat == "Regional" else t.index.get_level_values(0), dtype=object)
    jml = t.groupby(ro)[os_].sum().sort_values(ascending=False)
    puncak = t[os_].max() or 1
    out = []
    for r in jml.index:
        x = t[ro == r]
        if tingkat == "Regional":
            q = x.iloc[0]
            out.append(dict(ro=r, nilai=rp(q[os_]), sub=f"{bulat(q[noa])} akun, {pct(q[persen])} {dari}", lekat=lekat(q) if lekat else [], unit=[], sisa=0, tingkat=tingkat))
            continue
        dasar = (basis_ro or {}).get(r, 0)
        sub = f"{len(x)} {tingkat.lower()}, {bulat(x[noa].sum())} akun" + (f", {pct(x[os_].sum() / dasar * 100)} {dari_ro}" if dasar else "")
        unit = [dict(nama=i[-1], area=i[1] if tingkat == "Outlet" else "", akun=f"{bulat(q[noa])}\u00a0akun", nilai=rp(q[os_]), persen=f"{pct(q[persen])} {dari}",
                     porsi=max(q[os_] / puncak * 100, 2), lekat=lekat(q) if lekat else []) for i, q in x.head(maks).iterrows()]
        out.append(dict(ro=r, nilai=rp(x[os_].sum()), sub=sub, lekat=[], unit=unit, sisa=len(x) - len(unit), tingkat=tingkat))
    return out


def masalah(kena: pd.DataFrame, pulih: pd.DataFrame, total_unit: int, tingkat: str, nama: str, kode: str, total_os: float) -> list:
    u = tingkat.lower()
    if kena.empty:
        out = [("baik", f"Tidak ada {u} dengan {nama} pada posisi ini.")]
    else:
        os_ = kena[f"OS {kode}"]
        out = [("kritis" if nama == "NPF" else "waspada",
                f"{len(kena)} dari {bulat(total_unit)} {u} ({pct(len(kena) / total_unit * 100, 1)}) punya {nama}, totalnya {bulat(kena[f'NoA {kode}'].sum())} akun senilai {rp(os_.sum())} atau {pct(os_.sum() / total_os * 100)} dari OS.")]
        if len(kena) > 3:
            out.append(("info", f"Tiga {u} teratas memegang {pct(os_.head(3).sum() / os_.sum() * 100, 0)} nilainya: {_daftar([_nama(i, tingkat) for i in kena.index[:3]])}."))
        baru, naik, lama = kena[kena["Status"] == "Baru"], kena[kena["Status"] == "Bertambah"], kena[kena["Lama"] >= 3]
        if len(baru) and not kena["Lalu"].isna().all():
            out.append(("waspada", f"{len(baru)} {u} baru kena bulan ini: {_daftar([_nama(i, tingkat) for i in baru.index[:5]])}" + (f" dan {len(baru) - 5} lainnya." if len(baru) > 5 else ".")))
        if len(naik):
            out.append(("waspada", f"{len(naik)} {u} nilainya bertambah dibanding bulan lalu, terbesar {_nama(naik['Selisih'].idxmax(), tingkat)} ({tanda(naik['Selisih'].max(), rp)})."))
        if len(lama):
            out.append(("kritis", f"{len(lama)} {u} sudah bermasalah 3 bulan berturut-turut atau lebih, terlama {_nama(lama['Lama'].idxmax(), tingkat)} ({bulat(lama['Lama'].max())} bulan)."))
    if len(pulih):
        out.append(("baik", f"{len(pulih)} {u} yang bulan lalu punya {nama} kini sudah bersih: {_daftar([_nama(i, tingkat) for i in pulih.index[:5]])}" + (f" dan {len(pulih) - 5} lainnya." if len(pulih) > 5 else ".")))
    return out


def peristiwa(t: pd.DataFrame, jenis: str, tingkat: str, periode: str) -> list:
    u, baik = tingkat.lower(), jenis == "Membaik"
    if t.empty:
        return [("info" if baik else "baik", f"Tidak ada kejadian {jenis} pada {periode}.")]
    n, o = t["NoA"].sum(), t["OS"].sum()
    out = [("baik" if baik else "waspada", f"{jenis} pada {periode}: {bulat(n)} akun senilai {rp(o)} di {len(t)} {u}. "
            f"Itu {pct(o / t.attrs['basis_os'] * 100)} dari saldo asalnya ({pct(n / t.attrs['basis_noa'] * 100)} dari jumlah akun).")]
    out.append(("info", f"Nominal terbesar di {_nama(t.index[0], tingkat)}: {bulat(t['NoA'].iloc[0])} akun, {rp(t['OS'].iloc[0])}, {pct(t['% OS'].iloc[0])} dari saldo asalnya."))
    p = t["% OS"].idxmax()
    if p != t.index[0]:
        out.append(("info", f"Persentase tertinggi di {_nama(p, tingkat)} ({pct(t.loc[[p], '% OS'].iloc[0])}). Unit dengan saldo kecil mudah terlihat tinggi, jadi baca bersama nominalnya."))
    ulang = t[t["Bulan"] >= 2]
    if len(ulang):
        out.append(("waspada" if not baik else "info", f"{len(ulang)} {u} mengalaminya lebih dari satu bulan, paling sering {_nama(ulang['Bulan'].idxmax(), tingkat)} ({bulat(ulang['Bulan'].max())} bulan)."))
    return out


def booking_kualitas(t: pd.DataFrame, tingkat: str, nama: str, periode: str, persen: bool) -> list:
    """Interpretasi halaman Booking vs Kualitas."""
    u = tingkat.lower()
    if t.empty or not t["Cair"].sum():
        return [("info", f"Tidak ada booking pada {periode} untuk filter ini.")]
    buruk, tinggi = t["Arah"] == "Memburuk", t["Taraf"] == "Booking tinggi"
    ukur = f"rasio {nama}" if persen else f"nominal {nama}"
    naik = (lambda v: f"+{angka(v)} poin") if persen else (lambda v: tanda(v, rp))
    x = t[buruk & tinggi].sort_values("Ubah", ascending=False)
    out = []
    if x.empty:
        out.append(("baik", f"Tidak ada {u} dengan booking tinggi yang {ukur}-nya naik pada {periode}."))
    else:
        sebut = _daftar([f"{_nama(i, tingkat)} (booking {rp(r['Cair'])}, {nama} {naik(r['Ubah'])})" for i, r in x.head(3).iterrows()])
        out.append(("kritis", f"{len(x)} dari {bulat(tinggi.sum())} {u} dengan booking tinggi mengalami pemburukan pada {periode}: {sebut}" + (f", dan {len(x) - 3} lainnya." if len(x) > 3 else ".")))
        i = x["Cair"].idxmax()
        if len(x) > 3 and i not in x.index[:3]:
            out.append(("waspada", f"Booking terbesar di kelompok itu {_nama(i, tingkat)}: {rp(x.loc[[i], 'Cair'].iloc[0])}, {nama} {naik(x.loc[[i], 'Ubah'].iloc[0])}."))
    if buruk.any():
        v = t.loc[buruk, "Cair"].sum()
        out.append(("waspada" if v / t["Cair"].sum() > buruk.mean() * 1.2 else "info",
                    f"Seluruh {u} yang memburuk ({bulat(buruk.sum())} {u}, {pct(buruk.mean() * 100, 1)} dari jumlahnya) menyalurkan {rp(v)} atau {pct(v / t['Cair'].sum() * 100, 1)} dari booking periode ini."))
        lain = t[~tinggi]
        if len(lain) and tinggi.any():
            p, q = buruk[tinggi].mean() * 100, buruk[~tinggi].mean() * 100
            out.append(("info", f"Yang memburuk: {pct(p, 1)} di kelompok booking tinggi, {pct(q, 1)} di {u} lainnya."
                        + (f" {tingkat} besar punya lebih banyak akun, jadi lebih mudah kena. Bandingkan juga lewat mode {'Angka asli' if persen else 'Persen'}." if p > q else "")))
    tutup = t[(t["Selisih"] > .005) & (t["Selisih %"] < -.005)]
    if len(tutup):
        out.append(("waspada", f"{len(tutup)} {u} nominal {nama}-nya naik tetapi rasionya turun, karena OS bertambah lebih cepat: {_daftar([_nama(i, tingkat) for i in tutup.sort_values('Selisih', ascending=False).index[:3]])}"
                    + (f" dan {len(tutup) - 3} lainnya" if len(tutup) > 3 else "") + ". Kalau hanya melihat persen, pemburukan ini tidak terlihat."))
    sehat = t[tinggi & (t["Arah"] != "Memburuk") & (t["Kini"] <= .005)]
    if len(sehat):
        out.append(("baik", f"{len(sehat)} {u} booking-nya tinggi dan bersih dari {nama}, terbesar {_nama(sehat.index[0], tingkat)} ({rp(sehat['Cair'].iloc[0])})."))
    return out
