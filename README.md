# multipagescrawlingppw

Gabungan dua aplikasi Flask (1 gateway, 1 port **9024**) untuk tugas PPW:

- **/pagerank/** — Web Crawling + Graph + PageRank (MySQL)
- **/bibliometrik/** — Dashboard Bibliometrik SLR (Plotly/NetworkX)

## Struktur
`	ext
.
├── docker-compose.yml          # orkestrasi semua service (port 9024)
├── .env.example
├── nginx/
│   ├── default.conf            # reverse proxy / gateway
│   └── index.html              # portal landing
├── PPW-PageRank/               # app crawling + pagerank (Flask + MySQL)
└── lulc/                       # app dashboard bibliometrik (Flask)
`

## Audit ringkas (temuan & tindakan)

| Area | Temuan | Tindakan |
|---|---|---|
| Port | lulc expose 9024 langsung; PPW-PageRank belum dockerized | 1 gateway Nginx expose **9024**, kedua app di belakangnya |
| Routing subpath | lulc punya hardcoded /api/... & /assets/...; PPW-PageRank punya 2 hardcoded fetch di crawling.html | lulc: pakai equest.script_root (BASE) di template; PPW-PageRank: pakai url_for(...) |
| Reverse proxy | Belum ada dukungan SCRIPT_NAME/X-Forwarded-Prefix | Tambah ProxyFix di kedua app + set header proxy Nginx |
| DB init | PPW-PageRank tidak auto create_all() | Tambah db.create_all() aman saat startup (container/fresh DB) |
| Secret/config | .env bisa ikut ke image/git | Tambah .gitignore + .dockerignore; sediakan .env.example |
| Artefak | Ada __pycache__, .pytest_cache, .env di source | Diabaikan via .gitignore/.dockerignore |

## Menjalankan (Docker)
Prasyarat: Docker + Docker Compose.

`ash
cp .env.example .env
# edit .env (password/secret) seperlunya
docker compose up --build -d
`

Akses:
- Portal: http://localhost:9024/
- PageRank: http://localhost:9024/pagerank/
- Bibliometrik: http://localhost:9024/bibliometrik/

Stop:
`ash
docker compose down
`

## Catatan
- Data MySQL persisten di volume mysql_data; data SLR bibliometrik di-mount dari ./lulc/hasil_slr.
- App PageRank membuat tabel otomatis saat start (create_all) untuk kemudahan deploy; untuk produksi gunakan migrasi terkelola.
- Jangan commit .env (sudah di-ignore).

## Repo
Target: https://github.com/NurilAnjarRoyani/multipagescrawlingppw.git
