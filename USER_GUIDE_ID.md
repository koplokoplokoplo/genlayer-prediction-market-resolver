# Panduan Pemula — Cara Pakai PredictionMarket

> Untuk orang awam, tanpa perlu bisa coding. Semua uang di sini adalah
> **GEN testnet (uang mainan)** di jaringan **Studionet** — bukan uang
> beneran, jadi aman buat coba-coba.

## ⚠️ Keamanan dompet — baca dulu

**Gunakan dompet testnet / burner saja. JANGAN PERNAH pakai dompet
utama (main wallet) untuk percobaan.**

- Buat **dompet baru** (misal akun MetaMask baru) yang khusus dipakai
  untuk testnet, atau pakai dompet burner khusus.
- **Jangan pernah connect dompet yang menyimpan aset aslimu** ke Studio,
  faucet testnet, atau kontrak percobaan apa pun.
- **Jangan pernah memasukkan seed phrase atau private key dompet utama**
  ke setup testnet, dan jangan pernah menempel seed phrase / private key
  di mana pun.
- GEN testnet gratis dari faucet dan tidak ada nilainya — kalau ada situs
  yang memintamu membayar uang beneran atau connect dompet mainnet untuk
  ini, berhenti: itu bukan bagian dari panduan ini.

![Cara kerja pasar prediksi dalam 5 langkah](docs/cara-kerja.webp)

## Sekilas: ini apa sih?

Bayangkan kamu bikin taruhan "iya atau tidak" bareng teman-teman, tapi
wasitnya bukan orang — melainkan AI yang membaca berita di internet.
Contoh: *"Apakah Argentina menang lawan Prancis di final Piala Dunia
2022?"*

Kamu cukup tahu 3 hal: **pertanyaannya apa, sumber jawabannya di mana,
dan kapan hasilnya ditentukan**. Sisanya — membaca web, menilai jawaban,
membagi uang — diurus kontraknya.

---

## Yang kamu butuhkan

- Browser (Chrome / Brave / Firefox) di laptop atau HP.
- Dompet kripto, misal **MetaMask** (ekstensi browser). Kalau belum punya,
  install dari [metamask.io](https://metamask.io) dan buat dompet baru.
  **Simpan frasa pemulihanmu di tempat aman dan jangan dibagikan ke
  siapa pun.**
- GEN testnet — gratis, dari faucet (langkah 1 di bawah).

---

## Langkah 1 — Buka GenLayer Studio dan isi GEN

1. Buka **https://studio.genlayer.com**.
2. Klik **Connect Wallet**, pilih MetaMask, lalu setujui (Approve) saat
   MetaMask menanyakan jaringan baru. Studio akan menambahkan jaringan
   **Studionet** ke MetaMask secara otomatis.
3. Minta GEN gratis: klik tombol **💧 faucet** di Studio (di pemilih akun),
   atau buka **https://testnet-faucet.genlayer.foundation/** dan tempel
   alamat dompetmu (yang diawali `0x...`).
4. Tunggu sebentar sampai saldo GEN muncul. Satu transaksi di sini
   biayanya sekitar **0,1 GEN**.

---

## Langkah 2 — Buat pasarmu (deploy kontrak)

Satu kontrak = satu pasar (satu pertanyaan). Untuk membuat pasar baru:

1. Di Studio, klik **New Contract** (atau **+**).
2. Buka file `contracts/prediction_market.py` dari repo ini, salin seluruh
   isinya, lalu tempel ke editor Studio.
   (Alternatif: kalau Studio menyediakan tombol upload, unggah file `.py`
   itu langsung — jangan deploy lewat transaksi dompet biasa, itu ditolak.)
3. Klik **▶ Run and Debug**, lalu **Deploy**.
4. Studio akan meminta 3 isian utama (ini yang menentukan pasarmu):

   | Isian | Diisi apa | Contoh |
   |---|---|---|
   | `question` | Pertanyaan iya/tidak, yang jawabannya ada di internet | `Did Argentina beat France in the 2022 FIFA World Cup final?` |
   | `resolution_urls` | 2–8 link web yang bisa menjawab pertanyaan itu, dipisah koma | `https://en.wikipedia.org/wiki/2022_FIFA_World_Cup_final,https://www.bbc.com/sport/football/63967472` |
   | `resolution_time` | Waktu kapan pasar boleh ditentukan, dalam angka Unix | `1765152000` |

   Dua isian lain boleh dibiarkan apa adanya: `abstain_threshold_milli`
   `600` (batas keyakinan) dan `tolerance_milli` `250`.
5. Konfirmasi transaksi di MetaMask. Tunggu sampai statusnya
   **FINALIZED / SUCCESS**.
6. **Salin dan simpan alamat kontraknya** (diawali `0x...`). Inilah alamat
   pasarmu — bagikan ke teman-teman yang mau ikut taruhan.

> **Cara mendapat angka `resolution_time`:** buka
> [epochconverter.com](https://www.epochconverter.com), masukkan tanggal
> dan jam penentuan (misal sehari setelah pertandingan selesai), salin
> angka Unix-nya. Angka itu harus di masa depan saat kamu deploy.

### Tips memilih pertanyaan dan sumber

- **Pertanyaan harus bisa dijawab YA atau TIDAK**, dan jawabannya sudah
  pasti ada di internet setelah `resolution_time`.
- **Pakai 2 sumber atau lebih yang berbeda** (misal Wikipedia + BBC),
  jangan dua halaman dari situs yang sama.
- **Jangan pakai pertanyaan yang jawabannya masih bisa berubah** setelah
  waktu penentuan (misal "apakah harga naik minggu ini?" — pakai tanggal
  yang jelas).
- **Jangan pakai sumber yang butuh login** atau yang isinya sering
  berubah-ubah.

---

## Langkah 3 — Orang-orang bertaruh

Siapa pun yang punya alamat kontrak bisa ikut:

1. Di Studio, buka kontrakmu, cari fungsi **`bet`**.
2. Isi pilihannya: `"YES"` atau `"NO"`.
3. Isi jumlah GEN yang dipertaruhkan di kolom **value** (nilai yang
   dikirim bersama transaksi), misal `0.001` GEN.
4. Konfirmasi di MetaMask.

Uang semua petaruh masuk ke satu "kolam" bersama. Kamu bisa bertaruh
berkali-kali, dan boleh bertaruh di kedua sisi (tapi itu tidak
menguntungkanmu — kamu cuma membagi uangmu sendiri).

Cek kondisi pasar kapan saja dengan fungsi **`status()`** — di sana
terlihat pertanyaan, total kolam YES/NO, dan apakah pasar sudah selesai.

---

## Langkah 4 — Tentukan hasilnya (settle)

Setelah `resolution_time` lewat, **siapa pun** boleh menentukan hasil:

1. Di Studio, panggil fungsi **`settle()`** (tidak perlu mengirim GEN).
2. Tunggu sekitar 1–2 menit. Di balik layar, para validator GenLayer
   masing-masing membuka link sumbermu, membaca isinya, lalu mereka
   harus sepakat soal jawabannya — dan seberapa yakin mereka.
3. Hasilnya salah satu dari tiga ini:

   | Hasil | Artinya |
   |---|---|
   | `YES` | Sumber-sumber sepakat: jawabannya ya |
   | `NO` | Sumber-sumber sepakat: jawabannya tidak |
   | `REFUND` | Jawabannya tidak jelas — kontrak menolak menebak |

**Kapan REFUND terjadi?** Kalau sumbernya bertentangan, ada sumber yang
mati, keyakinan validator di bawah batas (600/1000), atau ternyata tidak
ada yang bertaruh di sisi yang menang. Kalau REFUND, **semua orang dapat
taruhannya balik utuh** — tidak ada yang menang, tidak ada yang kalah.

Di `status()` kamu juga bisa melihat `confidence_milli` (seberapa yakin
validator, 0–1000) dan `dissensus_milli` (seberapa besar mereka tidak
sepakat). Makin kecil dissensus, makin bulat hasilnya.

---

## Langkah 5 — Ambil uangnya (redeem)

Setelah pasar selesai:

1. Panggil fungsi **`redeem()`** dari dompet yang sama dengan yang dipakai
   bertaruh.
2. Kalau kamu menang, kamu dapat bagian dari **seluruh kolam**, sebanding
   dengan taruhanmu. Contoh: kolam total 0,002 GEN, kamu taruhan YES
   0,001 GEN dan hasilnya YES — kamu dapat 0,002 GEN (taruhanmu kembali
   + kemenangan 0,001 GEN).
3. Kalau hasilnya REFUND, kamu dapat taruhanmu balik persis.
4. Uang tidak dikirim otomatis — **kamu harus memanggil `redeem()`**
   sendiri. Selama belum diambil, uangmu tercatat aman di kontrak dan
   bisa dicek lewat `status()`.

---

## Contoh lengkap yang sudah pernah jalan

Pasar yang sudah diuji di Studionet:

- **Pertanyaan:** "Did Argentina beat France in the 2022 FIFA World Cup
  final?"
- **Sumber:** Wikipedia + BBC
- **Taruhan:** YES 0,001 GEN dan NO 0,001 GEN
- **Hasil:** **YES, keyakinan 970/1000** — petaruh YES mengambil seluruh
  kolam 0,002 GEN.
- **Alamat kontrak:** `0x59154228D557280C8DB144c61c9C7dF5c8e8e740`
  ([lihat di explorer](https://explorer-studio.genlayer.com/address/0x59154228D557280C8DB144c61c9C7dF5c8e8e740))

Kamu bisa membuka alamat itu di explorer untuk melihat seperti apa pasar
yang sudah selesai.

---

## Pertanyaan yang sering ditanyakan

**Apakah ini uang beneran?**
Tidak. Studionet adalah testnet — GEN di sini gratis dari faucet dan
tidak ada nilainya. Cocok buat belajar dan coba-coba.

**Siapa yang memutuskan hasilnya?**
Bukan pembuat pasar, bukan satu orang, dan bukan satu AI saja. Beberapa
validator independen membaca sumber yang sama dan harus sepakat. Kalau
mereka tidak sepakat, hasilnya REFUND — bukan tebak-tebakan.

**Bisakah pembuat pasar curang dan mengambil uangnya?**
Tidak. Uang hanya keluar lewat `redeem()` oleh masing-masing petaruh,
sesuai hasil yang sudah disepakati validator. Pembuat pasar tidak punya
tombol "ambil semua".

**Kenapa settle butuh 1–2 menit?**
Karena validator harus benar-benar membuka dan membaca halaman web,
lalu mencapai kesepakatan. Ini bukan sekali klik instan seperti
transfer biasa.

**Apa yang terjadi kalau sumbernya sudah dihapus saat settle?**
Sumber yang mati justru menurunkan keyakinan validator. Kalau
keyakinannya jatuh di bawah batas, hasilnya REFUND dan semua dapat
uangnya balik.

**Bisakah saya bertaruh setelah pasar ditentukan?**
Tidak. Setelah `settle()` berhasil, pasar terkunci.

**Apakah saya harus deploy sendiri?**
Hanya kalau kamu mau membuat pasar dengan pertanyaanmu sendiri. Kalau
hanya mau ikut bertaruh di pasar yang sudah ada, cukup minta alamat
kontraknya, lalu panggil `bet()` dari Studio.

---

## Kalau ada masalah

| Masalah | Coba ini |
|---|---|
| MetaMask tidak mau connect ke Studio | Matikan sementara ekstensi dompet lain yang bentrok |
| Saldo GEN 0 setelah minta faucet | Tunggu 1–2 menit, lalu refresh Studio |
| Deploy gagal `FeesDistributionMissing` | Deploy lewat Studio (Run and Debug → Deploy), jangan lewat transaksi dompet biasa |
| Deploy gagal `invalid_contract runner malformed` | Pastikan file `.py` disalin utuh persis dari repo, tanpa baris komentar tambahan di atas `from genlayer import *` |
| `settle()` gagal sebelum waktunya | Tunggu sampai lewat `resolution_time` |
| `redeem()` menghasilkan 0 | Cek `status()` — mungkin kamu kalah taruhan, atau pasar belum di-settle |

Masih bingung? Buka [README.md](README.md) untuk penjelasan teknis, atau
ajukan Issue di repo ini.
