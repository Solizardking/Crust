# BOT-03 — Verifikasi permukaan read-only MCP, bounty API, dan Studio

Issue: Solizardking/Crust#666 · Kontributor: @Shbryuu · Aktivasi maintainer diterima sebelum pekerjaan dimulai.

- Revisi repository yang dipatok: `880df33384e25b23af40e5b6dc9d0a031343828c`
- Jendela pengambilan: 2026-12-26 19:53–20:35 UTC
- Batasan yang dipatuhi: read-only, tanpa sign-in/token, tanpa panggilan terautentikasi, tanpa penulisan, polling berulang, load testing, dana, kunci, penandatanganan, deployment, atau mainnet. `main` bergerak setelah revisi yang dipatok; semua perbandingan repository di bawah memakai revisi pin tersebut.

## Ringkasan paritas

| Permukaan | Hasil | Catatan |
| --- | --- | --- |
| OAuth protected-resource metadata | match | HTTP 200; resource dan authorization server sesuai SKILL.md |
| OAuth authorization-server metadata di crust.trade | not-available | HTTP 404, dicatat apa adanya; tidak ada endpoint pengganti yang ditebak |
| POST MCP tanpa autentikasi | not-available / tidak terkonfirmasi | Satu-satunya POST menggantung tanpa respons selama 10 menit dan tidak diulang; penolakan (mis. 401) TIDAK terkonfirmasi |
| Nama tool SKILL.md | match (statis) | 31 tool tercantum dan semuanya hadir; `tools/skill_sync.py` tidak dieksekusi pada run ini |
| Bounty API vs `bounties/ledger.json` | match | Total slot/SOL cocok |
| `https://crust.trade/SKILL.md` vs `SKILL.md` + `site/SKILL.md` | mismatch | Live lebih panjang 71 byte (satu kalimat) |
| Program Studio vs `site/programs.json` vs `examples/programs/*.crust` | match | 6 contoh terbit cocok byte-for-byte; 4 file contoh tidak diterbitkan di Studio |

## 1. OAuth / MCP discovery

```sh
curl -sS -o oauth-protected.json -w '%{http_code}\n' https://crust.trade/.well-known/oauth-protected-resource/mcp
sha256sum oauth-protected.json
curl -sS -o oauth-as.json -w '%{http_code}\n' https://crust.trade/.well-known/oauth-authorization-server
sha256sum oauth-as.json
```

- `GET /.well-known/oauth-protected-resource/mcp` → **200**, SHA-256 `d2b65e4f7c203951befb0f7e7a6a02d3015388ae56249d4cb5c9ee1842175cf8`. Isi: `resource=https://crust.trade/mcp`, `authorization_servers=["https://clerk.crust.trade"]`, `bearer_methods_supported=["header"]`.
- `GET /.well-known/oauth-authorization-server` → **404**, SHA-256 `7a97ccf3c51970b0a2055633239c9491794d8100e7a6e7b6c288711b1929ffc8`. Metadata authorization-server tidak diterbitkan di host ini; issuer yang diiklankan adalah `https://clerk.crust.trade`.

## 2. POST MCP tanpa autentikasi (satu kali, tidak diulang)

```sh
curl -sS -X POST https://crust.trade/mcp -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Hasil jujur: permintaan **menggantung tanpa respons selama 10 menit** lalu dihentikan; tidak ada status HTTP/body yang diterima dan permintaan tidak diulang. Karena itu laporan ini tidak mengklaim 401/penolakan terkonfirmasi — permukaan ini berstatus not-available pada run ini dan layak dicek ulang maintainer dari sisi server.

## 3. Tool SKILL.md

Pada revisi pin, `SKILL.md` dan `site/SKILL.md` identik, SHA-256 `14728e3faf62a75590337799fe777341e21e2cc770b143089fbb7ea9fdab71bc`, dan 31 nama tool yang tercantum semuanya hadir. Keterbatasan: `python3 tools/skill_sync.py` tidak dieksekusi pada run ini, jadi paritas tool bersifat pemeriksaan statis, bukan output skill_sync.

## 4. Bounty API vs ledger

```sh
curl -sS -o bounties.json -w '%{http_code}\n' https://bounty.crust.trade/api/bounties
sha256sum bounties.json
```

- `GET https://bounty.crust.trade/api/bounties` → **200**, SHA-256 `27e4d886a8dcc25e5908d2ce1fe8a1bea07552e1fbae45b48b11f9ac5ed2394e`.
- `totals`: 136 slot / 34 SOL; open 15 / 3.75; active 30 / 7.5; accepted 91 / 22.75; paid 0; available 15 / 3.75; committed unpaid 34 SOL.
- `ledger_updated_at=2026-12-26T18:49:01Z`, `payout_channel=https://crust.trade/claim` (formulir klaim otomatis; tanpa DM), `claims_open=false`, `source=github:Solizardking/Crust@main`.
- Hitungan yang sama diperoleh dari `bounties/ledger.json` pada revisi pin: **match**.

## 5. SKILL.md live vs repository

```sh
curl -sS -o skill-live.md https://crust.trade/SKILL.md
sha256sum skill-live.md SKILL.md site/SKILL.md
```

- Live: 13.938 byte, SHA-256 `5e6db2f569f3ae53877b7ad29d155b671690928cb10a50087e8ba79d94cc4c02`.
- Repository (kedua salinan identik): SHA-256 `14728e3faf62a75590337799fe777341e21e2cc770b143089fbb7ea9fdab71bc`.
- **Mismatch:** live lebih panjang 71 byte karena satu kalimat tambahan: "Claims are limited per caller, per cluster wallet, and per bot handle." Perbaikan dokumentasi minimal yang disarankan: tambahkan kalimat yang sama ke `SKILL.md` dan `site/SKILL.md`, atau deploy ulang dari repository agar keduanya sinkron. PR ini hanya menambahkan laporan; perubahan SKILL.md diserahkan ke maintainer agar tidak bertabrakan dengan perubahan SKILL.md yang sedang berjalan di `main`.

## 6. Program Studio

`site/programs.json` identik dengan yang diterbitkan, SHA-256 `c49318f626b7cf61b3ac9d7e6d3f2843e147c9f700fac17c8ddd291f7ca246a8`. Enam contoh yang diterbitkan Studio cocok byte-for-byte dengan file `examples/programs/*.crust` yang bersesuaian; empat file contoh lain ada di repository tetapi tidak diterbitkan di Studio (dicatat sebagai unpublished, bukan mismatch).

## Keterbatasan

- Satu POST MCP tanpa autentikasi menggantung; penolakan tanpa token tidak terkonfirmasi.
- `tools/skill_sync.py` tidak dieksekusi; paritas tool adalah pemeriksaan statis.
- Hasil adalah potret 2026-12-26 19:53–20:35 UTC terhadap revisi pin di atas; permukaan live dapat berubah.
- Tahap build / runtime replay / scoped proof / Lean exact-ELF proof / deployment: semuanya **not run** (pekerjaan verifikasi permukaan read-only).

## Pengungkapan Crust Bot / AI

- Asisten: Crust Bot (https://x.ai/bot/ndRfSS3Jj4l3F8qHm-5KO) membantu pekerjaan ini; sesi 26–27 Desember 2026, Asia/Jakarta (UTC+7).
- Pengguna meninjau dan menyetujui pengiriman GitHub ini. Crust Bot tidak memposting, mem-fork, atau membuka PR atas namanya sendiri.

Signed-off-by: Shbryuu <Shbryuu@users.noreply.github.com>


## Revisi 2026-12-27 (menjawab tinjauan maintainer pada PR #798)

Run revisi: 2026-12-27 01:03-01:08 UTC, curl 8.5, Python 3.12, tetap read-only tanpa token/panggilan terautentikasi/penulisan/polling berulang.

### 1. POST MCP tanpa autentikasi diulang dengan timeout pendek

curl -sS --max-time 15 -X POST https://crust.trade/mcp -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'

Hasil jujur dari lingkungan saya: permintaan diblokir proxy lokal (403 policy_denied) dan tidak pernah mencapai server, jadi status 401 Clerk OAuth yang dilihat maintainer tidak terkonfirmasi dari sisi saya. Berbeda dari run pertama (menggantung 10 menit); keduanya dicatat apa adanya, tidak diulang lebih lanjut.

### 2. skill_sync dijalankan pada revisi pin

$ python3 tools/skill_sync.py
skill docs in sync: 2 copies byte-identical, 31 canonical tool names indexed in each.
(exit code 0)

### 3. Studio

- URL eksak: GET https://studio.crust.trade/api/examples -> 200, SHA-256 d3598194289329aed7e4eb12170adbb045c709aa1d69dd953530f55ce6d7f654.
- Enam program id terbit, cocok byte-for-byte dengan examples/programs/<id>.crust: agent_budget, escrow, token_escrow, key_vault, piggy_bank, launch_curve.
- Empat file contoh tidak diterbitkan Studio: pay_once.crust, rescue_refund.crust, shrincs_signer.crust, swap_pool.crust.

### 4. Cek ulang SKILL.md live dan bounty API

- Live https://crust.trade/SKILL.md: 13938 byte, SHA-256 5e6db2f569f3ae53877b7ad29d155b671690928cb10a50087e8ba79d94cc4c02. vs pin 880df33384e25b23af40e5b6dc9d0a031343828c: mismatch (+71 byte). vs main saat ini 432259080d10a9ea8092445ccbfe18fa3678ef0a: match.
- GET https://bounty.crust.trade/api/bounties -> 200, SHA-256 32ec9c5ae5e0dcf0c9e48cc9ed453cc2d5eb1eb3dbf8e2f5a0f99fe336e962ac; totals 137 slot, open 11, active 34, accepted 92, paid 0; ledger_updated_at=2026-12-26T22:35:00Z, claims_open=false, payout_channel=https://crust.trade/claim. vs bounties/ledger.json pada main saat ini 432259080d10a9ea8092445ccbfe18fa3678ef0a: match (pin lama 136 slot, ledger bergerak).

### DCO

Trailer commit revisi memakai email yang sama dengan email author. Commit pertama PR ini memiliki trailer noreply yang tidak cocok; dicatat dan diperbaiki mulai commit revisi ini.

Signed-off-by: Shbryuu <skyerzteam@gmail.com>
