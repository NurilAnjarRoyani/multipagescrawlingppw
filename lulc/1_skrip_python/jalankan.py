# =============================================================================
# =============================================================================
# jalankan.py — Menjalankan pencarian SLR, lalu mengunduh PDF Open Access
# Simpan satu folder dengan slr_fetch.py, kueri.py, dan unduh_pdf.py.
# =============================================================================

import os
import subprocess
import sys
from pathlib import Path


SCOPUS_API_KEY = "11fed007db2a844938a3a323937cf38e"          # key Elsevier (dipakai Scopus dan ScienceDirect)
WOS_API_KEY = "8115787bce9f8262291258e36891fa6dcfcd20be"             # key Web of Science Starter API (kosongkan jika belum punya)
EMAIL = "230411100134@student.trunojoyo.ac.id"

DATABASE = ["scopus"]
FILE_KUERI = "kueri.py"
FOLDER_HASIL = "../hasil_slr"
LENGKAPI_ABSTRAK = True
UNDUH_PDF_OTOMATIS = False
# -----------------------------------------------------------------------------


FOLDER = Path(__file__).resolve().parent
os.chdir(FOLDER)
sys.path.insert(0, str(FOLDER))

if SCOPUS_API_KEY:
    os.environ["SCOPUS_API_KEY"] = SCOPUS_API_KEY
if WOS_API_KEY:
    os.environ["WOS_API_KEY"] = WOS_API_KEY

import slr_fetch  # noqa: E402

# Atur key juga langsung pada modul, termasuk untuk sesi Python/Jupyter berulang.
if SCOPUS_API_KEY:
    slr_fetch.SCOPUS_API_KEY = SCOPUS_API_KEY
if WOS_API_KEY:
    slr_fetch.WOS_API_KEY = WOS_API_KEY

argumen = [
    "slr_fetch.py",
    "--sources", *DATABASE,
    "--config", FILE_KUERI,
    "--out", FOLDER_HASIL,
]
if EMAIL:
    argumen += ["--email", EMAIL]
if not LENGKAPI_ABSTRAK:
    argumen.append("--no-enrich")

sys.argv = argumen
slr_sukses = False
try:
    slr_fetch.main()
    slr_sukses = True
except SystemExit as exc:
    if exc.code in (None, 0):
        slr_sukses = True
    else:
        print(f"Proses pencarian SLR berhenti dengan kode: {exc.code}")


# Jalankan pengunduh hanya jika pencarian menghasilkan file gabungan.
if UNDUH_PDF_OTOMATIS and slr_sukses:
    folder_hasil_absolut = (FOLDER / FOLDER_HASIL).resolve()
    file_dataset = folder_hasil_absolut / "hasil_gabungan.csv"
    file_unduh = FOLDER / "unduh_pdf.py"

    if not file_unduh.exists():
        print(f"File unduh_pdf.py tidak ditemukan: {file_unduh}")
    elif not file_dataset.exists():
        print(f"File hasil_gabungan.csv tidak ditemukan: {file_dataset}")
    else:
        print("\nMemulai proses pengunduhan PDF Open Access...")
        env = os.environ.copy()
        env["SLR_OUTPUT_DIR"] = str(folder_hasil_absolut)
        hasil = subprocess.run(
            [sys.executable, str(file_unduh)],
            cwd=str(FOLDER),
            env=env,
            check=False,
        )
        if hasil.returncode != 0:
            print(f"Proses unduh PDF selesai dengan kode: {hasil.returncode}")


 