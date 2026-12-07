#!/usr/bin/env python3
"""Unduh PDF artikel SLR dari sumber Open Access.

Sumber pencarian: Unpaywall dan OpenAlex.
Input : <folder_hasil_slr>/hasil_gabungan.csv
Output: <folder_hasil_slr>/pdf_artikel/ dan log_unduh_pdf.csv

Folder hasil dapat ditentukan melalui environment variable SLR_OUTPUT_DIR.
"""

import csv
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests


# =============================================================================
# PENGATURAN
# =============================================================================
EMAIL = "230411100134@student.trunojoyo.ac.id"
SCRIPT_DIR = Path(__file__).resolve().parent

# Default: folder hasil_slr yang sejajar dengan file unduh_pdf.py.
# Saat dipanggil oleh jalankan.py, nilainya disamakan dengan FOLDER_HASIL.
OUTPUT_DIR_ENV = os.environ.get("SLR_OUTPUT_DIR", "").strip()
if OUTPUT_DIR_ENV:
    OUTPUT_DIR = Path(OUTPUT_DIR_ENV).expanduser().resolve()
elif (Path.cwd() / "hasil_slr" / "hasil_gabungan.csv").exists():
    OUTPUT_DIR = (Path.cwd() / "hasil_slr").resolve()
elif (SCRIPT_DIR.parent / "hasil_slr" / "hasil_gabungan.csv").exists():
    OUTPUT_DIR = (SCRIPT_DIR.parent / "hasil_slr").resolve()
else:
    OUTPUT_DIR = (SCRIPT_DIR / "hasil_slr").resolve()

FILE_INPUT = OUTPUT_DIR / "hasil_gabungan.csv"
FOLDER_PDF = OUTPUT_DIR / "pdf_artikel"
FILE_LOG = OUTPUT_DIR / "log_unduh_pdf.csv"
JEDA = 1.0
TIMEOUT_API = 30
TIMEOUT_PDF = 90

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="backslashreplace")

session = requests.Session()
session.headers.update({
    "User-Agent": f"SLR-PDF-Downloader/2.0 (mailto:{EMAIL})",
    "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
})

FOLDER_PDF.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# UTILITAS
# =============================================================================
def bersihkan_doi(doi):
    doi = str(doi or "").strip()
    if doi.lower() in {"", "nan", "none", "null"}:
        return ""
    doi = re.sub(
        r"^(https?://(dx\.)?doi\.org/|doi:\s*)",
        "",
        doi,
        flags=re.IGNORECASE,
    )
    return doi.strip()


def nama_file(judul, tahun, doi):
    judul = str(judul or "Artikel")
    judul = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", judul)
    judul = re.sub(r"\s+", "_", judul.strip())
    judul = judul[:90].rstrip(" ._") or "Artikel"

    tahun = re.sub(r"[^0-9]", "", str(tahun or ""))[:4]
    suffix = re.sub(r"[^a-zA-Z0-9]", "_", str(doi or ""))[-24:].strip("_")
    bagian = [x for x in (tahun, judul, suffix) if x]
    return "_".join(bagian) + ".pdf"


def pdf_valid(path):
    """Memeriksa signature PDF di 1024 byte awal."""
    try:
        with open(path, "rb") as f:
            awal = f.read(1024)
        return b"%PDF-" in awal
    except OSError:
        return False


def get_json(url, *, params=None, label="API"):
    try:
        response = session.get(url, params=params, timeout=TIMEOUT_API)
        status = response.status_code
        if status != 200:
            detail = f"{label}: HTTP {status}"
            # Simpan respons singkat sebagai informasi diagnostik.
            try:
                detail += f" - {response.text[:180]}"
            except Exception:
                pass
            response.close()
            return None, detail
        try:
            data = response.json()
        except ValueError:
            response.close()
            return None, f"{label}: respons bukan JSON yang valid"
        response.close()
        return data, ""
    except requests.RequestException as exc:
        return None, f"{label}: {exc}"


# =============================================================================
# MENCARI PDF MELALUI UNPAYWALL
# =============================================================================
def cari_unpaywall(doi):
    url = f"https://api.unpaywall.org/v2/{quote(doi, safe='')}"
    data, error = get_json(
        url,
        params={"email": EMAIL},
        label="Unpaywall",
    )
    if not data:
        return None, error

    lokasi_utama = data.get("best_oa_location") or {}
    kandidat = [lokasi_utama] + (data.get("oa_locations") or [])
    for lokasi in kandidat:
        if not isinstance(lokasi, dict):
            continue
        pdf_url = lokasi.get("url_for_pdf")
        if pdf_url:
            return pdf_url, ""

    return None, "Unpaywall tidak menyediakan url_for_pdf"


# =============================================================================
# MENCARI PDF MELALUI OPENALEX
# =============================================================================
def cari_openalex(doi):
    url = f"https://api.openalex.org/works/https://doi.org/{quote(doi, safe='')}"
    data, error = get_json(
        url,
        params={"mailto": EMAIL},
        label="OpenAlex",
    )
    if not data:
        return None, error

    lokasi_utama = data.get("best_oa_location") or {}
    kandidat = [lokasi_utama] + (data.get("locations") or [])
    for lokasi in kandidat:
        if not isinstance(lokasi, dict):
            continue
        pdf_url = lokasi.get("pdf_url")
        if pdf_url:
            return pdf_url, ""

    return None, "OpenAlex tidak menyediakan pdf_url"


# =============================================================================
# MENGUNDUH DAN MEMVALIDASI PDF
# =============================================================================
def unduh_file(url, tujuan):
    """Unduh ke file sementara; pindahkan ke tujuan hanya jika valid PDF."""
    sementara = tujuan.with_suffix(tujuan.suffix + ".part")
    try:
        with session.get(
            url,
            timeout=TIMEOUT_PDF,
            stream=True,
            allow_redirects=True,
        ) as response:
            if response.status_code != 200:
                return False, f"HTTP {response.status_code} saat mengunduh PDF"

            iterator = response.iter_content(chunk_size=8192)
            awal = next(iterator, b"")
            if not awal or b"%PDF-" not in awal[:1024]:
                return False, "URL tidak mengembalikan file PDF (signature %PDF- tidak ditemukan)"

            total_byte = 0
            with open(sementara, "wb") as file:
                file.write(awal)
                total_byte += len(awal)
                for bagian in iterator:
                    if bagian:
                        file.write(bagian)
                        total_byte += len(bagian)

            if total_byte < 100:
                return False, "File PDF terlalu kecil atau tidak lengkap"

        if not pdf_valid(sementara):
            return False, "File hasil unduhan tidak lolos validasi PDF"

        os.replace(sementara, tujuan)
        return True, ""

    except requests.RequestException as exc:
        return False, f"Kesalahan jaringan saat mengunduh: {exc}"
    except OSError as exc:
        return False, f"Kesalahan menyimpan file: {exc}"
    finally:
        try:
            if sementara.exists():
                sementara.unlink()
        except OSError:
            pass


# =============================================================================
# PROSES UTAMA
# =============================================================================
def main():
    if not FILE_INPUT.exists():
        raise FileNotFoundError(
            "File dataset tidak ditemukan.\n"
            f"Lokasi yang dicari: {FILE_INPUT}\n"
            "Pastikan jalankan.py dan slr_fetch.py menyimpan hasil ke folder yang sama."
        )

    with open(FILE_INPUT, "r", encoding="utf-8-sig", newline="") as file:
        pembaca = csv.DictReader(file)
        kolom_dataset = pembaca.fieldnames or []
        dataset = list(pembaca)

    kolom_wajib = ["title", "year", "source", "doi"]
    kolom_tidak_ada = [kolom for kolom in kolom_wajib if kolom not in kolom_dataset]
    if kolom_tidak_ada:
        raise ValueError(
            f"Kolom dataset tidak lengkap: {kolom_tidak_ada}. "
            f"Kolom tersedia: {kolom_dataset}"
        )

    print("=" * 72)
    print("PROSES PENGUNDUHAN PDF ARTIKEL SLR")
    print("=" * 72)
    print(f"Dataset                      : {FILE_INPUT}")
    print(f"Jumlah artikel                : {len(dataset)}")
    print(f"Folder PDF                   : {FOLDER_PDF}")
    print(f"File laporan                 : {FILE_LOG}")
    print()

    hasil_log = []
    doi_diproses = set()

    for nomor, artikel in enumerate(dataset, start=1):
        judul = artikel.get("title", "") or ""
        tahun = artikel.get("year", "") or ""
        sumber = artikel.get("source", "") or ""
        doi = bersihkan_doi(artikel.get("doi", ""))

        status = ""
        sumber_pdf = ""
        lokasi_pdf = ""
        catatan = ""

        print(f"[{nomor}/{len(dataset)}] {judul[:90]}")

        if not doi:
            status = "DOI tidak tersedia"
        elif doi in doi_diproses:
            status = "DOI duplikat"
        else:
            doi_diproses.add(doi)
            tujuan = FOLDER_PDF / nama_file(judul, tahun, doi)

            if tujuan.exists() and pdf_valid(tujuan):
                status = "Sudah tersedia"
                sumber_pdf = "Folder lokal"
                lokasi_pdf = str(tujuan)
                print("  PDF valid sudah tersedia di folder lokal.")
            else:
                if tujuan.exists():
                    try:
                        tujuan.unlink()
                    except OSError:
                        pass

                url_pdf, catatan_unpaywall = cari_unpaywall(doi)
                if url_pdf:
                    sumber_pdf = "Unpaywall"
                else:
                    url_pdf, catatan_openalex = cari_openalex(doi)
                    if url_pdf:
                        sumber_pdf = "OpenAlex"
                    else:
                        status = "PDF Open Access tidak ditemukan"
                        catatan = f"{catatan_unpaywall}; {catatan_openalex}"

                if url_pdf:
                    berhasil, pesan = unduh_file(url_pdf, tujuan)
                    if berhasil:
                        status = "Berhasil diunduh"
                        lokasi_pdf = str(tujuan)
                        catatan = ""
                        print(f"  BERHASIL diunduh dari {sumber_pdf}.")
                    else:
                        status = "PDF tidak dapat diunduh"
                        catatan = pesan
                        sumber_pdf = ""
                        print(f"  GAGAL: {pesan}")

            time.sleep(JEDA)

        if status in {"DOI tidak tersedia", "DOI duplikat", "PDF Open Access tidak ditemukan"}:
            print(f"  {status}")

        hasil_log.append({
            "title": judul,
            "year": tahun,
            "source": sumber,
            "doi": doi,
            "status": status,
            "sumber_pdf": sumber_pdf,
            "file_pdf": lokasi_pdf,
            "catatan": catatan,
        })

    kolom_log = [
        "title", "year", "source", "doi", "status",
        "sumber_pdf", "file_pdf", "catatan",
    ]
    with open(FILE_LOG, "w", encoding="utf-8-sig", newline="") as file:
        penulis = csv.DictWriter(file, fieldnames=kolom_log)
        penulis.writeheader()
        penulis.writerows(hasil_log)

    hitung = lambda nilai: sum(1 for row in hasil_log if row["status"] == nilai)

    print()
    print("=" * 72)
    print("PENGUNDUHAN SELESAI")
    print("=" * 72)
    print(f"Total artikel                 : {len(dataset)}")
    print(f"Berhasil diunduh              : {hitung('Berhasil diunduh')}")
    print(f"Sudah tersedia sebelumnya     : {hitung('Sudah tersedia')}")
    print(f"PDF Open Access tidak ditemukan: {hitung('PDF Open Access tidak ditemukan')}")
    print(f"PDF gagal diunduh              : {hitung('PDF tidak dapat diunduh')}")
    print(f"Artikel tanpa DOI              : {hitung('DOI tidak tersedia')}")
    print(f"DOI duplikat                   : {hitung('DOI duplikat')}")
    print()
    print(f"Folder PDF                    : {FOLDER_PDF}")
    print(f"Laporan                       : {FILE_LOG}")
    print("=" * 72)


if __name__ == "__main__":
    main()
