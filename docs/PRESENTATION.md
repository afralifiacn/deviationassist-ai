# DeviationAssist AI — Presentasi

Materi pendamping presentasi DeviationAssist AI. Presentasi mengikuti satu investigasi dari awal sampai akhir, dengan setiap anggota tim membawakan fitur yang dikembangkannya.

Kasus yang digunakan adalah **Deviation #1, "Tablet coating pan inlet temperature excursion"** (Paracetamol 500mg, Batch B-204), salah satu contoh deviasi bawaan aplikasi.

> **Tentang output AI pada screenshot:** ringkasan, faktor kontributor, pertanyaan, dan saran CAPA yang terlihat di bawah ini adalah contoh ilustratif. Saat aplikasi dijalankan dengan API key Gemini, AI menghasilkan output sendiri untuk setiap deviasi.

## Daftar Isi

| No. | Bagian | Pembicara |
|---|---|---|
| 1 | [Pendahuluan & Dashboard](#1-pendahuluan--dashboard) | Eka |
| 2 | [Step 1 — Record: Deviation Management](#2-step-1--record-deviation-management) | Natasya |
| 3 | [Step 2 — Investigate: AI Investigation](#3-step-2--investigate-ai-investigation) | Marun |
| 4 | [Step 3 — Root Cause: 5 Whys Analysis](#4-step-3--root-cause-5-whys-analysis) | Afra |
| 5 | [Step 4 — CAPA Generator](#5-step-4--capa-generator) | Nashwa |
| 6 | [Step 5 — Report Management & Penutup](#6-step-5--report-management--penutup) | Keiko |

---

## 1. Pendahuluan & Dashboard

*Dibawakan oleh Eka*

### Latar Belakang

Setiap deviasi dalam produksi farmasi harus didokumentasikan, diinvestigasi, dicari akar masalahnya, dan ditindaklanjuti dengan rencana CAPA. Proses ini membutuhkan waktu dan pemahaman metode investigasi yang baik, terutama bagi yang baru mempelajarinya.

**DeviationAssist AI** adalah aplikasi web yang memandu proses tersebut secara bertahap. Sebuah Large Language Model (LLM) membantu merangkum insiden dan memberikan saran, sementara keputusan tetap berada di tangan pengguna.

### Dashboard

Halaman Home menjelaskan alur kerja lima langkah dan menampilkan setiap deviasi beserta progresnya. Dari sini pengguna bisa memulai investigasi baru atau melanjutkan yang sudah ada.

**Deon**, maskot aplikasi, menyapa di bagian atas Home. Klik Deon untuk membuatnya melambai lagi.

Sidebar tampil sama di setiap halaman, berisi tautan ke **Home**, **All Deviations**, dan **Reports**, serta kartu **Active Investigation** yang menunjukkan deviasi yang sedang dikerjakan.

![Home page](screenshots/01_home.png)

---

## 2. Step 1 — Record: Deviation Management

*Dibawakan oleh Natasya*

### Tujuan & Alur Kerja

DeviationAssist AI dirancang untuk mahasiswa farmasi yang mempelajari quality assurance dan personel QA yang membutuhkan alat bantu investigasi terstruktur. Aplikasi ini membantu pengguna untuk:

- Mencatat dan mengelola deviasi.
- Merangkum insiden dan mengidentifikasi faktor kontributor.
- Menelusuri akar masalah dengan metode 5 Whys.
- Menyusun saran tindakan korektif dan preventif.
- Menyimpan dan mengekspor laporan investigasi.

Seluruh proses mengikuti lima langkah: **1 Record → 2 Investigate → 3 Root Cause → 4 CAPA → 5 Report**. Penanda langkah ini muncul di setiap halaman dan bisa diklik untuk berpindah langkah.

### Deviation Records

**Deviation Records** menampilkan semua deviasi, yang bisa dicari dan difilter berdasarkan status. Untuk memulai, pilih sebuah deviasi lalu klik **Select for Investigation Workflow**.

![Deviation records list](screenshots/02_deviation_records.png)

### Create & Edit Deviation

**Create Deviation** mencatat insiden baru: judul, tanggal, kategori, severity, status, area/peralatan, produk/batch, deskripsi, dan tindakan segera yang telah diambil. **Edit Deviation** memperbarui catatan yang sudah ada.

![Create deviation form](screenshots/03_create_deviation.png)

---

## 3. Step 2 — Investigate: AI Investigation

*Dibawakan oleh Marun*

### Teknologi

| Komponen | Teknologi |
|---|---|
| Bahasa & framework web | Python, Streamlit |
| Database | SQLite |
| Pengolahan data | Pandas |
| AI | Google Gemini API |
| Ekspor PDF | fpdf2 |

Semua fitur AI menggunakan satu layanan AI bersama, sehingga cara aplikasi berkomunikasi dengan LLM konsisten di setiap langkah.

### Investigasi dengan Bantuan AI

Dengan deviasi yang sudah dipilih, AI dapat menyusun tiga hal:

- **Incident Summary:** ringkasan faktual singkat beserta fakta-fakta kunci dari catatan deviasi.
- **Potential Contributing Factors:** hipotesis yang dikelompokkan per kategori (Equipment, Human, Process, …). Setiap hipotesis mencantumkan bagian catatan yang mendasarinya.
- **Investigation Questions:** pertanyaan untuk mengumpulkan bukti, masing-masing dengan alasan singkat.

Deon menemani di atas tombol-tombol AI. Ia menampilkan animasi berpikir saat AI bekerja, lalu mengingatkan pengguna untuk mereview hasilnya.

Saran AI dipisahkan dari bagian **Human Review**. Di sana investigator menyalin saran ke draft, mengeditnya, mengonfirmasi bahwa isinya sudah dicek terhadap fakta, lalu menyimpan temuan yang telah direview.

![AI investigation page](screenshots/04_ai_investigation.png)

---

## 4. Step 3 — Root Cause: 5 Whys Analysis

*Dibawakan oleh Afra*

### Metode 5 Whys

Faktor kontributor belum tentu merupakan akar masalah. Untuk menemukannya, investigator memulai dari problem statement lalu terus bertanya "kenapa" sampai menemukan penyebab yang dapat ditindaklanjuti. Analisis tidak harus tepat lima langkah; investigator boleh berhenti lebih awal.

### Analisis di Aplikasi

Setiap "Why" berisi pertanyaan, jawaban, dan bukti pendukung (opsional). Setelah sebuah jawaban diisi, investigator dapat meminta AI **menyarankan pertanyaan lanjutan** untuk Why berikutnya, lalu klik **Use as Why N** untuk memakainya. AI membantu bertanya, sedangkan jawabannya tetap berasal dari investigator.

Jika temuan dari AI Investigation sudah direview, temuan tersebut ditampilkan sebagai referensi.

### Proposed Root Cause

**Proposed root cause** ditulis oleh investigator, bukan oleh AI. Root cause ini tetap berstatus hipotesis awal sampai diverifikasi oleh QA. Sebelum menyimpan, investigator mengonfirmasi bahwa analisis telah dicek terhadap fakta, dan hasil yang tersimpan berlabel **Preliminary — Pending QA Review**.

![Root cause analysis page](screenshots/05_root_cause.png)

### AI yang Bertanggung Jawab

Prinsip yang sama diterapkan di seluruh aplikasi:

- Setiap output AI adalah saran awal, bukan temuan yang terkonfirmasi.
- AI hanya menggunakan informasi yang diberikan dan menyampaikan bila informasi tersebut belum cukup.
- Setiap saran harus direview pengguna sebelum disimpan.

AI membantu proses berpikir, sementara keputusan tetap berada di tangan manusia (*human-in-the-loop*).

---

## 5. Step 4 — CAPA Generator

*Dibawakan oleh Nashwa*

### Saran CAPA

AI menggunakan data deviasi, temuan investigasi yang telah direview, dan hasil root cause analysis untuk menyarankan:

- **Corrective actions:** tindakan untuk menangani masalah yang terjadi.
- **Preventive actions:** tindakan untuk mencegah masalah terulang.

Setiap tindakan memiliki target yang menjelaskan apa yang ditanganinya.

### Review & Simpan

Investigator menyalin saran ke draft yang dapat diedit. Di sana tindakan dapat diubah, ditambah, atau dihapus, dan catatan reviewer QA dapat ditambahkan. Setelah review dikonfirmasi dan disimpan, CAPA berlabel **Preliminary — Pending QA Review**.

![CAPA generator page](screenshots/06_capa.png)

### Pengembangan Aplikasi

Aplikasi dikembangkan oleh enam anggota tim, masing-masing bertanggung jawab atas satu fitur. Setiap fitur dikembangkan secara terpisah lalu digabungkan melalui GitHub, dengan pengujian untuk memastikan setiap fitur tetap berjalan bersama fitur lainnya.

---

## 6. Step 5 — Report Management & Penutup

*Dibawakan oleh Keiko*

### Create / Save Report

Langkah terakhir menggabungkan seluruh hasil menjadi satu laporan investigasi awal. **Create / Save Report** menyusun draft dari deviasi yang dipilih dan temuan yang tersimpan di langkah-langkah sebelumnya. Draft terdiri dari enam bagian: Deviation Details, Incident Summary, Potential Contributing Factors, 5 Whys Root Cause Analysis, Corrective Actions, dan Preventive Actions.

Setiap bagian menunjukkan sumber kontennya dan memiliki checkbox **I have reviewed this section**. **Save Report** menyimpan laporan dengan status **Draft - Preliminary**.

![Create / Save Report tab](screenshots/07_report_create.png)

### Saved Reports & Ekspor PDF

**Saved Reports** menampilkan setiap laporan yang tersimpan beserta jumlah bagian yang telah direview. Pilih laporan untuk membaca isinya, atau klik **Download Report as PDF**.

![Saved Reports tab](screenshots/08_report_saved.png)

PDF yang diekspor memuat bagian-bagian yang sama beserta status reviewnya. Setiap halaman mencantumkan keterangan "Preliminary Decision-Support Output Only / Not Approved / Not Confirmed". Halaman pertama:

<img src="screenshots/10_report_pdf.png" alt="Halaman pertama laporan PDF" width="600">

### Dashboard Setelah Investigasi

Setelah sebuah deviasi dikerjakan, Home menampilkan kartu **Continue where you left off**, progres setiap deviasi, dan **Deviation Overview**: jumlah total serta grafik berdasarkan status dan kategori.

![Home dashboard with progress and charts](screenshots/09_home_dashboard.png)

### Keterbatasan & Pengembangan ke Depan

DeviationAssist AI adalah prototipe edukatif untuk mendukung pengambilan keputusan. Aplikasi ini tidak menggantikan personel QA yang kompeten, prosedur investigasi resmi, maupun Quality Management System yang tervalidasi, dan tidak menyetujui investigasi atau CAPA secara otomatis.

Pengembangan selanjutnya dapat mencakup:

- Login dan peran pengguna (operator, investigator, reviewer QA) beserta alur persetujuan.
- Audit trail untuk setiap perubahan data.
- Metode root cause analysis tambahan, seperti diagram Fishbone (Ishikawa).

### Kesimpulan

DeviationAssist AI memandu investigasi deviasi secara terstruktur, dari pencatatan hingga laporan. AI berperan sebagai asisten yang memberikan saran, sementara pengguna tetap menjadi pengambil keputusan.
