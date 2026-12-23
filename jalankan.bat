@echo off
cd /d "%~dp0"
where python >nul 2>nul || (echo Python belum terpasang. Pasang Python 3.12 dari python.org lalu coba lagi. & pause & exit /b)
if not exist .venv (
  echo Menyiapkan aplikasi untuk pertama kali, mohon tunggu ...
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt || (echo Instalasi gagal. Cek koneksi internet atau izin kantor. & rmdir /s /q .venv & pause & exit /b)
)
.venv\Scripts\python -m streamlit run app.py
pause
