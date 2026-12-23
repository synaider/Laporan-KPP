"""
Membuat DATA CONTOH (simulasi) untuk mencoba aplikasi Pemantauan KPP.

Baris datanya acak dan tidak mewakili nasabah mana pun. Yang disamakan hanya
nama kolom dan total-total di pivot (Pivot Booking KPP dan Pivot Portofolio),
supaya hasil hitungan aplikasi bisa dicocokkan.

Pakai:  python buat_data_contoh.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
TICKET = ["1. <= 100 Juta", "2. >100 - 200 Juta", "3. >200 - 300 Juta",
          "4. >300 - 400 Juta", "5. >400 - 500 Juta"]
RENTANG = {0: (.05, .10), 1: (.12, .20), 2: (.22, .30), 3: (.32, .40), 4: (.45, .50)}

RO = ["RO 01 - Aceh", "RO 02 - Medan", "RO 03 - Palembang", "RO 04 - Jakarta 1",
      "RO 05 - Jakarta 2", "RO 06 - Bandung", "RO 07 - Semarang", "RO 08 - Surabaya",
      "RO 09 - Kalimantan", "RO 10 - Makassar", "RO 11 - Jakarta 3",
      "RO 12 - Surabaya Bali Nusra"]

# area: (RO, cair 2025, cair 2026) dalam Rp miliar. Bertanda * = angka karangan.
AREA = {
    "Area Banda Aceh": (0, 2.50, 63.58), "Area Lhokseumawe": (0, 0, 14.85),            # *
    "Area Batam": (1, 0, 19.83), "Area Pekanbaru": (1, .25, 20.18), "Area Medan Kota": (1, 0, 18.10),  # *
    "Area Bandar Lampung": (2, 7.05, 89.20), "Area Bengkulu": (2, 1.35, 34.71),
    "Area Jambi": (2, 1.40, 31.07), "Area Padang": (2, 2.77, 52.35), "Area Palembang": (2, 2.60, 46.60),  # *
    "Area Banten": (3, 0, 48.67), "Area Jakarta Barat": (3, 0, 8.00),
    "Area Jakarta Thamrin": (3, .50, 2.63), "Area Tangerang": (3, 1.10, 14.88),          # *
    "Area Bogor": (4, 2.50, 39.57), "Area Depok": (4, 2.05, 14.12),
    "Area Jakarta Fatmawati": (4, .50, 9.90), "Area Jakarta Pondok Indah": (4, .50, 14.85),
    "Area Bandung Kota": (5, 1.00, 59.80), "Area Bandung Raya": (5, 4.47, 70.92), "Area Cirebon": (5, 1.18, 37.99),
    "Area Semarang Kota": (6, 12.25, 107.57), "Area Purwokerto": (6, 2.60, 94.77),
    "Area Pekalongan": (6, 2.30, 71.40), "Area Yogyakarta": (6, 1.62, 68.97), "Area Solo": (6, 1.50, 59.80),  # *
    "Area Kediri": (7, 12.12, 91.88), "Area Malang": (7, .50, 41.10), "Area Surabaya": (7, .40, 32.30),  # *
    "Area Balikpapan": (8, 0, 11.35), "Area Banjarmasin": (8, .10, 29.32), "Area Pontianak": (8, 0, 10.54),  # *
    "Area Makassar": (9, .50, 51.20), "Area Manado": (9, 0, 21.09), "Area Palu": (9, 0, 23.10),          # *
    "Area Bekasi": (10, 1.82, 31.26), "Area Jakarta Rawamangun": (10, .50, 20.55),
    "Area Jakarta Saharjo": (10, 3.05, 22.37), "Area Jakarta Kelapa Gading": (10, 0, 6.47),
    "Area Denpasar": (11, 1.20, 121.47), "Area Mataram": (11, 0, 38.40), "Area Sidoarjo": (11, 0, 26.30),  # *
}
NASABAH = {"Existing to Bank": (53.47, 1292.91), "New to Bank": (18.71, 400.09)}
SEKTOR = {
    "Perdagangan Besar dan Eceran": (47.02, 986.33),
    "Penyediaan Akomodasi dan Penyediaan Makan Minum": (8.52, 182.93),
    "Jasa Kemasyarakatan, Sosial Budaya, Hiburan dan Perorangan Lainnya": (5.18, 170.86),
    "Industri Pengolahan": (3.14, 110.93),
    "Real Estate, Usaha Persewaan, dan Jasa Perusahaan": (3.08, 75.91),
    "Pertanian, Perburuan, dan Kehutanan": (1.38, 52.52),
    "Transportasi, Pergudangan, dan Komunikasi": (1.50, 37.32),
    "Jasa Kesehatan dan Kegiatan Sosial": (1.49, 29.80),
    "Jasa Peorangan yang Melayani Rumah Tangga": (0, 13.27),
    "Perikanan": (0, 10.55), "Konstruksi": (0, 8.70), "Jasa Pendidikan": (.50, 6.74),
    "Listrik, Gas, dan Air": (.38, 5.34), "Pertambangan dan Penggalian": (0, 1.82),
}
PLAFOND = [(1.15, 56.05), (6.23, 135.39), (5.52, 222.55), (8.51, 181.65), (50.77, 1097.36)]

BULAN = pd.date_range("2025-12-31", periods=12, freq="ME")
OS_RO = np.array([
    [2.60, 11.42, 16.17, 21.09, 45.79, 55.20, 66.18, 64.94, 66.24, 68.55, 70.34],
    [0.26, 9.18, 11.19, 13.13, 26.47, 35.78, 41.81, 41.59, 45.37, 46.44, 53.06],
    [15.53, 51.35, 65.21, 80.97, 142.59, 171.23, 182.27, 180.19, 201.32, 218.84, 242.11],
    [1.67, 9.30, 11.49, 13.35, 33.38, 49.69, 53.88, 53.38, 57.22, 62.75, 70.31],
    [5.75, 13.33, 14.93, 19.22, 32.32, 43.43, 56.34, 55.87, 61.11, 65.36, 70.97],
    [6.94, 21.65, 26.78, 34.82, 70.99, 95.25, 108.90, 106.99, 115.86, 129.33, 150.54],
    [21.03, 81.82, 99.67, 129.94, 205.24, 246.82, 275.35, 272.61, 299.00, 330.35, 364.47],
    [13.50, 33.23, 40.63, 52.80, 93.59, 110.56, 121.57, 119.60, 130.20, 141.24, 153.05],
    [0.10, 4.83, 6.91, 9.26, 19.35, 27.84, 30.31, 31.45, 34.31, 40.65, 44.65],
    [0.50, 6.61, 9.39, 15.83, 37.87, 51.31, 64.48, 63.84, 65.74, 69.72, 81.60],
    [5.50, 13.52, 14.87, 18.96, 37.20, 52.18, 59.07, 59.41, 63.83, 68.88, 75.30],
    [1.24, 14.49, 18.32, 23.40, 70.73, 89.96, 110.78, 109.64, 126.72, 143.72, 159.35],
])
# Nov 2026: total pivot 1.614,21; sebaran per RO dibuat mengikuti Okt
_nov = OS_RO[:, -1] * np.array([1.031, 1.062, 1.048, 1.071, 1.039, 1.066, 1.055, 1.029, 1.083, 1.044, 1.036, 1.058])
OS_RO = np.c_[OS_RO, _nov * 1614.21 / _nov.sum()]
# Pivot Nov 2026 (akun, OS) per plafond x kolektibilitas
NOV_AKUN = {"1": [633, 823, 825, 501, 2292], "2": [3, 3, 4, 2, 6], "NPF": [1, 0, 0, 0, 0]}
NOV_OS = {"1": [49.07, 127.07, 208.62, 175.09, 1049.38], "2": [.21, .43, .94, .61, 2.74], "NPF": [.05, 0, 0, 0, 0]}


def pilih(prob, n):
    """Bagi n akun sesuai proporsi (bukan undian murni) lalu diacak urutannya."""
    p = np.asarray(prob, float)
    kuota = p / p.sum() * n
    jml = np.floor(kuota).astype(int)
    jml[np.argsort(jml - kuota)[:n - jml.sum()]] += 1
    return rng.permutation(np.repeat(np.arange(len(p)), jml))


def rake(nilai, batas, n_iter=60):
    """Iterative proportional fitting: batas = [(kode_grup, target_per_grup), ...]"""
    v = nilai.copy()
    for _ in range(n_iter):
        for kode, target in batas:
            kini = np.bincount(kode, v, minlength=len(target))
            v *= np.divide(target, kini, out=np.zeros(len(target)), where=kini > 0)[kode]
    return v


def buat_akun():
    aktif = np.array([637, 826, 829, 503, 2298])
    lunas = np.array([14, 18, 20, 11, 42])
    area_nama = list(AREA)
    a_ro = np.array([AREA[a][0] for a in area_nama])
    a_cair = np.array([AREA[a][1:] for a in area_nama], float)
    bagian = []
    for t in range(5):
        n = aktif[t] + lunas[t]
        p25 = PLAFOND[t][0] / sum(PLAFOND[t])
        n25 = max(round(n * p25), 5)
        for th, m in ((0, n25), (1, n - n25)):
            bagian.append(pd.DataFrame({
                "tiket": t, "th": th, "area": pilih(a_cair[:, th], m),
                "nas": pilih([v[th] for v in NASABAH.values()], m),
                "sek": pilih([v[th] for v in SEKTOR.values()], m),
                "lunas": False}))
    d = pd.concat(bagian, ignore_index=True)
    # tiap kategori yang punya target harus punya minimal satu akun
    for kol, target in (("area", a_cair), ("sek", np.array(list(SEKTOR.values()))), ("nas", np.array(list(NASABAH.values())))):
        for th in (0, 1):
            for k in np.flatnonzero(target[:, th] > 0):
                if not ((d.th == th) & (d[kol] == k)).any():
                    vc = d.loc[d.th == th, kol].value_counts()
                    i = rng.choice(d.index[(d.th == th) & (d[kol] == vc.index[0])])
                    d.loc[i, kol] = k
    d["ro"] = a_ro[d.area]
    lo, hi = np.array([RENTANG[t] for t in range(5)]).T
    d["plaf"] = np.round(lo[d.tiket] + (hi - lo)[d.tiket] * rng.beta(2.5, .6, len(d)), 3)
    for th in (0, 1):
        m = d.th == th
        d.loc[m, "plaf"] = rake(d.plaf[m].to_numpy(), [
            (d.sek[m].to_numpy(), np.array([v[th] for v in SEKTOR.values()])),
            (d.nas[m].to_numpy(), np.array([v[th] for v in NASABAH.values()])),
            (d.tiket[m].to_numpy(), np.array([p[th] for p in PLAFOND])),
            (d.area[m].to_numpy(), a_cair[:, th])])
    # bulan booking mengikuti kenaikan OS per RO + angsuran
    d["bln"] = 0
    for r in range(12):
        laju = np.maximum(np.diff(OS_RO[r]) + .022 * OS_RO[r, :-1], .15)
        m = (d.th == 1) & (d.ro == r)
        d.loc[m, "bln"] = 1 + pilih(laju, m.sum())
    d["tutup"] = 99
    for t in range(5):
        kand = d.index[(d.tiket == t) & (d.bln <= 8)]
        i = rng.choice(kand, lunas[t], replace=False)
        d.loc[i, "tutup"] = d.loc[i, "bln"] + rng.integers(2, 4, len(i))
    d["area_n"] = np.array(area_nama)[d.area]
    outlet = {}
    akhiran = ["Sudirman", "Ahmad Yani", "Diponegoro", "Pasar Baru", "Gatot Subroto", "Merdeka", "Unit 2"]
    for a in area_nama:
        kota = a.replace("Area ", "")
        outlet[a] = [f"KC {kota} 1"] + [f"KCP {kota} {s}" for s in rng.permutation(akhiran)[:rng.integers(3, 7)]]
    d["outlet"] = [outlet[a][int(len(outlet[a]) * u ** 1.4)] for a, u in zip(d.area_n, rng.random(len(d)))]
    return d


def jalur_kol(d):
    """Kolektibilitas tiap akun per bulan. '' = belum booking / sudah lunas."""
    n, T = len(d), 12
    kol = np.full((n, T), "", dtype=object)
    for b in range(T):
        kol[(d.bln.to_numpy() <= b) & (d.tutup.to_numpy() > b), b] = "1"

    def ambil(t, awal, jml=1, bekas=set()):
        kand = [i for i in d.index[(d.tiket == t) & (d.bln <= awal - 1) & (d.tutup == 99)] if i not in bekas]
        pilihan = rng.choice(kand, jml, replace=False)
        bekas.update(pilihan)
        return pilihan

    # satu akun kecil yang memburuk pelan-pelan sampai NPF di Nov
    kol[ambil(0, 5)[0], 6:12] = ["2A", "2A", "2A", "2B", "2C", "3"]
    # akun Kol 2 per Nov: (plafond, urutan kolektibilitas yang berakhir di Nov)
    pola = [(0, ["2A"]), (0, ["2A", "2B"]), (0, ["2A", "2A"]), (1, ["2A"]), (1, ["2A", "2B"]), (1, ["2A"]),
            (2, ["2A"]), (2, ["2A"]), (2, ["2A", "2B"]), (2, ["2A", "2B", "2C"]), (3, ["2A"]), (3, ["2A", "2B"]),
            (4, ["2A"]), (4, ["2A"]), (4, ["2A"]), (4, ["2A", "2A"]), (4, ["2A", "2B"]), (4, ["2A", "2A", "2B", "2C"])]
    for t, s in pola:
        kol[ambil(t, 12 - len(s))[0], 12 - len(s):] = s
    # akun yang sempat Kol 2 lalu membaik
    for t, b, s in [(1, 8, ["2A"]), (4, 8, ["2A"]), (2, 9, ["2A"]), (4, 9, ["2A", "2B"]), (3, 10, ["2A"]), (4, 10, ["2A"])]:
        kol[ambil(t, b)[0], b:b + len(s)] = s
    return kol


def main():
    d = buat_akun()
    kol = jalur_kol(d)
    g = {"Nama_Outlet_BSI": d.outlet, "Area_BSI": d.area_n, "Regional_BSI": np.array(RO)[d.ro]}
    tetap = {"Segmen_BSI": "Mikro", "Produk_BSI": "Non KUR", "Produk_BSI_Detail": "KPP"}
    sektor, nasabah = np.array(list(SEKTOR))[d.sek], np.array(list(NASABAH))[d.nas]
    tiket = np.array(TICKET)[d.tiket]
    kol_sektor = "Kelompok Sektor Ekonomi (Format LSMK)"

    bk = pd.DataFrame({"FicMisDate": BULAN[d.bln], "Acct": 1, **g, **tetap, "Flag_UMKM": "UMKM",
                       "Kelompok_Pencairan": tiket, "Ket._Nasabah": nasabah, kol_sektor: sektor,
                       "Cair_M": d.plaf.round(9)})
    kunci = [c for c in bk.columns if c not in ("Acct", "Cair_M")]
    booking = bk.groupby(kunci, as_index=False)[["Acct", "Cair_M"]].sum()[bk.columns]

    potongan = []
    for b in range(12):
        ada = kol[:, b] != ""
        x = d[ada]
        k = kol[ada, b].astype(str)
        lalu = kol[ada, b - 1].astype(str) if b else np.full(ada.sum(), "")
        umur = b - x.bln.to_numpy()
        os_ = x.plaf.to_numpy() * 1.045 * .982 ** umur
        kel = np.where(k == "1", 0, np.where(np.char.startswith(k, "2"), 1, 2))
        ro = x.ro.to_numpy()
        if b < 11:
            os_ = rake(os_, [(ro, OS_RO[:, b])], 1)
            if b in (6, 7):                       # pivot: Kol 2 = 0,04 di Jun & Jul
                os_[kel == 1] = .043
                sisa = OS_RO[:, b] - np.bincount(ro[kel == 1], os_[kel == 1], minlength=12)
                os_[kel == 0] = rake(os_[kel == 0], [(ro[kel == 0], sisa)], 1)
        else:
            sel = x.tiket.to_numpy() * 3 + kel
            target = np.array([[NOV_OS["1"][t], NOV_OS["2"][t], NOV_OS["NPF"][t]] for t in range(5)]).ravel()
            os_ = rake(os_, [(ro, OS_RO[:, b]), (sel, target)], 200)
        dpd = np.select([k == "1", k == "2A", k == "2B", k == "2C"],
                        ["1. DPD 0", "2. DPD 1 - 30", "3. DPD 31 - 60", "4. DPD 61 - 90"], "5. DPD >90")
        urut = {"": -1, "1": 0, "2A": 1, "2B": 2, "2C": 3, "3": 4, "4": 5, "5": 6}
        arah = [("" if l == "" else f"Stay Kol {i}" if l == i else
                 f"{'Downgrade' if urut[i] > urut[l] else 'Upgrade'} Kol {i}") for l, i in zip(lalu, k)]
        cad = np.select([k == "1", np.char.startswith(k, "2")], [.0094, .08], .5)
        potongan.append(pd.DataFrame({
            "FicMisDate": BULAN[b], **{c: np.asarray(v)[ada] for c, v in g.items()}, **tetap,
            "KolCIF": k, "KolCIF_BulanLalu": lalu, "Flag FAR": np.where(k == "1", "Non FAR", "FAR"),
            "Keterangan_Mutasi": arah, "ket_mutasi2": [a if a.startswith("Down") else "" for a in arah], "Flag_DPD": dpd,
            kol_sektor: sektor[ada], "Ket._Nasabah": nasabah[ada], "Kelompok_Pencairan": tiket[ada],
            "Acct": 1, "OSPSAK_M": os_.round(9), "CKPN_M": (os_ * cad).round(9)}))
    pf = pd.concat(potongan, ignore_index=True)
    nilai = ["Acct", "OSPSAK_M", "CKPN_M"]
    porto = pf.groupby([c for c in pf.columns if c not in nilai], as_index=False)[nilai].sum()[pf.columns]
    for c in ("KolCIF_BulanLalu", "Keterangan_Mutasi", "ket_mutasi2"):
        porto[c] = porto[c].astype(object).where(porto[c] != "", None)

    folder = Path(__file__).parent / "contoh_data"
    folder.mkdir(exist_ok=True)
    fmt = {"datetime_format": "dd/mm/yyyy hh.mm"}
    for nama, isi in {"CONTOH_Portofolio.xlsx": {"Portofolio": porto},
                      "CONTOH_Booking_KPP.xlsx": {"Booking KPP": booking},
                      "CONTOH_Gabungan.xlsx": {"Portofolio": porto, "Booking KPP": booking}}.items():
        with pd.ExcelWriter(folder / nama, engine="xlsxwriter", **fmt) as w:
            for s, df in isi.items():
                df.to_excel(w, sheet_name=s, index=False)
                w.sheets[s].autofilter(0, 0, len(df), df.shape[1] - 1)
                w.sheets[s].freeze_panes(1, 0)
                w.sheets[s].set_column(0, df.shape[1] - 1, 20)
    print(f"Booking {len(booking):,} baris, Portofolio {len(porto):,} baris -> {folder}")


if __name__ == "__main__":
    main()
