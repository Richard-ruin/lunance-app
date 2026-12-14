"""Balanced Indonesian Financial NLU Dataset Builder for fine-tuning indobenchmark/indobert-base-p1."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from .taxonomy import CATEGORY_LABELS, INTENT_LABELS


class IndonesianFinancialDatasetBuilder:
    """
    Generates high-diversity, balanced Indonesian financial datasets with:
    - Casual slang, formal Indonesian, student & young professional contexts
    - Diverse currency formats (25rb, 25k, Rp 25.000, 1.5jt, sejuta, goceng)
    - Hard negative disambiguation (query vs record, manage_goal vs create_goal, advice vs expense)
    - Template-grouped train/val split to prevent memorization leakage
    """

    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)
        self.prefixes = [
            "", "", "", "",
            "luna ", "min ", "eh ", "btw ", "hari ini ", "tadi ", "barusan ",
            "kemarin ", "alhamdulillah ", "waduh ", "guys ", "tolong ", "bisa ",
        ]
        self.suffixes = [
            "", "", "", "",
            " dong", " ya", " nih", " sih", " kak", " luna", " hari ini", " kemarin", "!",
        ]
        self.small_amounts = [
            "5rb", "10rb", "12k", "15 ribu", "18rb", "20k", "25rb", "28 ribu",
            "30k", "35rb", "40 ribu", "45k", "50rb", "65rb", "75k", "80 ribu",
            "Rp 15.000", "Rp 25.000", "Rp 35.000", "Rp 50.000", "Rp 75.000",
            "15000", "25000", "45000", "goceng", "ceban", "goban",
        ]
        self.medium_amounts = [
            "100rb", "150rb", "200k", "250 ribu", "300rb", "350k", "400 ribu",
            "500rb", "600k", "750 ribu", "800rb", "850k", "900 ribu",
            "Rp 150.000", "Rp 250.000", "Rp 500.000", "Rp 850.000", "cepek",
        ]
        self.large_amounts = [
            "1 juta", "1.2jt", "1,5 juta", "2 juta", "2.5jt", "3 juta", "3.5jt",
            "4 juta", "5 juta", "7.5 juta", "10 juta", "12jt", "15 juta", "20 juta",
            "Rp 1.500.000", "Rp 2.000.000", "Rp 3.500.000", "Rp 5.000.000", "sejuta",
        ]
        self.durations = [
            "3 bulan", "6 bulan", "8 bulan", "10 bulan", "1 tahun", "2 tahun",
            "akhir tahun", "Desember 2027", "dalam 5 bulan", "dalam 12 bulan",
        ]

    def _pick_amount(self, tier: str = "any") -> str:
        if tier == "small":
            return self.rng.choice(self.small_amounts)
        if tier == "medium":
            return self.rng.choice(self.medium_amounts)
        if tier == "large":
            return self.rng.choice(self.large_amounts)
        return self.rng.choice(self.small_amounts + self.medium_amounts + self.large_amounts)

    def _decorate(self, text: str, allow_question: bool = False) -> str:
        p = self.rng.choice(self.prefixes)
        s = self.rng.choice(self.suffixes)
        out = f"{p}{text}{s}".strip()
        if allow_question and self.rng.random() < 0.45 and not out.endswith("?"):
            out = out.rstrip("!") + "?"
        # Light case variation
        r = self.rng.random()
        if r < 0.15:
            out = out.capitalize()
        elif r < 0.25:
            out = out.lower()
        return " ".join(out.split())

    def _intent_templates(self) -> Dict[str, List[str]]:
        return {
            "record_income": [
                "dapat uang saku {large} dari ortu",
                "dapet kiriman dari mama {large}",
                "bokap baru transfer {large} buat bulanan",
                "nyokap kirim uang bulanan {large}",
                "gaji bulan ini cair {large}",
                "terima gaji part time {medium}",
                "dapat bayaran freelance desain {medium}",
                "project coding cair {large}",
                "honor ngajar les privat masuk {medium}",
                "beasiswa semester ini cair {large}",
                "uang beasiswa KIP masuk {large}",
                "dapat bonus kerja {medium}",
                "jualan online hari ini untung {medium}",
                "omzet jualan snack minggu ini {medium}",
                "dapat cashback belanja {small}",
                "dapat hadiah lomba {medium}",
                "pemasukan tambahan {medium} dari bantu teman",
                "catat pemasukan {large} gaji magang",
                "masuk transferan {medium} dari klien",
                "terima refund tiket sebesar {medium}",
            ],
            "record_expense": [
                "bayar kos bulan ini {medium}",
                "bayar sewa kontrakan {large}",
                "beli token listrik kos {medium}",
                "makan siang warteg {small}",
                "beli nasi padang sama es teh {small}",
                "belanja sembako beras telur {medium}",
                "isi bensin motor {small}",
                "naik gojek ke kampus {small}",
                "ongkos KRL dan angkot {small}",
                "bayar parkir kampus {small}",
                "beli buku kuliah dan print tugas {medium}",
                "bayar UKT semester ini {large}",
                "beli kuota internet bulanan {medium}",
                "isi pulsa dan paket data {small}",
                "beli obat flu di apotek {small}",
                "beli sabun sampo dan kebutuhan mandi {small}",
                "jajan kopi kenangan {small}",
                "beli boba dan martabak {small}",
                "pesen gofood ayam geprek {small}",
                "nonton bioskop sama teman {medium}",
                "nongkrong di cafe habis {small}",
                "langganan spotify dan netflix {small}",
                "beli kaos dan sepatu baru {medium}",
                "checkout shopee skincare {medium}",
                "nabung ke rekening dana darurat {medium}",
                "top up reksadana bibit {medium}",
                "beli saham bluechip {large}",
                "catat pengeluaran {small} buat makan malam",
                "abis {small} buat jajan bakso",
                "keluar uang {medium} buat servis motor",
            ],
            "create_goal": [
                "mau nabung buat beli laptop {large}",
                "pengen nabung buat beli HP baru {large} dalam {dur}",
                "buat target tabungan motor {large} selama {dur}",
                "rencana nabung {large} untuk dana darurat",
                "ingin punya target tabungan liburan Bali {large}",
                "set goal beli iPad {large} target {dur}",
                "tambah target tabungan nikah {large}",
                "mau mulai nabung buat rakit PC {large} dalam {dur}",
                "bikin target tabungan kamera {large}",
                "pengen kumpulin uang {large} buat beli sepeda dalam {dur}",
                "target baru beli sepatu lari {medium} bulan depan",
                "aku mau nabung buat wisuda {large}",
                "bantu bikin target tabungan modal usaha {large}",
                "planning beli tablet {large} dalam {dur}",
                "tambahkan goal tabungan konser {large}",
            ],
            "query_balance": [
                "saldo saya sekarang berapa",
                "total tabungan saya berapa sekarang",
                "sisa uang saya tinggal berapa",
                "cek saldo keuangan saya",
                "berapa uang yang saya punya saat ini",
                "total kekayaan bersih saya berapa",
                "tabungan real saya sekarang berapa ya",
                "sisa saldo bulan ini berapa",
                "uang saya masih sisa berapa",
                "lihat saldo terkini",
                "info saldo dan tabungan saya",
                "saldo bersih setelah pengeluaran berapa",
                "total uang di catatan lunance berapa",
                "cek total tabungan sekarang",
            ],
            "query_spending": [
                "total pengeluaran saya bulan ini berapa",
                "berapa uang yang sudah keluar minggu ini",
                "lihat riwayat transaksi saya bulan ini",
                "daftar pengeluaran terbesar saya apa saja",
                "berapa total belanja makan bulan ini",
                "kemarin saya habis berapa ya",
                "total pemasukan saya bulan ini berapa",
                "rincian pengeluaran kategori jajan",
                "tampilkan semua transaksi minggu ini",
                "bulan ini saya paling boros di kategori apa",
                "rekap pemasukan dan pengeluaran bulan lalu",
                "cek history transaksi terakhir",
                "berapa kali saya jajan kopi bulan ini",
                "total bayar kos dan makan bulan ini berapa",
            ],
            "query_budget": [
                "bagaimana performa budget 50 30 20 saya",
                "status budget bulan ini gimana",
                "sisa budget wants saya masih berapa",
                "apakah budget needs saya sudah over",
                "cek alokasi anggaran 50 30 20",
                "budget jajan bulan ini masih aman gak",
                "berapa persen budget kebutuhan yang sudah terpakai",
                "tampilkan ringkasan budget bulanan saya",
                "sisa jatah pengeluaran keinginan bulan ini",
                "evaluasi budget 50 30 20 saya bulan ini",
                "apakah saya overbudget di kategori wants",
                "cek batas pengeluaran bulan ini",
            ],
            "query_health": [
                "kesehatan keuangan saya gimana",
                "skor kesehatan finansial saya berapa",
                "analisis kondisi keuangan saya bulan ini",
                "prediksi pengeluaran saya bulan depan gimana",
                "apakah keuangan saya sehat atau boros",
                "cek financial health score saya",
                "forecast cashflow bulan depan seperti apa",
                "analisa pola pengeluaran saya",
                "apakah ada pengeluaran anomali bulan ini",
                "ringkasan performa finansial saya",
                "estimasi sisa uang di akhir bulan berapa",
                "prediksi pemasukan dan pengeluaran 30 hari ke depan",
            ],
            "manage_goal": [
                "lihat daftar target tabungan saya",
                "tampilkan semua goal tabungan saya",
                "progress tabungan laptop saya sampai mana",
                "ubah target laptop jadi {large}",
                "edit nominal target HP menjadi {large}",
                "ganti deadline target motor jadi {dur}",
                "hapus target tabungan kamera",
                "batalkan goal beli sepeda",
                "delete target liburan saya",
                "target saya kurang berapa lagi",
                "cek kemajuan semua target tabungan",
                "update target dana darurat jadi {large}",
                "list semua target saya sekarang",
                "berapa persen progress target tabungan saya",
            ],
            "financial_advice": [
                "kasih tips hemat buat mahasiswa kos",
                "bagaimana cara mengatur uang saku biar gak habis duluan",
                "saran supaya pengeluaran jajan gak boros",
                "apakah saya mampu beli laptop {large} sekarang",
                "kalau saya mau beli HP {large} kira kira sanggup gak",
                "bagaimana cara mulai investasi reksadana dengan modal kecil",
                "tips menabung cepat untuk dana darurat",
                "saran keuangan buat saya berdasarkan data bulan ini",
                "gimana cara menerapkan metode 50 30 20 yang benar",
                "mending nabung dulu atau bayar kebutuhan dulu",
                "kasih rekomendasi penghematan untuk pengeluaran saya",
                "bisa gak saya beli motor {large} dalam {dur}",
                "strategi biar bisa nabung 20 persen tiap bulan",
                "apa yang harus saya perbaiki dari keuangan saya",
            ],
            "chitchat": [
                "halo luna",
                "hai selamat pagi",
                "selamat malam luna",
                "terima kasih banyak ya",
                "makasih infonya",
                "oke siap",
                "kamu bisa bantu apa saja",
                "siapa nama kamu",
                "apa itu aplikasi lunance",
                "gimana cara pakai chatbot ini",
                "bantuan",
                "help",
                "mantap keren banget",
                "lagi sibuk gak",
                "cuaca hari ini panas banget ya",
                "selamat siang",
                "bye sampai jumpa",
                "iya benar",
                "batal aja deh",
            ],
        }

    def _category_templates(self) -> Dict[str, List[str]]:
        return {
            "Uang Saku/Kiriman Ortu": [
                "dapat uang saku {large} dari ortu",
                "kiriman bulanan dari mama {large}",
                "ayah transfer uang jajan {medium}",
                "dapet uang dari bokap {large}",
                "nyokap kasih uang saku {medium}",
                "transfer dari orang tua {large}",
                "uang bulanan dari keluarga masuk {large}",
            ],
            "Gaji/Part-time": [
                "gaji bulan ini cair {large}",
                "terima gaji magang {large}",
                "upah kerja part time barista {medium}",
                "bayaran jaga toko mingguan {medium}",
                "gaji asisten praktikum {medium}",
                "dapat gaji kerja shift {medium}",
                "terima honor karyawan part time {medium}",
            ],
            "Freelance/Project": [
                "dapat bayaran freelance desain logo {medium}",
                "project website klien cair {large}",
                "fee ngajar les privat matematika {medium}",
                "honor edit video youtube {medium}",
                "dapat bayaran freelance coding {large}",
                "income dari proyek terjemahan {medium}",
                "komisi proyek UI UX {large}",
            ],
            "Beasiswa": [
                "beasiswa KIP kuliah cair {large}",
                "dapat dana beasiswa prestasi {large}",
                "bantuan pendidikan semester ini masuk {large}",
                "beasiswa LPDP cair {large}",
                "terima uang saku beasiswa {large}",
                "pencairan beasiswa bank indonesia {large}",
            ],
            "Bisnis/Jualan": [
                "untung jualan online shop {medium}",
                "omzet jualan risol di kampus {medium}",
                "hasil jualan thrift baju {medium}",
                "profit reseller skincare {medium}",
                "pendapatan bisnis katering kecil {large}",
                "jualan kue hari ini dapat {medium}",
            ],
            "Hadiah/Bonus": [
                "dapat bonus kinerja {medium}",
                "menang lomba esai dapat hadiah {medium}",
                "dapat THR lebaran {large}",
                "cashback gopay masuk {small}",
                "dapat refund tiket pesawat {medium}",
                "dikasih angpao hadiah ulang tahun {medium}",
            ],
            "Kos/Tempat Tinggal": [
                "bayar kos bulan ini {medium}",
                "bayar sewa kontrakan {large}",
                "beli token listrik kamar kos {medium}",
                "bayar tagihan air PDAM dan sampah {small}",
                "bayar laundry kiloan bulanan {small}",
                "iuran keamanan dan kebersihan kos {small}",
                "sewa kamar indekos {medium}",
            ],
            "Makanan Pokok": [
                "makan siang di warteg {small}",
                "beli nasi padang buat makan malam {small}",
                "belanja beras telur dan minyak goreng {medium}",
                "beli sayur tahu tempe di pasar {small}",
                "beli bahan masak ayam dan bumbu dapur {medium}",
                "sarapan nasi uduk dan gorengan {small}",
                "beli air galon aqua untuk kos {small}",
            ],
            "Transportasi Wajib": [
                "isi bensin pertalite motor {small}",
                "naik gojek ke kampus {small}",
                "top up kartu KRL commuter line {small}",
                "ongkos bus transjakarta dan angkot {small}",
                "bayar parkir motor kampus {small}",
                "servis ganti oli motor harian {medium}",
                "naik grab berangkat kerja {small}",
            ],
            "Pendidikan": [
                "bayar UKT semester ini {large}",
                "beli buku referensi kuliah {medium}",
                "fotokopi dan print makalah tugas {small}",
                "beli alat tulis pulpen dan binder {small}",
                "bayar biaya praktikum laboratorium {medium}",
                "daftar kursus online sertifikasi {medium}",
                "bayar jilid skripsi di percetakan {medium}",
            ],
            "Internet & Komunikasi": [
                "beli paket data kuota bulanan {medium}",
                "isi pulsa telkomsel {small}",
                "bayar tagihan wifi indihome {medium}",
                "beli kuota internet buat kuliah online {small}",
                "perpanjang paket internet XL {medium}",
                "iuran patungan wifi kos {small}",
            ],
            "Kesehatan & Kebersihan": [
                "beli obat paracetamol di apotek {small}",
                "periksa ke dokter klinik {medium}",
                "bayar iuran BPJS kesehatan {small}",
                "beli sabun mandi sampo dan pasta gigi {small}",
                "beli detergen cuci baju dan pewangi {small}",
                "beli vitamin C dan masker {small}",
                "beli tisu dan pembersih lantai kamar {small}",
            ],
            "Jajan & Kopi": [
                "beli es kopi susu kenangan {small}",
                "jajan boba chatime {small}",
                "beli martabak manis malam ini {small}",
                "pesan gofood ayam geprek dan es teh {small}",
                "jajan bakso dan cilok sore {small}",
                "beli snack keripik dan cokelat di indomaret {small}",
                "order grabfood seblak pedas {small}",
            ],
            "Hiburan & Sosial": [
                "nonton film di bioskop XXI {medium}",
                "nongkrong sama teman di cafe {small}",
                "bayar langganan netflix dan spotify {small}",
                "top up diamond game mobile legends {small}",
                "beli tiket konser musik {medium}",
                "main futsal dan badminton bareng teman {small}",
                "patungan kado ulang tahun teman {small}",
            ],
            "Pakaian & Gaya": [
                "beli kaos dan celana jeans baru {medium}",
                "checkout sepatu sneakers di shopee {medium}",
                "beli jaket hoodie untuk kuliah {medium}",
                "beli skincare sunscreen dan facial wash {medium}",
                "potong rambut di barbershop {small}",
                "beli tas ransel dan dompet baru {medium}",
                "belanja baju batik buat acara {medium}",
            ],
            "Target Tabungan Barang": [
                "mau nabung buat beli laptop {large}",
                "target tabungan beli HP iphone {large}",
                "pengen nabung buat beli motor {large}",
                "rencana beli tablet ipad {large}",
                "nabung buat rakit PC gaming {large}",
                "goal tabungan beli kamera mirrorless {large}",
                "mau kumpulin uang buat beli smartwatch {large}",
            ],
            "Tabungan & Dana Darurat": [
                "setor tabungan rutin bulanan {medium}",
                "sisihkan uang ke dana darurat {medium}",
                "transfer ke rekening tabungan khusus {large}",
                "nabung ke deposito bank digital {large}",
                "simpan uang cadangan darurat {medium}",
                "alokasi tabungan 20 persen bulan ini {medium}",
            ],
            "Investasi": [
                "top up reksadana pasar uang di bibit {medium}",
                "beli saham BBCA di stockbit {large}",
                "investasi emas digital pegadaian {medium}",
                "beli obligasi negara SBN ritel {large}",
                "nabung rutin reksadana saham {medium}",
                "beli ETF dan instrumen investasi jangka panjang {large}",
            ],
        }

    def _fill(self, template: str) -> str:
        text = template
        if "{small}" in text:
            text = text.replace("{small}", self._pick_amount("small"))
        if "{medium}" in text:
            text = text.replace("{medium}", self._pick_amount("medium"))
        if "{large}" in text:
            text = text.replace("{large}", self._pick_amount("large"))
        if "{dur}" in text:
            text = text.replace("{dur}", self.rng.choice(self.durations))
        return text

    def build_intent_dataset(self, samples_per_class: int = 320, val_ratio: float = 0.2) -> Tuple[List[Dict], List[Dict]]:
        templates_by_label = self._intent_templates()
        train_rows: List[Dict] = []
        val_rows: List[Dict] = []

        for label in INTENT_LABELS:
            templates = list(templates_by_label[label])
            self.rng.shuffle(templates)
            val_tpl_count = max(2, int(len(templates) * val_ratio))
            val_tpls = templates[:val_tpl_count]
            train_tpls = templates[val_tpl_count:]

            n_val = max(30, int(samples_per_class * val_ratio))
            n_train = samples_per_class - n_val
            allow_q = label in ("query_balance", "query_spending", "query_budget", "query_health", "financial_advice")

            seen_train = set()
            for _ in range(n_train * 3):
                if len(seen_train) >= n_train:
                    break
                txt = self._decorate(self._fill(self.rng.choice(train_tpls)), allow_question=allow_q)
                if txt not in seen_train:
                    seen_train.add(txt)
                    train_rows.append({"text": txt, "label": label, "label_id": INTENT_LABELS.index(label)})

            seen_val = set()
            for _ in range(n_val * 3):
                if len(seen_val) >= n_val:
                    break
                txt = self._decorate(self._fill(self.rng.choice(val_tpls)), allow_question=allow_q)
                if txt not in seen_val and txt not in seen_train:
                    seen_val.add(txt)
                    val_rows.append({"text": txt, "label": label, "label_id": INTENT_LABELS.index(label)})

        self.rng.shuffle(train_rows)
        self.rng.shuffle(val_rows)
        return train_rows, val_rows

    def build_category_dataset(self, samples_per_class: int = 160, val_ratio: float = 0.2) -> Tuple[List[Dict], List[Dict]]:
        templates_by_label = self._category_templates()
        train_rows: List[Dict] = []
        val_rows: List[Dict] = []

        for label in CATEGORY_LABELS:
            templates = list(templates_by_label[label])
            self.rng.shuffle(templates)
            val_tpl_count = max(1, int(len(templates) * val_ratio))
            val_tpls = templates[:val_tpl_count]
            train_tpls = templates[val_tpl_count:]

            n_val = max(20, int(samples_per_class * val_ratio))
            n_train = samples_per_class - n_val

            seen_train = set()
            for _ in range(n_train * 4):
                if len(seen_train) >= n_train:
                    break
                txt = self._decorate(self._fill(self.rng.choice(train_tpls)), allow_question=False)
                if txt not in seen_train:
                    seen_train.add(txt)
                    train_rows.append({"text": txt, "label": label, "label_id": CATEGORY_LABELS.index(label)})

            seen_val = set()
            for _ in range(n_val * 4):
                if len(seen_val) >= n_val:
                    break
                txt = self._decorate(self._fill(self.rng.choice(val_tpls)), allow_question=False)
                if txt not in seen_val and txt not in seen_train:
                    seen_val.add(txt)
                    val_rows.append({"text": txt, "label": label, "label_id": CATEGORY_LABELS.index(label)})

        self.rng.shuffle(train_rows)
        self.rng.shuffle(val_rows)
        return train_rows, val_rows

    def save_datasets(self, output_dir: Path, intent_per_class: int = 320, category_per_class: int = 160) -> Dict[str, int]:
        output_dir.mkdir(parents=True, exist_ok=True)
        intent_train, intent_val = self.build_intent_dataset(samples_per_class=intent_per_class)
        cat_train, cat_val = self.build_category_dataset(samples_per_class=category_per_class)

        def _dump(path: Path, rows: List[Dict]) -> None:
            with path.open("w", encoding="utf-8") as f:
                for row in rows:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")

        _dump(output_dir / "intent_train.jsonl", intent_train)
        _dump(output_dir / "intent_val.jsonl", intent_val)
        _dump(output_dir / "category_train.jsonl", cat_train)
        _dump(output_dir / "category_val.jsonl", cat_val)

        return {
            "intent_train": len(intent_train),
            "intent_val": len(intent_val),
            "category_train": len(cat_train),
            "category_val": len(cat_val),
        }
