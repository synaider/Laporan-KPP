"""
Membaca dan membersihkan Excel Portofolio & Booking KPP.

- Sheet dikenali dari nama kolomnya, jadi file terpisah maupun file gabungan
  (yang juga berisi sheet pivot) sama-sama bisa dibaca.
- Dibaca bertahap per 50 ribu baris supaya data besar tetap muat di memori.
"""
from __future__ import annotations

import datetime as dt
import io
import re
from dataclasses import dataclass, field
from itertools import islice

import numpy as np
import pandas as pd
from python_calamine import CalamineWorkbook

KOSONG = "(Kosong)"
BARU = "Baru"

# nama internal: (judul kolom di Excel, jenis, alias lain)
DIMENSI = {
    "Outlet": ("Nama_Outlet_BSI", "teks", ["outlet", "namaoutlet"]),
    "Area": ("Area_BSI", "teks", ["area"]),
    "Regional": ("Regional_BSI", "teks", ["regional", "region", "ro"]),
    "Segmen": ("Segmen_BSI", "teks", ["segmen"]),
    "Produk": ("Produk_BSI", "teks", ["produk"]),
    "Produk Detail": ("Produk_BSI_Detail", "teks", ["produkdetail"]),
    "Plafond": ("Kelompok_Pencairan", "teks", ["plafond", "ticketsize"]),
    "Nasabah": ("Ket._Nasabah", "teks", ["keterangannasabah", "nasabah"]),
    "Sektor": ("Kelompok Sektor Ekonomi (Format LSMK)", "teks", ["kelompoksektorekonomi", "sektorekonomi", "sektor"]),
}
SKEMA = {
    "booking": {
        "Tanggal": ("FicMisDate", "tanggal", ["tanggal", "posisi"]),
        "NoA": ("Acct", "angka", ["acc", "noa", "account", "jumlahrekening"]),
        **DIMENSI,
        "UMKM": ("Flag_UMKM", "teks", ["umkm"]),
        "Cair": ("Cair_M", "angka", ["cair", "pencairan", "pencairanm"]),
    },
    "porto": {
        "Tanggal": ("FicMisDate", "tanggal", ["tanggal", "posisi"]),
        **DIMENSI,
        "Kol": ("KolCIF", "kol", ["kol"]),
        "Kol Lalu": ("KolCIF_BulanLalu", "kol", ["kolbulanlalu"]),
        "FAR": ("Flag FAR", "teks", ["far"]),
        "Mutasi": ("Keterangan_Mutasi", "teks", ["ketmutasi"]),
        "Mutasi 2": ("ket_mutasi2", "teks", []),
        "DPD": ("Flag_DPD", "teks", ["dpd"]),
        "NoA": ("Acct", "angka", ["acc", "noa", "account", "jumlahrekening"]),
        "OS": ("OSPSAK_M", "angka", ["os", "osm", "ospsak"]),
        "CKPN": ("CKPN_M", "angka", ["ckpn"]),
    },
}
WAJIB = {
    "booking": ["Tanggal", "NoA", "Area", "Regional", "Plafond", "Nasabah", "Sektor", "Cair"],
    "porto": ["Tanggal", "NoA", "Area", "Regional", "Plafond", "Nasabah", "Sektor", "Kol", "Kol Lalu", "FAR", "DPD", "OS"],
}
NAMA = {"booking": "Booking KPP", "porto": "Portofolio"}


class DataError(Exception):
    """Kesalahan yang pesannya layak ditampilkan ke pengguna."""


@dataclass
class Dataset:
    jenis: str
    df: pd.DataFrame
    sumber: list[str]
    dibuang: int = 0                       # baris tanpa tanggal valid
    tak_terbaca: dict = field(default_factory=dict)  # kolom angka: jumlah sel gagal dibaca
    kolom_hilang: list = field(default_factory=list)

    @property
    def tampil(self) -> pd.DataFrame:
        """Isi data dengan judul kolom persis seperti di Excel."""
        skema = SKEMA[self.jenis]
        ada = [c for c in skema if c in self.df.columns and c not in self.kolom_hilang]
        return self.df[ada].rename(columns={c: skema[c][0] for c in ada})


# ---------------------------------------------------------------- nilai per sel
def _kunci(x) -> str:
    return re.sub(r"[^a-z0-9]", "", str(x).lower())


def _teks(v):
    if v is None or v is pd.NaT or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = re.sub(r"\s+", " ", str(v)).strip()
    return None if s == "" or s.upper() in {"NULL", "NAN", "NONE", "#N/A"} else s


def _kol(v):
    """'1', 1.0, 'KOL 2A', '2a' -> '1', '1', '2A', '2A'"""
    s = _teks(v)
    if s is None:
        return None
    s = re.sub(r"KOLEKTIBILITAS|KOL|[\s._-]", "", re.sub(r"\.0+$", "", s.upper()))
    return s or None


_POLA_DMY = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")
_POLA_YMD = re.compile(r"^(\d{4})[/.-]?(\d{2})[/.-]?(\d{2})")


def _tanggal(v):
    if isinstance(v, (dt.datetime, dt.date, pd.Timestamp)):
        return pd.Timestamp(v).normalize()
    s = _teks(v)
    if s is None:
        return None
    try:
        if m := _POLA_DMY.match(s):
            h, b, t = map(int, m.groups())
            return pd.Timestamp(t, b, h) if b <= 12 else pd.Timestamp(t, h, b)
        if (m := _POLA_YMD.match(s)) and 1990 <= int(m[1]) <= 2100:
            return pd.Timestamp(*map(int, m.groups()))
        if 30000 < float(s.replace(",", ".")) < 80000:          # nomor seri Excel
            return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(float(s.replace(",", "."))))
    except ValueError:
        pass
    return None


def _angka(arr) -> tuple[np.ndarray, int]:
    """Terima 0.5, '0,5', '1.614,21', '1,614.21', '-'. Hasil: angka + jumlah sel gagal."""
    s = pd.Series(arr, dtype=object)
    n = pd.to_numeric(s, errors="coerce")
    sisa = n.isna() & s.notna()
    if not sisa.any():
        return n.to_numpy(float), 0
    asli = s[sisa].astype(str).str.strip()
    kosong = asli.str.upper().isin(["", "-", "NULL", "NAN", "NONE", "#N/A"])
    t = asli.str.replace(r"[^\d,.\-]", "", regex=True)
    koma_akhir = t.str.rfind(",") > t.str.rfind(".")
    t = t.where(~koma_akhir, t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    t = t.where(koma_akhir, t.str.replace(",", "", regex=False))
    ulang = t.str.count(r"\.") > 1                              # 1.614.210
    t = t.where(~ulang, t.str.replace(".", "", regex=False))
    h = pd.to_numeric(t, errors="coerce")
    n = n.astype(float)
    n[sisa] = h
    return n.to_numpy(float), int((h.isna() & ~kosong).sum())


class _Kategori:
    """Menyusun kolom kategori dari potongan-potongan data tanpa menyimpan teks berulang."""

    def __init__(self, fungsi):
        self.fungsi, self.peta, self.kode = fungsi, {}, []

    def tambah(self, arr):
        kode, unik = pd.factorize(pd.Series(arr, dtype=object), use_na_sentinel=True)
        baru = []
        for u in unik:
            v = self.fungsi(u)
            baru.append(-1 if v is None else self.peta.setdefault(v, len(self.peta)))
        baru = np.array(baru + [-1], dtype=np.int32)            # posisi -1 = kosong
        self.kode.append(baru[kode])

    def hasil(self):
        kat = list(self.peta)
        kode = np.concatenate(self.kode) if self.kode else np.empty(0, np.int32)
        urut = sorted(range(len(kat)), key=lambda i: kat[i])
        balik = np.empty(len(kat) + 1, np.int32)
        balik[urut] = np.arange(len(kat))
        balik[-1] = -1
        return pd.Categorical.from_codes(balik[kode], [kat[i] for i in urut])


# --------------------------------------------------------------- baca satu file
def _cocokkan(header, jenis):
    """Posisi tiap kolom skema di baris judul; None kalau bukan jenis ini."""
    kunci = [_kunci(h) for h in header]
    pos = {}
    for nama, (asli, _, alias) in SKEMA[jenis].items():
        for k in [_kunci(asli), *alias]:
            if k in kunci:
                pos[nama] = kunci.index(k)
                break
    penentu = {"booking": "Cair", "porto": "OS"}[jenis]
    return pos if "Tanggal" in pos and penentu in pos and len(pos) >= 6 else None


def _cari_judul(baris_awal):
    for i, baris in enumerate(baris_awal):
        for jenis in ("porto", "booking"):
            if pos := _cocokkan(baris, jenis):
                return i, jenis, pos
    return None


def _susun(potongan, jenis, pos, kemajuan=None):
    skema = SKEMA[jenis]
    pembaca = {"teks": _teks, "kol": _kol, "tanggal": _tanggal}
    kat = {c: _Kategori(pembaca[skema[c][1]]) for c in pos if skema[c][1] != "angka"}
    ang = {c: [] for c in pos if skema[c][1] == "angka"}
    gagal, n = {}, 0
    for p in potongan:
        blok = pd.DataFrame(p)
        blok = blok.reindex(columns=range(max(max(pos.values()) + 1, blok.shape[1])))
        n += len(blok)
        for c, i in pos.items():
            if c in kat:
                kat[c].tambah(blok[i].to_numpy(object))
            else:
                v, g = _angka(blok[i].to_numpy(object))
                ang[c].append(v)
                gagal[c] = gagal.get(c, 0) + g
        if kemajuan:
            kemajuan(n)
    df = pd.DataFrame({**{c: k.hasil() for c, k in kat.items()},
                       **{c: np.concatenate(v) if v else np.empty(0) for c, v in ang.items()}})
    return df, {c: g for c, g in gagal.items() if g}


def _potong(baris, ukuran=50_000):
    it = iter(baris)
    while blok := list(islice(it, ukuran)):
        yield blok


def baca_file(isi: bytes, nama: str, kemajuan=None) -> dict[str, tuple[pd.DataFrame, dict, list]]:
    """Kembalikan {'porto': (...), 'booking': (...)} sesuai yang ditemukan di file."""
    hasil: dict = {}

    def simpan(jenis, df, gagal, pos):
        hilang = [c for c in SKEMA[jenis] if c not in pos]
        kurang = [SKEMA[jenis][c][0] for c in WAJIB[jenis] if c in hilang]
        if kurang:
            raise DataError(f"Kolom wajib tidak ditemukan di data {NAMA[jenis]} ({nama}): {', '.join(kurang)}")
        if jenis in hasil:                                       # dua sheet sejenis -> ditumpuk
            lama = hasil[jenis]
            df = gabung([lama[0], df])
            gagal = {k: lama[1].get(k, 0) + gagal.get(k, 0) for k in {*lama[1], *gagal}}
            hilang = sorted({*lama[2], *hilang})
        hasil[jenis] = (df, gagal, hilang)

    if nama.lower().endswith((".csv", ".txt")):
        teks = None
        for enc in ("utf-8-sig", "cp1252"):
            try:
                teks = isi.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        pertama = teks.split("\n", 1)[0]
        pemisah = max(";\t|,", key=pertama.count)
        baca = pd.read_csv(io.StringIO(teks), sep=pemisah, header=None, dtype=object, chunksize=50_000,
                           keep_default_na=False, low_memory=False)
        blok = next(baca)
        ketemu = _cari_judul(blok.head(30).to_numpy().tolist())
        if ketemu:
            i, jenis, pos = ketemu

            def alir():
                yield blok.iloc[i + 1:].to_numpy(object)
                for b in baca:
                    yield b.to_numpy(object)
            df, gagal = _susun(alir(), jenis, pos, kemajuan)
            simpan(jenis, df, gagal, pos)
    else:
        try:
            buku = CalamineWorkbook.from_filelike(io.BytesIO(isi))
        except Exception as e:
            raise DataError(f"File {nama} tidak bisa dibuka. Pastikan formatnya Excel dan tidak diproteksi password. ({e})") from e
        for s in buku.sheet_names:
            lembar = buku.get_sheet_by_name(s)
            ketemu = _cari_judul(list(islice(lembar.iter_rows(), 30)))
            if not ketemu:
                continue                                         # sheet pivot / catatan dilewati
            i, jenis, pos = ketemu
            df, gagal = _susun(_potong(islice(lembar.iter_rows(), i + 1, None)), jenis, pos, kemajuan)
            simpan(jenis, df, gagal, pos)
    if not hasil:
        raise DataError(f"Tidak ada tabel Portofolio atau Booking KPP di {nama}. "
                        "Aplikasi mencari baris judul yang memuat FicMisDate dan OSPSAK_M (Portofolio) atau Cair_M (Booking).")
    return hasil


def gabung(daftar: list[pd.DataFrame]) -> pd.DataFrame:
    """pd.concat yang tetap menjaga kolom kategori."""
    if len(daftar) == 1:
        return daftar[0]
    keluar = {}
    for c in dict.fromkeys(c for d in daftar for c in d.columns):
        kolom = [d[c] if c in d else pd.Series([None] * len(d), dtype=object) for d in daftar]
        if any(isinstance(k.dtype, pd.CategoricalDtype) for k in kolom):
            kolom = [k if isinstance(k.dtype, pd.CategoricalDtype) else k.astype("category") for k in kolom]
            semua = sorted({v for k in kolom for v in k.cat.categories})
            kolom = [k.cat.set_categories(semua) for k in kolom]
        keluar[c] = pd.concat(kolom, ignore_index=True)
    return pd.DataFrame(keluar)


# ------------------------------------------------------------ kolom turunan
def ambang_dpd(label: str) -> float | None:
    """Batas bawah hari tunggakan dari label. '2. DPD 1 - 30' -> 1; '5. DPD >90' -> 91"""
    s = re.sub(r"^\s*\d+\s*[.)]\s*", "", str(label))
    if m := re.search(r"(<=|<|≤)\s*(\d+)", s):
        return 0.0
    if m := re.search(r"(>=|≥|>)?\s*(\d+)\s*(\+)?", s):
        return int(m[2]) + (1 if m[1] == ">" else 0)
    return None


def dpd_lebih_30(label) -> bool:
    """Lebih dari 30 hari. Kelompok yang mulai tepat di 30 (mis. 'DPD 30 - 60') ikut dihitung karena isinya tidak bisa dipisah."""
    a = ambang_dpd(label)
    return a is not None and (a > 30 or (a == 30 and re.search(r"30\s*(\+|-|–|s/?d)", str(label), re.I) is not None))


def grup_kol(k) -> str:
    if k in (None, KOSONG):
        return "Tanpa Kol"
    if str(k).startswith("1"):
        return "KOL 1"
    if str(k).startswith("2"):
        return "KOL 2"
    return "NPF"


def kol_ringkas(k) -> str:
    """Bucket untuk roll rate: 1, 2A, 2B, 2C, 2, NPF"""
    g = grup_kol(k)
    return {"KOL 1": "1", "KOL 2": str(k), "NPF": "NPF"}.get(g, KOSONG)


def _peta(s: pd.Series, f) -> pd.Series:
    """Terapkan fungsi ke kategori saja (jauh lebih cepat dari per baris)."""
    nilai = [f(c) for c in s.cat.categories]
    kode = s.cat.codes.to_numpy()
    if all(isinstance(v, (bool, np.bool_)) for v in nilai):
        return pd.Series(np.array(nilai + [False])[kode], index=s.index)
    kat = sorted(set(nilai))
    tuju = np.array([kat.index(v) for v in nilai] + [-1])
    return pd.Series(pd.Categorical.from_codes(tuju[kode], kat), index=s.index)


def siapkan(jenis: str, bagian: list[tuple], sumber: list[str]) -> Dataset:
    df = gabung([b[0] for b in bagian])
    gagal: dict = {}
    for b in bagian:
        for k, v in b[1].items():
            gagal[SKEMA[jenis][k][0]] = gagal.get(SKEMA[jenis][k][0], 0) + v
    hilang = sorted({c for b in bagian for c in b[2]})

    # baris kosong di akhir sheet tidak dihitung sebagai masalah
    nilai = "Cair" if jenis == "booking" else "OS"
    df = df[~(df["Tanggal"].isna() & df[nilai].isna())]
    sah = df["Tanggal"].notna()
    dibuang = int((~sah).sum())
    df = df[sah].reset_index(drop=True)
    if df.empty:
        raise DataError(f"Data {NAMA[jenis]} tidak punya baris dengan FicMisDate yang valid.")

    tgl = df["Tanggal"].cat.remove_unused_categories()
    t = pd.DatetimeIndex(tgl.cat.categories)
    kode = tgl.cat.codes.to_numpy()
    df["Tanggal"] = t[kode]
    df["Bulan"] = (t + pd.offsets.MonthEnd(0))[kode]

    for c in SKEMA[jenis]:
        tipe = SKEMA[jenis][c][1]
        if tipe == "angka":
            df[c] = df[c].fillna(0.0) if c in df else (1.0 if c == "NoA" else 0.0)
        elif c != "Tanggal":
            isi = BARU if c == "Kol Lalu" else KOSONG
            if c not in df:
                df[c] = pd.Categorical([isi] * len(df))
            elif df[c].isna().any() and c not in ("Mutasi", "Mutasi 2"):
                df[c] = df[c].cat.add_categories([isi]).fillna(isi) if isi not in df[c].cat.categories else df[c].fillna(isi)

    if jenis == "porto":
        # OS adalah saldo: kalau satu bulan punya beberapa tanggal, posisi terakhir yang dipakai
        akhir = pd.Series(t).groupby(t + pd.offsets.MonthEnd(0)).transform("max").to_numpy()
        df["Dipakai"] = (t.to_numpy() == akhir)[kode]
        df["Grup Kol"] = _peta(df["Kol"], grup_kol)
        df["Kol R"] = _peta(df["Kol"], kol_ringkas)
        df["Lalu R"] = _peta(df["Kol Lalu"], lambda k: BARU if k == BARU else kol_ringkas(k))
        far = _peta(df["FAR"], lambda k: _kunci(k).startswith("far") or _kunci(k) in {"1", "ya", "yes", "y"}).to_numpy()
        d30 = _peta(df["DPD"], dpd_lebih_30).to_numpy()
        g = df["Grup Kol"].to_numpy(object)
        for nama, m in {"Kol2": g == "KOL 2", "NPF": g == "NPF", "FAR": far, "DPD30": d30}.items():
            df[f"OS {nama}"] = np.where(m, df["OS"], 0.0)
            df[f"NoA {nama}"] = np.where(m, df["NoA"], 0.0)
    return Dataset(jenis, df, sumber, dibuang, gagal, hilang)


# ------------------------------------------------------------ pemeriksaan data
def periksa(ds: Dataset) -> list[tuple[str, str]]:
    """Daftar (status, pesan). Status: baik / waspada / kritis / info."""
    df, out = ds.df, []
    skema = SKEMA[ds.jenis]
    nilai = "Cair" if ds.jenis == "booking" else "OS"

    bulan = pd.DatetimeIndex(sorted(df["Bulan"].unique()))
    lengkap = pd.date_range(bulan[0], bulan[-1], freq="ME")
    bolong = [b for b in lengkap if b not in bulan]
    if bolong:
        out.append(("kritis", "Bulan yang tidak ada datanya: " + ", ".join(b.strftime("%m/%Y") for b in bolong)
                    + ". MoM dan roll rate untuk bulan sesudahnya tidak bisa dihitung."))
    else:
        out.append(("baik", f"Periode lengkap tanpa bulan bolong ({len(bulan)} bulan)."))
    if ds.dibuang:
        out.append(("waspada", f"{ds.dibuang:,} baris dilewati karena FicMisDate kosong atau tidak terbaca.".replace(",", ".")))
    if ds.tak_terbaca:
        out.append(("waspada", "Sel angka yang tidak terbaca (dianggap 0): "
                    + ", ".join(f"{k} {v:,}".replace(",", ".") for k, v in ds.tak_terbaca.items())))
    if ds.kolom_hilang:
        out.append(("info", "Kolom opsional yang tidak ada: " + ", ".join(skema[c][0] for c in ds.kolom_hilang)))

    kosong = {skema[c][0]: int((df[c] == KOSONG).sum()) for c in DIMENSI if c in df and KOSONG in df[c].cat.categories}
    kosong = {k: v for k, v in kosong.items() if v}
    if kosong:
        out.append(("waspada", "Isian kosong: " + ", ".join(f"{k} ({v:,} baris)".replace(",", ".") for k, v in kosong.items())
                    + ". Tetap dihitung di total, dengan label (Kosong)."))
    else:
        out.append(("baik", "Kolom wilayah, sektor, nasabah, dan plafond terisi semua."))

    ganda = int(df.duplicated([c for c in skema if c in df]).sum())
    if ganda:
        out.append(("waspada", f"{ganda:,} baris sama persis dengan baris lain. Cek apakah ada data yang ter-upload dua kali.".replace(",", ".")))
    else:
        out.append(("baik", "Tidak ada baris ganda."))
    negatif = int((df[nilai] < 0).sum())
    if negatif:
        out.append(("waspada", f"{negatif:,} baris bernilai {skema[nilai][0]} negatif.".replace(",", ".")))

    if ds.jenis == "porto":
        if not df["Dipakai"].all():
            out.append(("info", "Ada bulan dengan lebih dari satu tanggal posisi. Analisis memakai tanggal terakhir di tiap bulan."))
        if "2" in df["Kol"].cat.categories:
            out.append(("waspada", "Ada Kol 2 tanpa rincian 2A/2B/2C. Roll rate 2A→2B→2C hanya menghitung akun yang rinciannya ada."))
        if (df["Grup Kol"] == "Tanpa Kol").any():
            out.append(("waspada", "Ada baris tanpa KolCIF. Masuk ke total OS, tetapi tidak masuk Kol 1, Kol 2, maupun NPF."))
        dpd = [c for c in df["DPD"].cat.categories if ambang_dpd(c) is None and c != KOSONG]
        if dpd:
            out.append(("waspada", "Label Flag_DPD yang tidak dikenali: " + ", ".join(dpd)))
        d30 = [c for c in df["DPD"].cat.categories if dpd_lebih_30(c)]
        out.append(("info", "Label yang dihitung sebagai DPD lebih dari 30: " + (", ".join(d30) if d30 else "belum ada di data ini")))
    return out


def total_kontrol(ds: Dataset) -> pd.DataFrame:
    """Total per bulan, untuk dicocokkan dengan Grand Total di pivot Excel."""
    if ds.jenis == "booking":
        return ds.df.groupby("Bulan")[["NoA", "Cair"]].sum()
    d = ds.df[ds.df["Dipakai"]]
    return d.groupby("Bulan")[["NoA", "OS", "OS Kol2", "OS NPF", "OS FAR", "CKPN"]].sum()
