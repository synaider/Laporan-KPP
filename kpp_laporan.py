"""Menyusun laporan Excel: semua pivot, grafik asli Excel, dan interpretasi."""
from __future__ import annotations

import io
import re

import numpy as np
import pandas as pd

from kpp_analisis import lbl
from kpp_grafik import SERI

STATUS = {"baik": "Baik", "waspada": "Waspada", "kritis": "Perlu tindakan", "info": "Catatan"}


def buat(judul: str, subjudul: str, ringkas: list[tuple[str, str]], narasi: dict[str, list], tabel: list[dict]) -> bytes:
    """tabel: [{nama, df, grafik: None|'column'|'bar'|'line', seri: [kolom], persen: [kolom], bulat: [kolom]}]"""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="xlsxwriter") as w:
        b = w.book
        F = lambda **k: b.add_format({"font_name": "Aptos Narrow", "font_size": 11, "valign": "vcenter", **k})
        f_judul, f_sub = F(bold=True, font_size=16, font_color="#00594f"), F(font_color="#5d6967")
        f_head = F(bold=True, bg_color="#00786e", font_color="#ffffff", text_wrap=True, border=1, border_color="#ffffff")
        f_teks, f_wrap, f_bagian = F(), F(text_wrap=True, valign="top"), F(bold=True, font_size=12, font_color="#00594f")
        f_num, f_int, f_pct = F(num_format="#,##0.00"), F(num_format="#,##0"), F(num_format='0.00"%"')
        t_teks, t_num, t_int, t_pct = (F(bold=True, top=1, bg_color="#e3f1ef", num_format=n) for n in ("@", "#,##0.00", "#,##0", '0.00"%"'))

        def cetak(ws):                                      # satu halaman lebar kalau dicetak
            ws.set_landscape()
            ws.set_paper(9)
            ws.fit_to_pages(1, 0)

        s = b.add_worksheet("Ringkasan")
        cetak(s)
        s.hide_gridlines(2)
        s.set_column(0, 0, 26)
        s.set_column(1, 1, 110)
        s.write(0, 0, judul, f_judul)
        s.write(1, 0, subjudul, f_sub)
        r = 3
        for k, v in ringkas:
            s.write(r, 0, k, f_teks)
            s.write(r, 1, v, f_teks)
            r += 1
        for bagian, poin in narasi.items():
            r += 1
            s.write(r, 0, bagian, f_bagian)
            r += 1
            for st, teks in poin:
                bersih = re.sub(r"\*\*", "", teks)
                s.write(r, 0, "Usulan" if st == "info" and bagian.startswith("Q3") else STATUS[st], f_wrap)
                s.write(r, 1, bersih, f_wrap)
                s.set_row(r, 15.5 * (1 + len(bersih) // 118))
                r += 1

        for t in tabel:
            df, nama = t["df"], t["nama"][:31]
            if df is None or df.empty:
                continue
            df = df.copy()
            df.columns = [lbl(c) if isinstance(c, pd.Timestamp) else str(c) for c in df.columns]
            idx = [lbl(i) if isinstance(i, pd.Timestamp) else str(i) for i in df.index]
            s = b.add_worksheet(nama)
            cetak(s)
            s.write(0, 0, t.get("judul", t["nama"]), f_judul)
            s.write(1, 0, t.get("ket", subjudul), f_sub)
            s.write(3, 0, t.get("baris", ""), f_head)
            for j, c in enumerate(df.columns):
                s.write(3, j + 1, c.replace("Kol2", "Kol 2").replace("DPD30", "DPD lebih dari 30"), f_head)
            for i, (n, row) in enumerate(zip(idx, df.to_numpy(object))):
                tot = n == "Total"
                s.write(4 + i, 0, n, t_teks if tot else f_teks)
                for j, v in enumerate(row):
                    c = df.columns[j]
                    if isinstance(v, str):
                        s.write(4 + i, j + 1, v, f_teks)
                        continue
                    f = (t_pct if tot else f_pct) if c in t.get("persen", []) else (t_int if tot else f_int) if c in t.get("bulat", []) or n == "Akun aktif" else (t_num if tot else f_num)
                    if np.isfinite(v):
                        s.write_number(4 + i, j + 1, v, f)
                    else:
                        s.write(4 + i, j + 1, "n/a", F(align="right", font_color="#8a9593"))
            s.set_column(0, 0, min(60, max(14, max(map(len, idx)) + 2)))
            for j, c in enumerate(df.columns):
                panjang = max((len(v) for v in df[c] if isinstance(v, str)), default=0)
                s.set_column(j + 1, j + 1, min(45, max(13, panjang + 2)))
            s.freeze_panes(4, 1)
            n = len(df) - (idx[-1] == "Total")
            if t.get("grafik") and n > 0:
                g = b.add_chart({"type": t["grafik"]})
                warna = SERI
                for k, c in enumerate(t["seri"]):
                    j = list(df.columns).index(c) + 1
                    g.add_series({"name": [nama, 3, j], "categories": [nama, 4, 0, 3 + n, 0], "values": [nama, 4, j, 3 + n, j], "gap": 60,
                                  "fill": {"color": warna[k % 5]}, "line": {"color": warna[k % 5], "width": 2 if t["grafik"] == "line" else 0.5}})
                if t["grafik"] == "bar":
                    g.set_y_axis({"reverse": True})
                    g.set_x_axis({"major_gridlines": {"visible": True, "line": {"color": "#e6eae9"}}})
                else:
                    g.set_y_axis({"major_gridlines": {"visible": True, "line": {"color": "#e6eae9"}}})
                g.set_title({"name": t.get("judul", nama), "name_font": {"size": 12}})
                g.set_legend({"none": True} if len(t["seri"]) == 1 else {"position": "bottom"})
                g.set_size({"width": 760, "height": max(320, 90 + 24 * n) if t["grafik"] == "bar" else 340})
                s.insert_chart(4 + len(df) + 2, 0, g)
    return buf.getvalue()
