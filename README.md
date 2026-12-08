# AI untuk Sistem Instrumentasi

Kumpulan dokumen hasil kerja untuk proyek **"AI untuk Sistem Instrumentasi"**: tinjauan pustaka metode kecerdasan buatan untuk diagnosis mesin, dan penerapannya pada pemantauan vibrasi bearing motor kompresor Ingersoll-Rand SSR M200-LV/M250-LV.

Penulis: Lucky Andoyo

## Isi

| No | Dokumen | Tanggal | Ringkasan |
| --- | --- | --- | --- |
| 01 | [Tinjauan Pustaka: Kecerdasan Buatan untuk Sistem Instrumentasi](docs/01%20Tinjauan%20Pustaka%20Kecerdasan%20Buatan%20untuk%20Sistem%20Instrumentasi.docx) | 25 Nov 2026 | Landasan teori (fuzzy, JST, ANFIS, deep learning, pengolahan sinyal), konteks energi Indonesia, kajian 19 penelitian 2021–2026, celah penelitian, dan arah final project |
| 02 | [FMECA & Maintenance Plan Vibrasi Bearing Motor Kompresor IR SSR M200-LV/M250-LV](docs/02%20FMECA%20dan%20Maintenance%20Plan%20Vibrasi%20Bearing%20M200-LV%20M250-LV.docx) | 1 Des 2026 | FMECA 11 mode kegagalan bearing (RPN sebelum/sesudah) dan rencana perawatan berbasis kondisi dengan vibrasi |
| 03 | [Manual Book Spreadsheet FMECA & Maintenance Plan Vibrasi Bearing M200-LV](docs/03%20Manual%20Book%20Spreadsheet%20FMECA%20Vibrasi%20Bearing%20M200-LV.docx) | 1 Des 2026 | Panduan pemakaian workbook FMECA: pengisian awal, log pengukuran mingguan, status alarm, dan review 6 bulanan |
| 04 | [Panduan Diagnosis Vibrasi Bearing Motor – Kompresor IR SSR M250](docs/04%20Panduan%20Diagnosis%20Vibrasi%20Bearing%20Motor%20Kompresor%20IR%20SSR%20M250.docx) | 26 Nov 2026 | Frekuensi cacat bearing, titik ukur dan setting alat, batas ISO 20816-3, signature per tahap kerusakan, akar penyebab, dan tindakan |

## Struktur

```
AI-Sistem-Instrumentasi/
├── README.md
└── docs/
    ├── 01 Tinjauan Pustaka Kecerdasan Buatan untuk Sistem Instrumentasi.docx
    ├── 02 FMECA dan Maintenance Plan Vibrasi Bearing M200-LV M250-LV.docx
    ├── 03 Manual Book Spreadsheet FMECA Vibrasi Bearing M200-LV.docx
    └── 04 Panduan Diagnosis Vibrasi Bearing Motor Kompresor IR SSR M250.docx
```

## Catatan

- Versi terbaru tiap dokumen tetap ada di Claude Docs; file di repo ini adalah salinan per 8 Desember 2026.
- Referensi (artikel jurnal, buku teks, dan manual kompresor) tidak disertakan di repo ini karena hak ciptanya milik penerbit.
- Nilai yang ditandai "asumsi" di dokumen 02–04 (daya motor, rpm, tipe bearing) perlu dicek terhadap nameplate motor sebelum dipakai.
