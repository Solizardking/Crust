# Program Crust pertamamu

> Cara masuk tercepat sekarang adalah [panduan lima menit](../FIVE-MINUTES.md), tempat kamu menulis aturannya sendiri. Halaman ini membahas counter bentuk tetap yang lebih lama.

Mulailah dengan counter sederhana, bukan kontrak keuangan. Panduan ini untuk evaluasi lokal pertamamu, secara offline. Panduan ini tidak pernah membutuhkan wallet, URL RPC, dana sungguhan, atau deployment.

## 1. Pemeriksaan sumber: tanpa dependensi tambahan

Dari sebuah checkout, dengan Python 3.10 atau yang lebih baru:

    ./crust check chains/demos/usdc_checkout.crust

Ini memeriksa sumbernya, bukan byte hasil kompilasi dan bukan bukti matematis. Contoh tersebut hanya sebuah model.

## 2. Bangun program native kecil

Buka [counter.crust](../../native/examples/counter.crust). Seluruh fungsinya menaikkan sebuah bilangan bulat tak bertanda.

    ./crust compile native/examples/counter.crust --target sbpf-counter --out /tmp/crust-first-counter.so

Target ini hanya menerima satu fungsi ini. Untuk menulis account, instruksi, dan aturanmu sendiri, gunakan [`crust program`](../write-a-program.md).

## 3. Periksa apa yang dilakukan binary-nya

Jika dependensi replay dan solver sudah terpasang, ikuti [Verify an artifact](../verify-artifact.md), termasuk ABI yang tepat dan spesifikasi yang dinyatakan:

    ./crust verify-artifact /tmp/crust-first-counter.so --abi counter --spec counter.crust --require-proved --out /tmp/crust-first-counter.json

Baca receipt-nya, termasuk digest ELF, cakupan yang tepat, dan vonisnya. Jika pemeriksanya tidak dapat menetapkan hasilnya, berhentilah pada unknown. Model bytecode yang didukung dan terbukti secara lokal tidak menetapkan keamanan deployment atau kebenaran compiler.

## 4. Berikutnya: model checking, klien hasil generate, dan pengukuran

- [Quickstart bahasa Inggris sederhana](../../GETTING_STARTED.md): Lean, pemeriksaan artefak, klien.
- [Datang dari chain lain](../COMING-FROM.md): panduan migrasi.
- [Conformance Hub](../../conformance/README.md): contoh dan bukti independen.
- [Interoperabilitas framework](../anchor-idl.md): alat ABI yang sudah ada.

Untuk rute browser, [Crust Studio](https://studio.crust.trade) adalah antarmuka developer-preview yang terpisah. Uji contohnya dan pastikan bukti yang ditampilkan cocok dengan runtime saat ini. Jangan menganggap receipt yang terekam sebagai bukti baru.

## Umpan balik pemakaian pertama

Catat platform, revisi Crust yang dipatok, waktu sampai pemeriksaan pertama yang berhasil, build, dan verifikasi secara terpisah, serta penghambat pertama. Bagikan hanya error atau receipt publiknya; hapus kredensial apa pun, path yang berisi data pribadi, file wallet, atau sumber privat. Hasilnya tidak dikumpulkan secara otomatis.

Tujuannya adalah lima menit sampai pemeriksaan sumber pertama dengan prasyarat yang sudah terpasang, bukan jaminan yang terukur. Jalur build dan verifikasi lengkap memiliki kebutuhan toolchain tambahan. Lihat [peta jalan adopsi](../DEVELOPER-ADOPTION.md).

Bahasa dan alatnya open source di bawah [Apache 2.0](../../LICENSING.md).
