# =============================================================================
# kueri.py — Tahap 1: Kueri Pencarian Scopus (5 Blok Konsep)
# Topik: Klasifikasi Multi-Label Kategori Jamu Tradisional Madura
#        Menggunakan Algoritma LSTM vs GRU
# =============================================================================

from itertools import product

# Rentang tahun publikasi (2021 sampai sekarang)
TAHUN_MULAI = 2021
TAHUN_AKHIR = 2026

# Pilih tingkat ketatnya kueri:
# - "ketat_5_blok"   : semua 5 blok digabung AND (paling spesifik)
# - "longgar_4_blok" : Metode + Pembanding digabung OR, Evaluasi tetap dipakai
# - "longgar_3_blok" : Metode + Pembanding digabung OR, tanpa blok Evaluasi
MODE_KUERI = "ketat_5_blok"


# =============================================================================
# 5 BLOK KONSEP
# Dalam blok pakai OR, antar-blok pakai AND.
# =============================================================================

# Blok 1: Objek penelitian (jamu, obat herbal tradisional, tanaman obat)
OBJEK = (
    'jamu OR "Indonesian jamu" OR "traditional herbal medicine" '
    'OR "herbal medicine" OR "Indonesian traditional medicine" '
    'OR "Indonesian herbal medicine" OR "traditional medicine" '
    'OR "herbal products" OR "medicinal plants" OR "medicinal herbs" '
    'OR "herbal remedies" OR phytomedicine OR ethnomedicine'
)

# Blok 2: Metode utama (LSTM dan arsitektur RNN terkait)
METODE = (
    'LSTM OR "Long Short-Term Memory" OR BiLSTM '
    'OR "bidirectional LSTM" OR "recurrent neural network" OR "deep learning"'
)

# Blok 3: Konteks tugas (klasifikasi multi-label dan klasifikasi teks/produk)
KONTEKS = (
    '"multi-label classification" OR multilabel OR "multi label classification" '
    'OR "multi-label text classification" OR "text classification" '
    'OR "product classification" OR classification '
    'OR categorization OR categorisation OR "text mining"'
)

# Blok 4: Pembanding (GRU dan komparasi model)
PEMBANDING = (
    'GRU OR "Gated Recurrent Unit" OR BiGRU '
    'OR "bidirectional GRU" OR comparison OR comparative OR benchmark'
)

# Blok 5: Aplikasi / Evaluasi kinerja klasifikasi
APLIKASI_EVALUASI = (
    'accuracy OR "F1-score" OR "f1 score" OR precision OR recall '
    'OR "hamming loss" OR performance OR evaluation '
    'OR "decision support" OR identification'
)

# Alias untuk kompatibilitas dengan skrip lain
DOMAIN = OBJEK
KLASIFIKASI = KONTEKS
ALGORITMA = f'{METODE} OR {PEMBANDING}'


# =============================================================================
# SCOPUS (Artikel & Prosiding berbahasa Inggris, 2021-2026)
# =============================================================================

_FILTER_SCOPUS = (
    'AND (DOCTYPE(ar) OR DOCTYPE(cp)) '
    'AND LANGUAGE(english) '
    f'AND PUBYEAR > {TAHUN_MULAI - 1} AND PUBYEAR < {TAHUN_AKHIR + 1}'
)

SCOPUS_5_BLOK = (
    'TITLE-ABS-KEY('
    f'({OBJEK}) AND ({METODE}) AND ({KONTEKS}) '
    f'AND ({PEMBANDING}) AND ({APLIKASI_EVALUASI})'
    f') {_FILTER_SCOPUS}'
)

SCOPUS_4_BLOK = (
    'TITLE-ABS-KEY('
    f'({OBJEK}) AND ({METODE} OR {PEMBANDING}) '
    f'AND ({KONTEKS}) AND ({APLIKASI_EVALUASI})'
    f') {_FILTER_SCOPUS}'
)

SCOPUS_3_BLOK = (
    'TITLE-ABS-KEY('
    f'({OBJEK}) AND ({METODE} OR {PEMBANDING}) AND ({KONTEKS})'
    f') {_FILTER_SCOPUS}'
)

_PILIHAN_SCOPUS = {
    "ketat_5_blok": SCOPUS_5_BLOK,
    "longgar_4_blok": SCOPUS_4_BLOK,
    "longgar_3_blok": SCOPUS_3_BLOK,
}

if MODE_KUERI not in _PILIHAN_SCOPUS:
    raise ValueError(f"MODE_KUERI tidak dikenal: {MODE_KUERI}")

SCOPUS = _PILIHAN_SCOPUS[MODE_KUERI]


# =============================================================================
# Cadangan definisi WOS & ScienceDirect (jika tetap dipakai)
# =============================================================================

WOS = (
    f'TS=({DOMAIN}) '
    f'AND TS=({KLASIFIKASI}) '
    f'AND TS=({ALGORITMA}) '
    'AND DT=(Article OR Proceedings Paper)'
)


# =============================================================================
# SCIENCEDIRECT
# Field "title" = judul artikel.
# Field "qs"    = pencarian isi/metadata sesuai dukungan API.
# Masing-masing field maksimal 250 karakter.
# Empat kombinasi dibuat untuk multi-label/text classification x LSTM/GRU.
# =============================================================================

SD_TITLE = (
    '(jamu OR "herbal medicine" OR "traditional medicine" '
    'OR "medicinal plant" OR "herbal product")'
)

SD_KOMPONEN_QS = [
    [
        '("multi-label classification" OR multilabel OR "multi label classification")',
        '("text classification" OR "product classification" OR classification '
        'OR categorization OR categorisation OR "text mining")',
    ],
    [
        '(LSTM OR "Long Short-Term Memory" OR BiLSTM)',
        '(GRU OR "Gated Recurrent Unit" OR BiGRU)',
    ],
]

SCIENCEDIRECT = [
    {
        'title': SD_TITLE,
        'qs': ' AND '.join(kombinasi),
    }
    for kombinasi in product(*SD_KOMPONEN_QS)
]


def _cek_jumlah_scopus():
    """Cek jumlah hasil tiap mode kueri di Scopus API memakai SCOPUS_API_KEY."""
    import json
    import os
    import urllib.parse
    import urllib.request

    api_key = os.environ.get("SCOPUS_API_KEY", "").strip()
    if not api_key:
        print("Set dulu SCOPUS_API_KEY di PowerShell:")
        print('  $env:SCOPUS_API_KEY = "API_KEY_KAMU"')
        return

    for nama, q in _PILIHAN_SCOPUS.items():
        url = (
            "https://api.elsevier.com/content/search/scopus?query="
            + urllib.parse.quote(q)
            + "&count=1"
        )
        req = urllib.request.Request(
            url,
            headers={"X-ELS-APIKey": api_key, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                total = data["search-results"]["opensearch:totalResults"]
                print(f"{nama:16s} -> {total} hasil")
        except Exception as exc:
            print(f"{nama:16s} -> GAGAL: {exc}")


if __name__ == "__main__":
    import sys

    print(f"MODE_KUERI aktif: {MODE_KUERI}")
    print(f"Rentang tahun   : {TAHUN_MULAI}-{TAHUN_AKHIR}")
    print("\nKueri Scopus aktif:\n" + SCOPUS + "\n")
    if "--cek" in sys.argv:
        _cek_jumlah_scopus()
    else:
        print("Untuk cek jumlah hasil di Scopus API, jalankan:")
        print("  python .\\1_skrip_python\\kueri.py --cek")
