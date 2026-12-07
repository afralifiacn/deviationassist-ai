Kursor kustom DeviationAssist AI
Isi paket ini diekstrak ke root project (folder yang berisi app.py).
Langkah terakhir: tambahkan  `from services.cursor import inject_cursor`
dan panggil  `inject_cursor()`  di tempat assets/styles.css dimuat.
Hotspot bisa diubah di assets/cursors/cursors.json (format: nama: [x, y]).
