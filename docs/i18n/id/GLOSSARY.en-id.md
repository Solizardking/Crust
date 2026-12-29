# Glosarium dwibahasa / Bilingual glossary (en → id)

English–Indonesian working glossary for Crust wallet, chain, bounty, and
security documentation (IMP-GP-03, #1133). One preferred Indonesian rendering
per term; use it consistently (see [`STYLE-GUIDE.id.md`](STYLE-GUIDE.id.md)).
Definitions are short translator notes, not legal or financial advice.

Conventions: **bold** = preferred rendering. Terms in the do-not-translate
list at the end stay in English. Indonesian uses decimal comma and thousand
dots (`0,25 SOL`, `1.000`), unlike English.

## 1. Wallet / Dompet

| English | Bahasa Indonesia | Catatan / Note |
| --- | --- | --- |
| wallet | **dompet** | Dompet kripto; jangan "walet" |
| address | **alamat** | Alamat dompet / alamat penerima |
| receiving address | **alamat penerima** | Alamat untuk menerima dana |
| balance | **saldo** | Jumlah dana yang tersedia |
| available balance | **saldo tersedia** | Saldo yang bisa dipakai |
| send | **kirim** | Tombol: "Kirim" |
| receive | **terima** | Tombol: "Terima" |
| recipient | **penerima** | Pihak yang menerima dana |
| sender | **pengirim** | Pihak yang mengirim dana |
| amount | **jumlah** | Jumlah yang dikirim/diterima |
| fee | **biaya** | Biaya transaksi/jaringan |
| network fee | **biaya jaringan** | Biaya yang dibayar ke jaringan |
| transaction | **transaksi** | |
| transaction history | **riwayat transaksi** | |
| activity | **aktivitas** | Layar riwayat |
| pending | **menunggu** | Status belum selesai |
| confirmed | **terkonfirmasi** | Sudah masuk blok |
| failed | **gagal** | Transaksi gagal |
| QR code | **kode QR** | |
| copy address | **salin alamat** | |
| paste | **tempel** | |
| settings | **pengaturan** | |
| home | **beranda** | Layar utama |
| account | **akun** | Bukan "akaun" (itu bahasa Melayu Malaysia) |
| backup | **cadangan** | Kata kerja: "cadangkan" |
| restore | **pulihkan** | Memulihkan dompet dari frasa pemulihan |
| create wallet | **buat dompet** | |
| import wallet | **impor dompet** | |

## 2. Chain / Rantai blok

| English | Bahasa Indonesia | Catatan / Note |
| --- | --- | --- |
| blockchain | **rantai blok** | "Blockchain" juga diterima; pilih satu, konsisten |
| block | **blok** | |
| slot | **slot** | Istilah Solana; jangan diterjemahkan |
| epoch | **epoch** | Istilah Solana; jangan diterjemahkan |
| validator | **validator** | |
| node | **simpul** | "Node" juga umum; glosarium ini memilih "simpul" di teks, "node" di konteks teknis |
| mainnet | **mainnet** | Jangan diterjemahkan |
| testnet / devnet | **testnet / devnet** | Jangan diterjemahkan |
| program (Solana) | **program** | Setara smart contract di Solana |
| smart contract | **kontrak pintar** | |
| instruction | **instruksi** | Satuan panggilan ke program |
| account (on-chain) | **akun** | Akun on-chain Solana |
| lamport | **lamport** | Satuan terkecil SOL; jangan diterjemahkan |
| token | **token** | |
| mint | **mint** | Kata benda: alamat mint; kata kerja: "mencetak" |
| supply | **pasokan** | Total pasokan token |
| holder | **pemegang** | Pemegang token |
| transfer | **transfer** | Kata kerja juga "transfer"; hindari "pindah dana" untuk transfer token |
| signature (transaction) | **tanda tangan transaksi** | Pengenal transaksi di Solana |
| blockhash | **blockhash** | Jangan diterjemahkan |
| rent | **sewa** | Rent-exempt: "bebas sewa" |
| rent-exempt | **bebas sewa** | Akun dengan saldo minimum agar tidak dihapus |
| proof | **bukti** | Bukti formal di konteks Crust |
| receipt | **tanda terima / receipt** | Di Crust, "receipt" adalah artefak bukti; pertahankan "receipt" dengan penjelasan pertama kali |
| checker | **pemeriksa** | Independent checker: "pemeriksa independen" |
| compiler | **kompiler** | |
| deploy | **deploy** | Kata kerja teknis; "terapkan" untuk konteks umum |
| upgrade authority | **otoritas upgrade** | Pihak yang bisa mengubah program |

## 3. Bounty / Program hadiah

| English | Bahasa Indonesia | Catatan / Note |
| --- | --- | --- |
| bounty | **bounty** | Pertahankan; jelaskan sebagai "program hadiah" saat pertama disebut |
| slot (bounty) | **slot** | Satu unit pekerjaan bounty |
| activation | **aktivasi** | Maintainer mengaktifkan slot untuk kontributor |
| request activation | **minta aktivasi** | |
| queue | **antrean** | Kata kerja: "mengantre" |
| withdraw (request) | **tarik** | Menarik permintaan/antrean |
| contributor | **kontributor** | |
| maintainer | **maintainer** | Pertahankan; "pengelola" untuk konteks umum |
| accepted | **diterima** | Pekerjaan diterima maintainer |
| merged | **tergabung / merged** | PR merged: "PR sudah merged" umum dipakai |
| payout | **pembayaran hadiah** | "Payout" juga diterima di teks bounty |
| claim | **klaim** | Mengklaim hadiah lewat portal resmi |
| claim portal | **portal klaim** | |
| deadline | **tenggat** | "Deadline" juga umum; glosarium memilih "tenggat" |
| escrow | **escrow** | Dana titipan pihak ketiga; jangan diterjemahkan bebas |
| reward | **hadiah** | |
| equivalent | **setara** | "0,25 SOL equivalent" → "setara 0,25 SOL" |
| one active slot | **satu slot aktif** | Aturan satu pekerjaan aktif per kontributor |
| review | **tinjauan** | Kata kerja: "meninjau"; "review" diterima di konteks PR |
| pull request | **pull request (PR)** | Jangan diterjemahkan |
| issue | **issue** | Jangan diterjemahkan di konteks GitHub |
| fork | **fork** | Jangan diterjemahkan |
| star | **star** | Memberi star di GitHub |
| signed-off commit | **commit signed-off** | Commit dengan baris `Signed-off-by` (DCO) |
| disclosure | **pengungkapan** | AI disclosure: "pengungkapan penggunaan AI" |
| limitations | **keterbatasan** | Bagian batasan scope pekerjaan |
| reproducible | **dapat direproduksi** | Bukti yang bisa diulang persis |
| pinned reference | **referensi terpaku** | Referensi ke revisi/commit persis |
| synthetic | **sintetis** | Data contoh buatan, bukan data nyata |
| offline | **luring** | "Offline" juga diterima; pilih satu per dokumen |

## 4. Security / Keamanan

| English | Bahasa Indonesia | Catatan / Note |
| --- | --- | --- |
| private key | **kunci privat** | Jangan pernah dibagikan |
| public key | **kunci publik** | |
| seed phrase | **frasa seed** | Juga "frasa pemulihan" (recovery phrase) |
| recovery phrase | **frasa pemulihan** | |
| password | **kata sandi** | |
| sign (a transaction) | **tanda tangani** | Menandatangani transaksi |
| signer | **penanda tangan** | |
| signature (cryptographic) | **tanda tangan** | |
| verify | **verifikasi** | |
| verification | **verifikasi** | |
| two-factor authentication | **autentikasi dua faktor (2FA)** | |
| phishing | **phishing** | Jangan diterjemahkan; jelaskan bila perlu |
| scam | **penipuan** | |
| deposit | **deposit** | Setoran; waspadai "deposit untuk unlock" = tanda penipuan |
| unlock fee | **biaya unlock** | Hampir selalu penipuan di konteks bounty |
| never share | **jangan pernah bagikan** | Untuk frasa seed/kunci privat |
| official | **resmi** | Situs/portal resmi |
| warning | **peringatan** | |
| risk | **risiko** | |
| audit | **audit** | |
| unaudited | **belum diaudit** | |
| vulnerability | **kerentanan** | |
| exploit | **eksploitasi** | Kata benda juga "exploit" di konteks teknis |
| permission | **izin** | |
| approve | **setujui** | Menyetujui transaksi/izin token |
| revoke | **cabut** | Mencabut izin/approval |
| allowance / approval | **izin token (approval)** | Izin belanja token untuk pihak lain |

## 5. Do not translate / Jangan diterjemahkan

Keep exactly as written, including capitalization:

`Crust`, `Solana`, `SOL`, `USDC`, `sBPF`, `lamport`, `mainnet`, `devnet`,
`testnet`, `slot` (Solana), `epoch`, `blockhash`, `mint` (address),
`GitHub`, `pull request`, `issue`, `fork`, `star`, `commit`,
`Signed-off-by`, `DCO`, `Apache 2.0`, file names and paths
(`docs/i18n/`, `BOUNTIES.md`), code, commands, placeholders (`{amount}`),
and URLs.

## 6. False friends / Kata yang sering keliru

| English | Salah | Benar | Alasan |
| --- | --- | --- | --- |
| account | akaun | **akun** | "Akaun" adalah bahasa Melayu Malaysia |
| file | fail | **berkas / file** | "Fail" berarti gagal dalam bahasa Indonesia |
| browser | pelayar | **peramban / browser** | "Pelayar" berarti server/nelayan |
| actually | aktual | **sebenarnya** | "Aktual" berarti terkini |
| eventually | akhirnya (selalu) | **pada akhirnya / nanti** | Tergantung konteks waktu |
| sensitive | sensitif (untuk data) | **sensitif** boleh, **rahasia** untuk data pribadi | Pilih sesuai konteks |
| claim (bounty) | klaim asuransi | **klaim hadiah** | Tambahkan objeknya agar jelas |
| receipt (Crust) | struk | **receipt** | Artefak bukti, bukan struk belanja |
