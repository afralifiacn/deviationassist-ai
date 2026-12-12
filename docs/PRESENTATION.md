# Panduan Presentasi: DeviationAssist AI

Panduan untuk presentasi UAS AI Farmasi. Berisi pembagian pembicara, alur demo, poin pembahasan per fitur, dan screenshot cadangan kalau demo live bermasalah.

> Screenshot diambil dari [`docs/WALKTHROUGH.md`](WALKTHROUGH.md). **Output AI di screenshot adalah contoh ilustratif**, bukan hasil live dari LLM. Saat demo live, AI akan menghasilkan teks sendiri.

## Daftar Isi

1. [Ringkasan Pembagian](#ringkasan-pembagian)
2. [Persiapan Sebelum Presentasi](#persiapan-sebelum-presentasi)
3. [Eka: Pembukaan & Dashboard](#1-eka-pembukaan--latar-belakang--dashboard)
4. [Natasya: Alur Kerja & Deviation Management](#2-natasya-tujuan--alur-kerja--deviation-management)
5. [Marun: Arsitektur & AI Investigation](#3-marun-teknologi--arsitektur--ai-investigation)
6. [Afra: AI Bertanggung Jawab & Root Cause Analysis](#4-afra-ai-yang-bertanggung-jawab--root-cause-analysis)
7. [Nashwa: Proses Pengembangan & CAPA Generator](#5-nashwa-proses-pengembangan--capa-generator)
8. [Keiko: Report Management & Penutup](#6-keiko-report-management--penutup)
9. [Antisipasi Pertanyaan](#antisipasi-pertanyaan)

---

## Ringkasan Pembagian

Presentasi mengikuti alur aplikasi: **Dashboard → Record → Investigate → Root Cause → CAPA → Report**. Setiap orang membawakan fitur yang dikerjakannya (sesuai [`TASK_DISTRIBUTION.md`](TASK_DISTRIBUTION.md)) ditambah satu bagian non-fitur.

| Urutan | Nama | Bagian non-fitur | Fitur yang didemokan | Durasi |
|---|---|---|---|---|
| 1 | **Eka** | Pembukaan & Latar Belakang | Dashboard (Home) & Navigasi | ±3 menit |
| 2 | **Natasya** | Tujuan, Target Pengguna & Alur Kerja | Deviation Management | ±3 menit |
| 3 | **Marun** | Teknologi & Arsitektur Sistem | AI Investigation | ±3 menit |
| 4 | **Afra** | Prinsip AI yang Bertanggung Jawab | Root Cause Analysis (5 Whys) | ±3 menit |
| 5 | **Nashwa** | Proses Pengembangan Tim | CAPA Generator | ±3 menit |
| 6 | **Keiko** | Keterbatasan, Pengembangan ke Depan & Kesimpulan | Report Management + Dashboard akhir | ±3 menit |

**Total:** ±18 menit, lalu tanya jawab.

**Kasus demo:** gunakan satu kasus dari awal sampai akhir, yaitu **Deviation #1, "Tablet coating pan inlet temperature excursion"** (Paracetamol 500mg, Batch B-204), atau kasus baru yang dibuat Natasya. Pembicara berikutnya melanjutkan kasus yang sama.

---

## Persiapan Sebelum Presentasi

- [ ] Jalankan aplikasi (`streamlit run app.py`) dan pastikan `.env` berisi API key Gemini yang valid.
- [ ] Coba satu kali seluruh alur dengan kasus demo untuk memastikan API berjalan.
- [ ] Siapkan teks jawaban (Why 1–3, catatan review, dll.) untuk di-paste, supaya tidak perlu mengetik lama saat demo.
- [ ] Buka file ini di tab lain sebagai cadangan screenshot kalau API lambat atau error.
- [ ] Nyalakan suara laptop untuk suara maskot Deon (opsional).
- [ ] Sepakati siapa yang memegang laptop. Disarankan satu operator tetap, sementara pembicara memberi aba-aba.

---

## 1. Eka: Pembukaan & Latar Belakang + Dashboard

### Pembukaan & Latar Belakang
- Perkenalan tim dan nama aplikasi: **DeviationAssist AI**.
- **Masalah:** investigasi deviasi di industri farmasi membutuhkan dokumentasi terstruktur, analisis akar masalah (RCA), dan rencana CAPA. Prosesnya memakan waktu, terutama bagi yang belum terbiasa dengan metode investigasi.
- **Solusi:** aplikasi web yang memandu proses investigasi secara bertahap, dengan bantuan AI (LLM) yang memberikan saran untuk direview pengguna.

### Demo: Dashboard (Home) & Navigasi
- Halaman Home menjelaskan alur kerja 5 langkah dan menampilkan daftar deviasi beserta progresnya.
- Sidebar sama di setiap halaman: **Home**, **All Deviations**, **Reports**, dan kartu **Active Investigation**.
- Perkenalkan maskot **Deon**, yang menyapa di Home (klik untuk melambai lagi) dan menemani pengguna di langkah-langkah AI.

![Home page](screenshots/01_home.png)

**Transisi:** "Selanjutnya, Natasya akan menjelaskan tujuan aplikasi dan bagaimana sebuah deviasi dicatat."

---

## 2. Natasya: Tujuan & Alur Kerja + Deviation Management

### Tujuan, Target Pengguna & Alur Kerja
- **Tujuan** (lihat [`PRD.md`](PRD.md) §3): platform terstruktur untuk mencatat deviasi, membantu merangkum insiden, memandu 5 Whys, menyarankan CAPA, dan menyimpan serta mengekspor laporan.
- **Target pengguna:** mahasiswa farmasi yang belajar QA, dan personel QA yang membutuhkan alat bantu terstruktur.
- **Alur kerja:** progress pill **1 Record → 2 Investigate → 3 Root Cause → 4 CAPA → 5 Report** muncul di setiap halaman dan bisa diklik untuk berpindah langkah. Ini menjadi "peta" untuk sisa presentasi.

### Demo: Deviation Management
- **Deviation Records:** daftar semua deviasi, bisa dicari dan difilter berdasarkan status.
- Pilih deviasi lalu klik **Select for Investigation Workflow** untuk memulai investigasi.

![Deviation records list](screenshots/02_deviation_records.png)

- **Create Deviation:** isi judul, tanggal, kategori, severity, status, area/peralatan, produk/batch, deskripsi, dan tindakan segera (*immediate action*).
- **Edit Deviation:** memperbarui catatan yang sudah ada.

![Create deviation form](screenshots/03_create_deviation.png)

**Transisi:** "Setelah deviasi tercatat, Marun akan menunjukkan bagaimana AI membantu tahap investigasi awal."

---

## 3. Marun: Teknologi & Arsitektur + AI Investigation

### Teknologi & Arsitektur Sistem

| Komponen | Teknologi |
|---|---|
| Bahasa & framework web | Python, Streamlit |
| Database | SQLite |
| Pengolahan data | Pandas |
| AI | Google Gemini API (`google-genai`) |
| Ekspor PDF | fpdf2 |

- **Shared AI service** (`services/ai_service.py`): satu modul untuk semua komunikasi dengan LLM, yang dipakai ulang oleh AI Investigation, Root Cause Analysis, dan CAPA Generator.
- Tidak ada pelatihan atau *fine-tuning* model. Aplikasi memakai LLM yang sudah ada melalui API.

### Demo: AI Investigation
AI menyusun tiga hal dari catatan deviasi:
- **Incident Summary:** ringkasan faktual dan fakta-fakta kunci.
- **Potential Contributing Factors:** hipotesis yang dikelompokkan per kategori (Equipment, Human, Process, …), masing-masing dengan rujukan ke bagian catatan yang mendasarinya.
- **Investigation Questions:** pertanyaan untuk mengumpulkan bukti, lengkap dengan alasannya.

Tunjukkan juga:
- Deon bereaksi saat AI bekerja (animasi berpikir) dan mengingatkan pengguna untuk mereview hasil.
- Output AI mentah **dipisahkan** dari bagian **Human Review**. Investigator menyalin saran ke draft, mengeditnya, mengonfirmasi review, lalu menyimpan.

![AI investigation page](screenshots/04_ai_investigation.png)

**Transisi:** "Faktor kontributor belum tentu akar masalahnya. Untuk menemukan root cause, Afra akan menunjukkan analisis 5 Whys."

---

## 4. Afra: AI yang Bertanggung Jawab + Root Cause Analysis

### Script

**Transisi dari Marun (±15 detik)**

> "Terima kasih, Marun. Tadi kita sudah lihat AI membantu merangkum insiden dan memberi faktor-faktor yang *mungkin* berkontribusi. Tapi faktor kontributor belum tentu akar masalahnya. Jadi langkah berikutnya adalah mencari **root cause**-nya, dan di sini kami memakai metode **5 Whys**."

*[Klik ke halaman Root Cause Analysis, Step 3]*

**Penjelasan singkat 5 Whys (±20 detik)**

> "Konsep 5 Whys sederhana: kita mulai dari masalahnya, lalu terus bertanya 'kenapa' sampai ketemu penyebab yang bisa ditindaklanjuti. Namanya 5 Whys, tapi tidak harus tepat lima. Kalau di Why ketiga sudah ketemu penyebab yang bisa diperbaiki, boleh berhenti di situ."

**Demo (±1 menit 30 detik)**

*[Tunjukkan deviasi yang sudah terpilih dan buka expander "Incident Details"]*

> "Deviasi yang sama dari tadi sudah otomatis terpilih, jadi user tidak perlu memilih ulang. Kalau temuan dari AI Investigation sudah direview, temuannya juga muncul di sini sebagai referensi."

*[Tunjukkan Problem Statement, lalu isi Why 1]*

> "Kita mulai dari problem statement. Di Why 1, pertanyaannya: kenapa suhu inlet naik sampai 68 derajat? Misalnya jawabannya: *alarm sudah berbunyi, tapi operator baru menyadarinya setelah 20 menit*. User juga bisa mencatat bukti pendukung, misalnya dari log alarm atau hasil wawancara operator."

*[Klik "Suggest follow-up questions for Why 2 (AI)"]*

> "Nah, di sini AI membantu. Setelah Why 1 dijawab, AI menyarankan beberapa pertanyaan lanjutan untuk Why 2, berdasarkan jawaban tadi dan konteks deviasinya. Kalau ada yang cocok, tinggal klik **'Use as Why 2'**."

*[Klik salah satu saran, lalu isi jawaban Why 2 dan Why 3]*

> "Proses ini diulang sampai rantainya lengkap. Yang perlu diperhatikan: **AI hanya membantu bertanya, jawabannya tetap dari investigator**, karena faktanya ada di lapangan, bukan di AI."

**Prinsip AI yang Bertanggung Jawab (±45 detik)**

*[Scroll ke bagian "Proposed Root Cause (Preliminary)"]*

> "Ini bagian yang paling penting dari desain kami. Root cause **tidak ditulis oleh AI**. Investigator yang menulisnya sendiri berdasarkan rantai Why di atas. Ada tombol untuk menyalin jawaban Why terakhir sebagai titik awal, tapi keputusannya tetap di tangan manusia."

*[Tunjukkan kotak peringatan, lalu checkbox review]*

> "Sistem kami juga tidak pernah menyatakan root cause sebagai temuan yang *terkonfirmasi*. Sebelum menyimpan, user wajib mencentang konfirmasi bahwa analisis ini sudah dicek terhadap fakta dan sifatnya masih preliminary. Setelah disimpan, statusnya **'Preliminary — Pending QA Review'**, artinya masih harus diverifikasi oleh personel QA melalui prosedur resmi."

> "Prinsip ini kami terapkan di seluruh aplikasi: semua output AI hanya saran, AI diminta tidak mengarang fakta di luar input, dan kalau informasinya kurang, AI akan memberi tahu. Konsep ini disebut *human-in-the-loop*: AI membantu, tapi manusia yang memutuskan."

*[Klik Save, lalu tunjukkan ringkasan "Saved Preliminary RCA"]*

**Transisi ke Nashwa (±10 detik)**

> "Setelah kita punya dugaan root cause, pertanyaan berikutnya: tindakan apa yang harus diambil supaya masalah ini diperbaiki dan tidak terulang? Untuk itu, saya serahkan ke Nashwa untuk membahas CAPA Generator."

![Root cause analysis page](screenshots/05_root_cause.png)

### Jawaban siap paste

| Langkah | Jawaban |
|---|---|
| Why 1 | Alarm suhu sudah berbunyi, tetapi operator baru menyadarinya setelah sekitar 20 menit. |
| Why 2 | Alarm hanya berupa indikator lampu tanpa bunyi, di panel yang jauh dari posisi kerja operator. |
| Why 3 | Tata letak panel dan jenis alarm tidak dievaluasi saat kualifikasi alat (IQ/OQ). |

---

## 5. Nashwa: Proses Pengembangan + CAPA Generator

### Demo: CAPA Generator
- AI memakai data deviasi, temuan investigasi yang sudah direview, dan hasil RCA untuk menyarankan:
  - **Corrective actions:** memperbaiki masalah yang sedang terjadi.
  - **Preventive actions:** mencegah masalah terulang.
- Setiap aksi punya target yang menjelaskan apa yang ditangani.
- Investigator menyalin saran ke draft yang bisa diedit (ubah, tambah, atau hapus aksi, serta catatan reviewer QA), mengonfirmasi review, lalu menyimpan.
- CAPA yang tersimpan berlabel **Preliminary — Pending QA Review**, bukan tindakan yang sudah disetujui.

![CAPA generator page](screenshots/06_capa.png)

### Proses Pengembangan Tim
- Setiap anggota mengerjakan satu fitur di branch sendiri (misalnya `feature/root-cause-analysis`), lalu digabung melalui **pull request** di GitHub.
- Kesepakatan bersama: satu sumber data deviasi, satu shared AI service, dan tidak boleh ada API key yang di-commit (lihat [`CONTRIBUTING.md`](../CONTRIBUTING.md)).
- Setiap halaman dan service punya **unit test** di folder `tests/` untuk memastikan perubahan tidak merusak fitur lain.

**Transisi:** "Semua hasil dari langkah 1 sampai 4 kemudian dikumpulkan menjadi satu laporan. Keiko akan menunjukkan Report Management."

---

## 6. Keiko: Report Management + Penutup

### Demo: Report Management
- **Create / Save Report:** draft laporan disusun otomatis dari deviasi dan temuan yang tersimpan, terdiri dari enam bagian: Deviation Details, Incident Summary, Potential Contributing Factors, 5 Whys RCA, Corrective Actions, dan Preventive Actions.
- Setiap bagian menunjukkan sumber kontennya dan punya checkbox **I have reviewed this section**. Bagian yang belum ada datanya ditandai "Not yet available".
- **Save Report** menyimpan laporan ke SQLite dengan status **Draft - Preliminary**.

![Create / Save Report tab](screenshots/07_report_create.png)

- **Saved Reports:** daftar laporan beserta jumlah bagian yang sudah direview. Pilih laporan untuk membaca isinya, lalu klik **Download Report as PDF**.

![Saved Reports tab](screenshots/08_report_saved.png)

- PDF berisi bagian-bagian yang sama beserta status reviewnya. Setiap halaman mencantumkan footer "Preliminary Decision-Support Output Only / Not Approved / Not Confirmed".

<img src="screenshots/10_report_pdf.png" alt="Halaman pertama laporan PDF" width="600">

### Demo: Dashboard setelah investigasi
- Kembali ke Home untuk menunjukkan kartu **Continue where you left off**, progres per deviasi, dan **Deviation Overview** (total serta grafik batang per status dan kategori).
- Catatan: penyimpanan laporan belum menandai langkah 5 sebagai selesai, sehingga Deviation #1 tampil **4 dari 5 langkah**. Kalau ditanya, jelaskan sebagai keterbatasan yang diketahui.

![Home dashboard with progress and charts](screenshots/09_home_dashboard.png)

### Keterbatasan
- Prototipe edukatif dan alat bantu keputusan, **bukan** pengganti QMS tervalidasi, prosedur investigasi resmi, atau personel QA.
- Tidak mengklaim kepatuhan GMP dan tidak menyetujui investigasi atau CAPA secara otomatis.
- Output AI bisa tidak lengkap atau tidak akurat, sehingga selalu harus direview.
- Sebagian hasil (misalnya RCA) masih disimpan di session, belum sepenuhnya di database.
- Belum ada autentikasi pengguna dan kontrol akses.

### Pengembangan ke Depan
- Penyimpanan permanen untuk semua langkah investigasi.
- Login dan peran pengguna (operator, investigator, reviewer QA) beserta alur persetujuan.
- Audit trail untuk setiap perubahan data.
- Metode RCA tambahan, misalnya diagram Fishbone (Ishikawa).

### Kesimpulan & Tanya Jawab
- DeviationAssist AI memandu investigasi deviasi secara terstruktur dari pencatatan sampai laporan, dengan AI sebagai asisten dan manusia sebagai pengambil keputusan.
- Buka sesi tanya jawab.

---

## Antisipasi Pertanyaan

| Pertanyaan | Penjawab | Poin jawaban |
|---|---|---|
| Kenapa AI tidak langsung menentukan root cause? | Afra | Dalam GMP, penetapan root cause adalah keputusan QA yang harus berbasis bukti. AI tidak punya akses ke fakta lapangan dan bisa berhalusinasi, jadi perannya sengaja dibatasi sebagai alat bantu berpikir. |
| Bagaimana mencegah AI mengarang fakta? | Marun | Prompt meminta AI hanya memakai informasi dari input, memberi tanda kalau informasi kurang, dan semua output harus direview manusia sebelum disimpan. |
| Kenapa memakai Gemini dan bukan model sendiri? | Marun | Lingkup proyek tidak mencakup pelatihan model. LLM yang sudah ada cukup untuk tugas merangkum dan menyarankan, dan mudah diakses lewat API. |
| Apakah aplikasi ini bisa dipakai di industri sungguhan? | Keiko | Belum. Ini prototipe edukatif. Untuk industri dibutuhkan validasi sistem komputerisasi, audit trail, kontrol akses, dan integrasi dengan QMS. |
| Apa bedanya corrective dan preventive action? | Nashwa | Corrective memperbaiki masalah yang sudah terjadi, sedangkan preventive mencegahnya terulang. Aplikasi memisahkan keduanya dengan jelas. |
| Bagaimana data antar-fitur terhubung? | Natasya | Deviation Management adalah sumber data deviasi. Fitur lain memakai deviasi yang sama melalui database bersama dan state sesi. |
