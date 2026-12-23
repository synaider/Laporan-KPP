"""
Pemantauan KPP. Jalankan:  streamlit run app.py
"""
import streamlit as st

import halaman as H
from tampilan import panel_samping, pasang_gaya

st.set_page_config("Pemantauan KPP", ":material/monitoring:", layout="wide", initial_sidebar_state="expanded")
pasang_gaya()

P = st.Page
H.HAL["monitor"] = P(H.monitoring, title="Monitoring", icon=":material/notification_important:")
hal = st.navigation({
    "Mulai": [P(H.upload, title="Upload & Cek Data", icon=":material/upload_file:", default=True)],
    "Analisis": [
        P(H.ringkasan, title="Ringkasan", icon=":material/dashboard:"),
        H.HAL["monitor"],
        P(H.penyaluran, title="Penyaluran", icon=":material/payments:"),
        P(H.portofolio, title="Portofolio", icon=":material/account_balance:"),
        P(H.rollrate, title="Roll Rate", icon=":material/moving:"),
        P(H.tiket, title="Ticket Size vs Kualitas", icon=":material/grid_view:"),
        P(H.booking_kualitas, title="Booking vs Kualitas", icon=":material/scatter_plot:"),
        P(H.pertumbuhan, title="Pertumbuhan", icon=":material/trending_up:"),
        P(H.pivot, title="Pivot Bebas", icon=":material/pivot_table_chart:")],
    "Referensi": [P(H.tentang, title="Tentang KPP", icon=":material/menu_book:")],
})
panel_samping()
hal.run()
