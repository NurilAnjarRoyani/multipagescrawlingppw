#!/usr/bin/env python3
"""
ekstrak_referensi.py — Tahap 3: Ekstrak Daftar Referensi (OpenAlex + cadangan Crossref)

Membaca hasil_gabungan.csv, mengambil daftar referensi tiap jurnal lewat DOI
dari OpenAlex (cadangan: Crossref), lalu menyimpan referensi_long.csv dengan kolom:
  paper_id, paper_title, paper_year, ref_id, ref_doi, ref_title, ref_year

Semua respons API disimpan di folder cache agar aman diulang kapan saja.
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Modul 'requests' belum terpasang. Jalankan: pip install requests")


OPENALEX_WORK_URL = "https://api.openalex.org/works/https://doi.org/{doi}"
OPENALEX_LIST_URL = "https://api.openalex.org/works"
CROSSREF_WORK_URL = "https://api.crossref.org/works/{doi}"

OUTPUT_FIELDS = [
    "paper_id",
    "paper_title",
    "paper_year",
    "ref_id",
    "ref_doi",
    "ref_title",
    "ref_year",
]


def log(msg: str) -> None:
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def norm_doi(doi: str) -> str:
    if not doi:
        return ""
    doi = str(doi).strip().lower()
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi)
    return doi.strip()


def short_oa_id(oa_url_or_id: str) -> str:
    if not oa_url_or_id:
        return ""
    return str(oa_url_or_id).rstrip("/").split("/")[-1]


def safe_year(val) -> str:
    if val is None:
        return ""
    m = re.search(r"(19\d{2}|20\d{2})", str(val))
    return m.group(1) if m else ""


def clean_text(val: str) -> str:
    if not val:
        return ""
    return " ".join(str(val).split())


def md5_hex(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def cache_path(cache_dir: Path, bucket: str, key: str) -> Path:
    return cache_dir / bucket / f"{key}.json"


def cache_load(cache_dir: Path, bucket: str, key: str):
    p = cache_path(cache_dir, bucket, key)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
    return None


def cache_save(cache_dir: Path, bucket: str, key: str, data) -> None:
    p = cache_path(cache_dir, bucket, key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def http_get_json(session: requests.Session, url: str, *, params=None, pause: float = 0.12,
                  tries: int = 4, label: str = ""):
    """GET JSON dengan retry untuk 429/5xx; mengembalikan None bila 404."""
    for attempt in range(tries):
        try:
            resp = session.get(url, params=params, timeout=30)
        except requests.RequestException as exc:
            if attempt == tries - 1:
                log(f"{label}: gagal koneksi ({exc})")
                return None
            time.sleep(2 ** attempt)
            continue

        if resp.status_code == 200:
            time.sleep(pause)
            return resp.json()
        if resp.status_code == 404:
            time.sleep(pause)
            return {"_not_found": True}
        if resp.status_code in (429, 500, 502, 503, 504):
            wait = (2 ** attempt) * 1.5
            log(f"{label}: HTTP {resp.status_code}, menunggu {wait:.1f} detik...")
            time.sleep(wait)
            continue
        log(f"{label}: HTTP {resp.status_code}")
        return None
    return None


def fetch_openalex_work(session: requests.Session, doi: str, cache_dir: Path,
                        email: str, oa_api_key: str):
    key = md5_hex(doi)
    cached = cache_load(cache_dir, "openalex_work", key)
    if cached is not None:
        return None if cached.get("_not_found") else cached

    params = {"select": "id,doi,title,publication_year,referenced_works"}
    if email:
        params["mailto"] = email
    if oa_api_key:
        params["api_key"] = oa_api_key

    url = OPENALEX_WORK_URL.format(doi=doi)
    data = http_get_json(session, url, params=params, pause=0.12, label=f"OpenAlex {doi}")
    if data is None:
        return None
    cache_save(cache_dir, "openalex_work", key, data)
    return None if data.get("_not_found") else data


def fetch_openalex_ref_details(session: requests.Session, ref_ids: list[str], cache_dir: Path,
                               email: str, oa_api_key: str) -> dict[str, dict]:
    """Ambil metadata (doi, title, year) untuk daftar ID OpenAlex W... secara batch + cache."""
    details: dict[str, dict] = {}
    missing: list[str] = []

    for rid in ref_ids:
        short_id = short_oa_id(rid)
        if not short_id:
            continue
        cached = cache_load(cache_dir, "openalex_ref", short_id)
        if cached is not None:
            details[short_id] = cached
        else:
            missing.append(short_id)

    # Deduplikasi urutan
    missing = list(dict.fromkeys(missing))
    for i in range(0, len(missing), 50):
        batch = missing[i:i + 50]
        params = {
            "filter": "ids.openalex:" + "|".join(batch),
            "per-page": 50,
            "select": "id,doi,title,publication_year",
        }
        if email:
            params["mailto"] = email
        if oa_api_key:
            params["api_key"] = oa_api_key

        data = http_get_json(
            session,
            OPENALEX_LIST_URL,
            params=params,
            pause=0.12,
            label=f"OpenAlex refs batch {i // 50 + 1}",
        )
        found_ids = set()
        if data and not data.get("_not_found"):
            for w in data.get("results", []) or []:
                sid = short_oa_id(w.get("id", ""))
                if not sid:
                    continue
                item = {
                    "id": sid,
                    "doi": norm_doi(w.get("doi", "")),
                    "title": clean_text(w.get("title", "")),
                    "year": safe_year(w.get("publication_year")),
                }
                cache_save(cache_dir, "openalex_ref", sid, item)
                details[sid] = item
                found_ids.add(sid)

        # Simpan placeholder untuk ID yang tidak ditemukan agar tidak diulang terus
        for sid in batch:
            if sid not in found_ids:
                item = {"id": sid, "doi": "", "title": "", "year": ""}
                cache_save(cache_dir, "openalex_ref", sid, item)
                details[sid] = item

    return details


def fetch_crossref_work(session: requests.Session, doi: str, cache_dir: Path, email: str):
    key = md5_hex(doi)
    cached = cache_load(cache_dir, "crossref_work", key)
    if cached is not None:
        return None if cached.get("_not_found") else cached

    params = {"mailto": email} if email else None
    url = CROSSREF_WORK_URL.format(doi=doi)
    data = http_get_json(session, url, params=params, pause=0.15, label=f"Crossref {doi}")
    if data is None:
        return None
    if data.get("_not_found"):
        cache_save(cache_dir, "crossref_work", key, data)
        return None

    msg = data.get("message", {}) or {}
    cache_save(cache_dir, "crossref_work", key, msg)
    return msg


def parse_crossref_references(msg: dict) -> list[dict]:
    refs = []
    for item in msg.get("reference", []) or []:
        r_doi = norm_doi(item.get("DOI", ""))
        r_title = clean_text(
            item.get("article-title")
            or item.get("volume-title")
            or item.get("series-title")
            or item.get("unstructured")
            or ""
        )
        r_year = safe_year(item.get("year"))
        if not r_doi and not r_title:
            continue
        if r_doi:
            r_id = r_doi
        else:
            sig = f"{re.sub(r'[^a-z0-9]', '', r_title.lower())}|{r_year}"
            r_id = f"cr:{md5_hex(sig)[:12]}"
        refs.append({
            "ref_id": r_id,
            "ref_doi": r_doi,
            "ref_title": r_title,
            "ref_year": r_year,
        })
    return refs


def resolve_default_input() -> Path:
    candidates = [
        Path("hasil_slr/hasil_gabungan.csv"),
        Path(__file__).resolve().parent / "hasil_slr" / "hasil_gabungan.csv",
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def make_paper_id(row: dict, idx: int) -> str:
    doi = norm_doi(row.get("doi", ""))
    if doi:
        return doi
    sid = clean_text(row.get("source_id", ""))
    if sid:
        return sid
    return f"paper_{idx}"


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Ekstrak daftar referensi tiap jurnal lewat DOI (OpenAlex + cadangan Crossref)."
    )
    ap.add_argument(
        "--input",
        default="",
        help="path ke hasil_gabungan.csv (bawaan: cari otomatis hasil_slr/hasil_gabungan.csv)",
    )
    ap.add_argument(
        "--out",
        default="hasil_slr/referensi_long.csv",
        help="path output referensi_long.csv (bawaan: hasil_slr/referensi_long.csv)",
    )
    ap.add_argument(
        "--cache-dir",
        default="hasil_slr/cache_referensi",
        help="folder cache API (bawaan: hasil_slr/cache_referensi)",
    )
    ap.add_argument(
        "--email",
        default=os.environ.get("SLR_EMAIL", ""),
        help="email untuk polite pool OpenAlex/Crossref (opsional)",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=0,
        help="batasi jumlah jurnal yang diproses untuk uji cepat (0 = semua)",
    )
    args = ap.parse_args()

    input_path = Path(args.input) if args.input else resolve_default_input()
    if not input_path.exists():
        sys.exit(f"File input tidak ditemukan: {input_path}")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    oa_api_key = os.environ.get("OPENALEX_API_KEY", "").strip()

    with open(input_path, "r", encoding="utf-8-sig", newline="") as f:
        papers = list(csv.DictReader(f))

    if args.limit > 0:
        papers = papers[: args.limit]

    log(f"Membaca {len(papers)} jurnal dari {input_path}")

    session = requests.Session()
    ua_mail = f"mailto:{args.email}" if args.email else "mailto:research@example.org"
    session.headers["User-Agent"] = f"slr-bibliometrik/1.0 ({ua_mail})"

    # Langkah 1: Kumpulkan work OpenAlex dan fallback Crossref per jurnal
    paper_entries = []
    all_oa_ref_ids: list[str] = []
    stats = {"no_doi": 0, "openalex": 0, "crossref": 0, "kosong": 0}

    for idx, row in enumerate(papers, start=1):
        p_id = make_paper_id(row, idx)
        p_title = clean_text(row.get("title", ""))
        p_year = safe_year(row.get("year", ""))
        doi = norm_doi(row.get("doi", ""))

        if not doi:
            stats["no_doi"] += 1
            continue

        oa_work = fetch_openalex_work(session, doi, cache_dir, args.email, oa_api_key)
        oa_refs = (oa_work or {}).get("referenced_works") or []

        if oa_refs:
            stats["openalex"] += 1
            short_refs = [short_oa_id(r) for r in oa_refs if short_oa_id(r)]
            all_oa_ref_ids.extend(short_refs)
            paper_entries.append({
                "paper_id": p_id,
                "paper_title": p_title,
                "paper_year": p_year,
                "source": "openalex",
                "oa_refs": short_refs,
            })
        else:
            cr_work = fetch_crossref_work(session, doi, cache_dir, args.email)
            cr_refs = parse_crossref_references(cr_work) if cr_work else []
            if cr_refs:
                stats["crossref"] += 1
                paper_entries.append({
                    "paper_id": p_id,
                    "paper_title": p_title,
                    "paper_year": p_year,
                    "source": "crossref",
                    "cr_refs": cr_refs,
                })
            else:
                stats["kosong"] += 1

        if idx % 25 == 0 or idx == len(papers):
            log(f"Progres jurnal: {idx}/{len(papers)}")

    # Langkah 2: Ambil detail referensi OpenAlex secara batch
    unique_oa_refs = list(dict.fromkeys(all_oa_ref_ids))
    log(f"Mengambil detail {len(unique_oa_refs)} referensi unik dari OpenAlex (dengan cache)...")
    oa_details = fetch_openalex_ref_details(session, unique_oa_refs, cache_dir, args.email, oa_api_key)

    # Langkah 3: Susun baris long-format (satu baris per pasangan jurnal-referensi)
    long_rows = []
    unique_ref_ids = set()

    for entry in paper_entries:
        seen_pairs = set()
        if entry["source"] == "openalex":
            for sid in entry["oa_refs"]:
                meta = oa_details.get(sid, {})
                r_doi = meta.get("doi", "")
                r_id = r_doi if r_doi else sid
                if r_id in seen_pairs:
                    continue
                seen_pairs.add(r_id)
                unique_ref_ids.add(r_id)
                long_rows.append({
                    "paper_id": entry["paper_id"],
                    "paper_title": entry["paper_title"],
                    "paper_year": entry["paper_year"],
                    "ref_id": r_id,
                    "ref_doi": r_doi,
                    "ref_title": meta.get("title", ""),
                    "ref_year": meta.get("year", ""),
                })
        else:
            for ref in entry["cr_refs"]:
                r_id = ref["ref_id"]
                if r_id in seen_pairs:
                    continue
                seen_pairs.add(r_id)
                unique_ref_ids.add(r_id)
                long_rows.append({
                    "paper_id": entry["paper_id"],
                    "paper_title": entry["paper_title"],
                    "paper_year": entry["paper_year"],
                    "ref_id": r_id,
                    "ref_doi": ref["ref_doi"],
                    "ref_title": ref["ref_title"],
                    "ref_year": ref["ref_year"],
                })

    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(long_rows)

    log("SELESAI Tahap 3")
    log(f"  Jurnal diproses         : {len(papers)}")
    log(f"  Tanpa DOI (dilewati)    : {stats['no_doi']}")
    log(f"  Referensi via OpenAlex  : {stats['openalex']} jurnal")
    log(f"  Referensi via Crossref  : {stats['crossref']} jurnal")
    log(f"  Tanpa data referensi    : {stats['kosong']} jurnal")
    log(f"  Total baris disimpan    : {len(long_rows)} -> {out_path}")
    log(f"  Referensi unik (ref_id) : {len(unique_ref_ids)}")


if __name__ == "__main__":
    main()
