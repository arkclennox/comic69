/* comic69 web UI. Plain JavaScript, no build step. Talks to the local comic69 server. */
"use strict";

// ---------------- i18n ----------------
const T = {
  id: {
    "art.onlyGrey": "Belum ada AI gambar yang terhubung, jadi \"Buat dengan AI\" hanya membuat kotak abu-abu contoh untuk uji tata letak. Isi kunci AI gambar di Pengaturan, atau unggah gambar sendiri.",
    "cx.outdated": "OpenCode di komputer ini versi lama dan perlu diganti ke versi baru. Klik Pasang otomatis, data OpenCode-mu tetap aman.",
    "fl.read": "Sudah dibaca {a} dari {b} bagian",
    "err.install": "{tool} gagal dipasang. Biasanya karena internet atau server {tool} sedang bermasalah. Tunggu sebentar lalu tekan Pasang lagi. Detail ada di bawah.",
    "err.ailogin": "Alat AI-nya belum masuk (login). Buka Hubungkan AI, pilih alatnya, lalu tekan Masuk.",
    "err.ailimit": "Kuota paket AI-mu sedang habis. Tunggu sebentar, atau pilih AI lain di Hubungkan AI.",
    "err.aifailed": "Alat AI-nya berhenti dengan error. Coba lagi, atau tes koneksinya di Hubungkan AI. Detail ada di bawah.",
    "nav.make": "Buat & terjemahkan", "nav.manage": "Kelola", "home.open": "Buka",
    "ft.how": "Cara kerjanya", "ft.aboutComic": "Tentang komiknya", "ft.needTitle": "Isi judul komiknya dulu.", "ft.needIdea": "Tulis idenya dulu.",
    "ft.noFiles": "Belum ada file dipilih.", "ft.pickImages": "Pilih gambar", "ft.pickFiles": "Pilih file", "f.title.ph": "Judul komik",
    "ft.new.go": "Buat komik & mulai menulis", "ft.own.go": "Buat komik dari gambar ini",
    "ft.tr.link": "Tempel link chapter", "ft.tr.go": "Terjemahkan", "ft.tr.files": "Terjemahkan file ini", "ft.or": "atau",
    "ft.more": "Lebih banyak link, judul, dan jenis (opsional)", "ft.moreLinks": "Link lain, satu per baris (opsional)",
    "ft.translate.h1": "Tempel link halaman chapter dari situs web, lalu klik Terjemahkan.", "ft.translate.h2": "comic69 mengambil semua gambar komik di halaman itu.",
    "ft.translate.h3": "AI mendeteksi balon percakapan dan menerjemahkan teksnya.", "ft.translate.h4": "Balon dibersihkan dan diisi terjemahan. Periksa hasilnya, lalu unduh atau terbitkan.",
    "ft.ai.h1": "Tulis ide ceritanya, sepanjang atau sependek apa pun.", "ft.ai.h2": "AI menyusun halaman, panel, dan dialog.", "ft.ai.h3": "Periksa dan ubah naskahnya.", "ft.ai.h4": "Lanjut ke gambar: buat dengan AI atau unggah karya Anda.",
    "ft.own.h1": "Pilih gambar karya Anda. Satu gambar menjadi satu panel, urut sesuai nama file.", "ft.own.h2": "Tambahkan balon kata di tiap panel.", "ft.own.h3": "Lihat pratinjau halamannya.", "ft.own.h4": "Unduh atau terbitkan.",
    "ft.new.h1": "Isi judul dan jenis komiknya.", "ft.new.h2": "Tulis naskah: halaman, panel, dan balon kata.", "ft.new.h3": "Isi gambar tiap panel dengan AI atau karya Anda.", "ft.new.h4": "Pratinjau, terjemahkan, lalu terbitkan.",
    "fl.title": "Sedang menerjemahkan komik dari link...", "fl.done": "Selesai! Hasil terjemahan ada di bawah.", "fl.failed": "Terjemahan berhenti",
    "fl.s1": "Mengambil gambar dari halaman", "fl.s2": "Membaca & menerjemahkan balon", "fl.s3": "Memeriksa sisa teks", "fl.s4": "Mengedit gambar dengan terjemahan",
    "lk.fromLink": "Dari link", "lk.fromFile": "Dari file di komputer", "lk.go": "Ambil halaman", "lk.added": "halaman ditambahkan",
    "lk.d": "Tempel link halaman chapter di situs web. comic69 mengambil gambarnya, mendeteksi balon percakapan, lalu menerjemahkan dan mengeditnya otomatis. Bisa juga link gambar, ZIP/CBZ, Google Drive, atau Dropbox.",
    "lk.ph": "https://contoh.com/komik/chapter-1", "lk.need": "Tempel link atau pilih file dulu.", "lk.untitled": "Komik terjemahan",
    "lk.rights": "Terjemahkan hanya komik milik Anda, atau yang pemiliknya mengizinkan.",
    "lk.NOT_FOUND": "Halaman di link itu tidak ditemukan. Periksa lagi linknya (salin langsung dari browser).",
    "lk.NO_LINK": "Tidak ada link. Tempel link yang diawali http:// atau https://.",
    "lk.FOLDER_LINK": "Link folder Google Drive tidak bisa dibaca. Bagikan file ZIP-nya, atau link tiap gambar.",
    "lk.BLOCKED": "Situs itu menolak unduhan dari luar browser. Simpan gambarnya ke komputer, lalu unggah sebagai file.",
    "lk.NO_IMAGES": "Tidak ada halaman komik di link itu. Situsnya mungkin memuat gambar lewat JavaScript. Coba link gambar langsung, atau simpan gambarnya lalu unggah.",
    "lk.NOT_COMIC": "Link itu bukan gambar, ZIP/CBZ, atau halaman web berisi gambar.",
    "ai.ready": "Siap dipakai", "ai.needLogin": "Perlu login", "ai.notConnected": "Belum terhubung", "ai.connect": "Hubungkan", "ai.manage": "Atur",
    "ai.otherWays": "Cara lain: model sendiri atau kunci API", "ai.chosenByYou": "Dipilih oleh Anda.",
    "ai.d.custom": "Ollama, LM Studio, OpenRouter, Groq, DeepSeek, atau server lain yang mendukung format OpenAI.",
    "ai.d.anthropic": "Kunci API Claude dari Anthropic. Bayar per pemakaian.", "ai.d.openai": "Kunci API OpenAI (GPT). Bayar per pemakaian.", "ai.d.gemini": "Kunci API Google Gemini. Ada kuota gratis.",
    "cx.install": "Pasang di komputer ini", "cx.installed": "Sudah terpasang", "cx.install.d": "Klik Pasang otomatis. comic69 akan memasangnya untuk Anda (1–3 menit).",
    "cx.installBtn": "Pasang otomatis", "cx.manual": "Cara manual", "cx.installing": "Sedang memasang, tunggu sebentar...",
    "cx.needNode": "Alat ini butuh Node.js. Unduh dan pasang Node.js (tombol LTS), lalu kembali ke sini dan klik Pasang otomatis.",
    "cx.login": "Masuk ke akun Anda", "cx.login.d": "Klik Buka jendela login. Sebuah jendela Terminal terbuka dan biasanya membuka browser untuk login. Ikuti sampai selesai, lalu kembali ke sini dan klik Periksa lagi.",
    "cx.login.opencode": "Tidak wajib: OpenCode punya model gratis yang langsung bisa dipakai. Login hanya kalau ingin memakai akun lain (Claude, ChatGPT, GitHub Copilot, OpenRouter, dll.).",
    "cx.login.free": "Bisa langsung dipakai dengan model gratis", "cx.loggedIn": "Sudah login", "cx.login.unknown": "Status login belum bisa dipastikan. Kalau ragu, klik Buka jendela login, atau langsung coba Tes koneksi di bawah.",
    "cx.loginBtn": "Buka jendela login", "cx.loginOpened": "Jendela login dibuka. Ikuti petunjuknya, lalu klik Periksa lagi.",
    "cx.key": "Masukkan kunci API", "cx.key.d": "Buat kunci di situs penyedianya, salin, lalu tempel di sini.", "cx.key.get": "Ambil kunci",
    "cx.server": "Alamat server", "cx.model": "Pilih model", "cx.model.d": "Biarkan Bawaan kalau tidak yakin. Pilih dari daftar, atau ketik nama model sendiri.",
    "cx.model.custom": "Pilih model yang tersedia di server Anda, atau ketik namanya.",
    "cx.model.default": "Bawaan (disarankan)", "cx.model.type": "Ketik sendiri...", "cx.model.typePh": "nama model", "cx.model.save": "Simpan model", "cx.model.count": "model tersedia",
    "cx.loadingModels": "Memuat daftar model...", "cx.firstSteps": "Selesaikan langkah di atas dulu, lalu daftar model muncul di sini.",
    "cx.test": "Tes koneksi", "cx.test.d": "Kirim pesan pendek untuk memastikan AI ini benar-benar bisa dipakai.", "cx.testBtn": "Tes sekarang", "cx.testing": "Menunggu jawaban AI...",
    "cx.test.ok": "Berhasil! AI menjawab", "cx.test.odd": "AI menjawab, tapi jawabannya tidak seperti yang diminta", "cx.test.fail": "Belum berhasil terhubung.", "cx.sec": "detik",
    "cx.using": "AI ini sedang dipakai", "cx.useQ": "Pakai AI ini untuk naskah dan terjemahan?", "cx.use.d": "Bisa diganti kapan saja.", "cx.useBtn": "Pakai AI ini",
    "ai.title": "AI untuk teks (naskah, terjemahan, membaca teks di halaman)",
    "ai.default": "AI teks yang dipakai", "ai.plans": "Pakai langganan yang sudah Anda punya",
    "ai.plans.hint": "Tanpa kunci API. comic69 menjalankan alat ini di komputer Anda, jadi pemakaiannya masuk ke paket langganan Anda (Claude Pro/Max, ChatGPT, akun Google, dll.). Pasang alatnya dan login sekali, lalu klik Periksa lagi.",
    "ai.installed": "Terpasang", "ai.missing": "Belum terpasang", "ai.install": "Cara pasang", "ai.recheck": "Periksa lagi",
    "ai.custom": "Model sendiri (Ollama, LM Studio, OpenRouter, dll.)",
    "ai.custom.hint": "Semua server yang mendukung format OpenAI. Pilih contoh di bawah untuk mengisi alamatnya, lalu tulis nama modelnya.",
    "ai.custom.url": "Alamat server", "ai.custom.model": "Nama model", "ai.custom.key": "Kunci (kalau server meminta)",
    "ai.keys": "Atau pakai kunci API", "img.title": "Gambar AI",
    "img.hint": "Langganan di atas hanya untuk teks, tidak bisa membuat gambar di sini. Untuk gambar, pakai kunci API (Gemini, OpenAI, Replicate), Stable Diffusion di komputer sendiri, atau unggah gambar karya Anda. Kunci OpenAI dan Gemini di atas juga dipakai untuk gambar.",
    "img.default": "Sumber gambar yang dipakai", "ai.using": "AI teks: {x}. Bisa diganti di menu Hubungkan AI.",
    "ai.none": "Belum ada AI teks. Pasang Claude Code, Codex, Gemini CLI atau OpenCode, isi kunci API, atau pakai model sendiri.",
    "ai.setup": "Atur AI",
    "nav.menu": "Menu", "nav.comics": "Komik saya", "nav.settings": "Pengaturan", "nav.home": "Beranda", "nav.ai": "Hubungkan AI",
    "home.all": "Lihat semua", "home.newBtn": "Buat komik baru", "home.start": "Mulai dari mana?", "comics.sub": "Semua komik yang tersimpan di komputer ini.",
    "ai.page.sub": "Pilih AI yang dipakai untuk menulis naskah, menerjemahkan, dan membaca teks di halaman komik. Cukup satu.",
    "ai.now.on": "Sedang dipakai", "ai.now.off": "Belum ada AI yang terhubung", "ai.now.offd": "Pilih salah satu di bawah. Yang paling mudah: pakai langganan yang sudah Anda punya.",
    "ai.use": "Pakai ini", "ai.autoPicked": "Dipilih otomatis dari yang tersedia.", "ai.inuse": "Dipakai", "ai.auto": "Pilih otomatis", "ai.saveConn": "Simpan & pakai",
    "ai.d.claude-code": "Pakai paket Claude Pro / Max Anda lewat Claude Code.", "ai.d.codex": "Pakai paket ChatGPT Plus / Pro Anda lewat Codex CLI.",
    "ai.d.gemini-cli": "Pakai akun Google / paket Gemini Anda lewat Gemini CLI.", "ai.d.opencode": "Gratis untuk mulai: ada model gratis tanpa login. Bisa juga memakai akun Claude, ChatGPT, Copilot, dll.",
    "ai.keys.d": "Bayar per pemakaian langsung ke penyedia AI. Kunci disimpan hanya di komputer ini.",
    "side.ai.on": "AI aktif", "side.ai.off": "AI belum terhubung", "side.ai.go": "Hubungkan →",
    "del.comic": "Hapus komik \"{x}\" beserta semua chapter dan gambarnya? File dipindah ke folder .trash di folder comic69, jadi masih bisa dikembalikan.",
    "del.comicBtn": "Hapus komik", "del.chapter": "Hapus chapter {x}? File dipindah ke folder .trash di dalam folder komik.", "del.chapterBtn": "Hapus chapter",
    "del.done": "Dihapus", "ch.kindImages": "halaman jadi", "step.next": "Lanjut",
    "step.script": "Tulis cerita chapter ini: tiap halaman berisi panel, tiap panel berisi gambaran adegan dan balon kata. Bisa dibuatkan AI lewat tombol ✨ di atas. Perubahan tersimpan otomatis.",
    "sc.unsaved": "Menyimpan…", "sc.autosaved": "Tersimpan",
    "step.art": "Isi gambar tiap panel: buat dengan AI, unggah gambar sendiri, atau tempel URL.",
    "step.preview": "Lihat hasil halaman lengkap dengan balon kata. Kalau ada yang kurang pas, kembali ke langkah 1.",
    "step.translate": "Opsional: terjemahkan ke bahasa lain. Periksa hasilnya sebelum disimpan.",
    "step.translateImages": "Teks di halaman dibaca dan diterjemahkan AI, lalu ditulis ulang di balonnya. Periksa hasilnya; teks yang kurang pas bisa diubah lalu dipasang ulang.",
    "step.publish": "Unduh hasil ke komputer (ZIP, CBZ, PDF) atau terbitkan ke Mangaters.",
    "step.pages": "Masukkan halaman komik yang sudah jadi: unggah file (gambar, ZIP, CBZ) atau tempel link. Urut dari halaman pertama.",
    "prov.auto": "Otomatis", "prov.autoNone": "Otomatis (belum ada kunci AI, isi di Pengaturan)",
    "err.nokey": "Kunci API untuk AI ini belum diisi.", "err.badkey": "Kunci API ditolak. Periksa lagi kuncinya.", "err.quota": "Kuota atau batas pemakaian AI habis. Coba lagi nanti atau periksa tagihan akun AI Anda.",
    "home.hello": "Mau bikin apa hari ini?", "home.sub": "Setiap fitur punya halamannya sendiri. Pilih yang ingin Anda kerjakan.",
    "home.new": "Buat komik baru", "home.new.d": "Tulis naskah sendiri, lalu isi gambarnya dengan AI atau karya Anda.",
    "home.ai": "Naskah dari ide (AI)", "home.ai.d": "Tulis idenya, AI menyusun halaman, panel, dan dialog.",
    "home.own": "Komik dari gambar sendiri", "home.own.d": "Unggah gambar karya Anda, lalu tambahkan balon kata.",
    "home.translate": "Terjemahkan komik", "home.translate.d": "Tempel link atau unggah halaman (gambar, ZIP, CBZ), teksnya diterjemahkan otomatis.",
    "home.export": "Unduh & terbitkan", "home.export.d": "ZIP, CBZ, PDF, atau terbit ke Mangaters dari komik yang ada.",
    "home.settings": "Pengaturan & kunci API", "home.settings.d": "OpenAI, Gemini, Claude, Replicate, Mangaters, pembaruan.",
    "home.ai.ph": "Seorang gadis menemukan pedang yang bisa bicara di pasar malam...", "home.ai.hint": "Butuh kunci API AI teks di Pengaturan.",
    "home.own.files": "Gambar karya Anda (satu gambar = satu panel, urut sesuai nama file)", "home.files": "file dipilih", "home.needFiles": "Pilih file gambar dulu.",
    "home.tr.files": "Halaman komik (beberapa gambar, atau satu file ZIP/CBZ)", "home.tr.hint": "Setelah diunggah, klik \"Terjemahkan halaman\". Butuh AI yang bisa membaca gambar.",
    "home.tr.go": "Lanjut →", "home.export.pick": "Pilih komik di bawah, buka chapter-nya, lalu langkah \"Simpan & Terbit\".", "home.export.none": "Belum ada komik. Buat atau unggah satu dulu.",
    "home.title": "Komik saya", "home.empty": "Belum ada komik. Mulai dari salah satu pilihan di atas.",
    "home.new": "Komik baru", "f.title": "Judul", "f.language": "Bahasa naskah", "f.format": "Format",
    "f.type": "Jenis", "f.status": "Status", "f.alt": "Judul alternatif", "f.author": "Penulis", "f.artist": "Ilustrator",
    "f.genres": "Genre (pisahkan dengan koma)", "f.synopsis": "Sinopsis", "f.style": "Gaya gambar (untuk AI)",
    "f.negative": "Hindari di gambar (untuk AI)", "f.imageProvider": "Sumber gambar AI bawaan", "f.cover": "Sampul",
    "f.slug": "ID / slug di Mangaters", "f.uppercase": "Teks balon huruf besar semua",
    "create": "Buat", "save": "Simpan", "saved": "Tersimpan", "delete": "Hapus", "cancel": "Batal", "upload": "Unggah",
    "chapters": "chapter", "tab.info": "Info komik", "tab.characters": "Karakter", "tab.chapters": "Chapter",
    "ch.new": "Chapter baru", "ch.number": "Nomor", "ch.pages": "Jumlah halaman awal", "ch.kind": "Jenis chapter",
    "ch.kind.script": "Saya buat sendiri (naskah + gambar)", "ch.kind.images": "Halaman komik yang sudah jadi (untuk diterjemahkan/diterbitkan)",
    "ch.empty": "Belum ada chapter.", "ch.open": "Buka",
    "char.add": "Tambah karakter", "char.id": "ID (huruf kecil, tanpa spasi)", "char.name": "Nama", "char.desc": "Deskripsi penampilan",
    "char.ref": "Gambar referensi", "char.gen": "Buat referensi dengan AI", "char.none": "Belum ada karakter. Karakter membantu AI menggambar wajah yang konsisten.",
    "tab.script": "Naskah", "tab.art": "Gambar", "tab.preview": "Pratinjau", "tab.translate": "Terjemahan", "tab.publish": "Simpan & Terbit", "tab.pages": "Halaman",
    "sc.ai": "Buat draf naskah dengan AI", "sc.idea": "Ide cerita chapter ini", "sc.pagesN": "Jumlah halaman", "sc.panels": "Panel per halaman",
    "sc.write": "Tulis naskah", "sc.overwrite": "Naskah yang ada akan diganti. Lanjutkan?", "sc.chTitle": "Judul chapter",
    "sc.page": "Halaman", "sc.layout": "Susunan baris (mis. 1,2 = 1 panel lalu 2 panel)", "sc.panel": "Panel",
    "sc.desc": "Apa yang terlihat di panel", "sc.descPh": "Contoh: Rina berlari di pasar malam yang hujan, lampu neon memantul di genangan air", "sc.shot": "Sudut kamera", "sc.chars": "Karakter di panel",
    "sc.balloon": "balon", "sc.addBalloon": "+ Balon", "sc.addPanel": "+ Panel", "sc.addPage": "+ Halaman",
    "sc.text": "Teks", "sc.speaker": "Pembicara", "sc.pos": "Posisi & ekor (opsional, 0-1)", "sc.at": "Pusat balon x,y", "sc.tail": "Ujung ekor x,y",
    "b.speech": "Bicara", "b.thought": "Pikiran", "b.shout": "Teriak", "b.whisper": "Bisik", "b.caption": "Narasi", "b.sfx": "Efek suara",
    "art.provider": "Sumber gambar AI", "art.genAll": "Buat semua gambar yang kosong", "art.gen": "Buat dengan AI", "art.regen": "Buat ulang",
    "art.file": "Gambar sendiri", "art.url": "Dari URL", "art.urlAsk": "Tempel URL gambar:", "art.none": "Belum ada gambar",
    "art.prompt": "Prompt yang dikirim ke AI", "art.saveFirst": "Simpan naskah dulu sebelum mengisi gambar.",
    "pv.lang": "Bahasa", "pv.render": "Tampilkan halaman", "pv.none": "Klik \"Tampilkan halaman\" untuk melihat hasilnya.",
    "tr.to": "Terjemahkan ke", "tr.provider": "Penerjemah (AI)", "tr.auto": "Terjemahkan otomatis", "tr.edit": "Periksa dan perbaiki terjemahan",
    "tr.src": "Teks asli", "tr.dst": "Terjemahan", "tr.saveRender": "Simpan & tampilkan", "tr.none": "Belum ada terjemahan untuk bahasa ini.",
    "tr.from": "Bahasa asli", "tr.detector": "Pendeteksi teks", "tr.det.llm": "AI vision (bawaan)", "tr.det.local": "Detektor lokal (lebih rapi, unduh ±60 MB sekali)",
    "tr.rtl": "Dibaca kanan ke kiri (manga)", "tr.images": "Terjemahkan halaman", "tr.retypeset": "Simpan & pasang ulang teks",
    "tr.regions": "Teks yang ditemukan", "tr.result": "Hasil",
    "pub.target": "Tujuan", "pub.lang": "Bahasa yang diterbitkan", "pub.dry": "Uji coba saja (tidak mengirim apa pun)",
    "pub.replace": "Ganti chapter jika sudah ada", "pub.draft": "Unggah sebagai draf (belum tampil)", "pub.cover": "Unggah sampul juga",
    "pub.meta": "Perbarui judul, sinopsis, genre", "pub.go": "Terbitkan", "pub.confirm": "Chapter ini akan tampil untuk pembaca. Lanjutkan?",
    "pub.hint": "Untuk Mangaters, isi alamat situs dan kunci API di Pengaturan. Terjemahan terbit sebagai komik terpisah, mis. judul-en.",
    "pg.add": "Tambah halaman: pilih beberapa gambar sekaligus (urut sesuai nama file), atau satu file ZIP/CBZ", "pg.none": "Belum ada halaman.",
    "set.title": "Pengaturan", "set.hint": "Kunci API disimpan di file .env di folder komik Anda, hanya di komputer ini. Kosongkan kolom untuk tidak mengubahnya.",
    "set.defaults": "Pilihan bawaan", "set.image": "Sumber gambar AI", "set.llm": "AI teks (naskah & terjemahan)", "set.saved": "tersimpan",
    "set.notset": "belum diisi", "set.clear": "Hapus kunci", "set.mangaters": "Mangaters", "set.url": "Alamat situs (mis. https://mangaters.example.com)",
    "set.advanced": "Lanjutan (model, server lokal, perintah sendiri)", "set.folder": "Folder komik",
    "job.running": "Sedang berjalan", "job.done": "Selesai", "job.error": "Gagal", "close": "Tutup",
    "none": "(tidak ada)", "original": "asli",
    "src.ai": "AI", "src.file": "gambar sendiri", "src.url": "dari URL",
    "up.title": "Pembaruan", "up.checking": "Memeriksa versi terbaru...", "up.available": "Versi baru {v} tersedia (Anda memakai {c}).",
    "up.latest": "Anda sudah memakai versi terbaru ({v}).", "up.unknown": "Tidak bisa memeriksa pembaruan (sedang offline?).",
    "up.now": "Perbarui sekarang", "up.restarting": "Diperbarui. Memuat ulang...",
    "dl.title": "Unduh hasil", "dl.hint": "Simpan halaman jadi ke komputer Anda, tanpa mengirim ke mana pun. Bisa diunggah sendiri ke situs atau aplikasi lain.",
    "dl.zip": "ZIP gambar (PNG)", "dl.zipjpg": "ZIP gambar (JPG, lebih kecil)", "dl.preparing": "Menyiapkan unduhan...",
    "pub.title": "Terbitkan", "tgt.mangaters": "Mangaters (lewat API)", "tgt.folder": "Folder di komputer (publish/)", "tgt.cbz": "File CBZ di folder publish/",
    "act.generate": "Membuat gambar", "act.script": "Menulis naskah", "act.render": "Menyusun halaman", "act.translate_script": "Menerjemahkan",
    "act.translate_images": "Menerjemahkan halaman", "act.publish": "Menerbitkan",
  },
  en: {
    "art.onlyGrey": "No image AI is connected yet, so \"Generate with AI\" only makes grey sample boxes for testing the layout. Add an image AI key in Settings, or upload your own pictures.",
    "cx.outdated": "The OpenCode on this computer is an old version and needs replacing. Click Install automatically; your OpenCode data stays safe.",
    "fl.read": "Read {a} of {b} parts",
    "err.install": "{tool} could not be installed, usually because of the internet or {tool}'s server. Wait a moment and press Install again. Details below.",
    "err.ailogin": "The AI tool is not signed in. Open Connect AI, pick the tool and press Sign in.",
    "err.ailimit": "Your AI plan's usage limit is reached. Wait a while, or pick another AI in Connect AI.",
    "err.aifailed": "The AI tool stopped with an error. Try again, or test it in Connect AI. Details below.",
    "nav.make": "Make & translate", "nav.manage": "Manage", "home.open": "Open",
    "ft.how": "How it works", "ft.aboutComic": "About the comic", "ft.needTitle": "Give the comic a title first.", "ft.needIdea": "Write the idea first.",
    "ft.noFiles": "No files chosen yet.", "ft.pickImages": "Choose images", "ft.pickFiles": "Choose files", "f.title.ph": "Comic title",
    "ft.new.go": "Create comic & start writing", "ft.own.go": "Create comic from these images",
    "ft.tr.link": "Paste a chapter link", "ft.tr.go": "Translate", "ft.tr.files": "Translate these files", "ft.or": "or",
    "ft.more": "More links, title and type (optional)", "ft.moreLinks": "Other links, one per line (optional)",
    "ft.translate.h1": "Paste the link of a chapter page on a website, then click Translate.", "ft.translate.h2": "comic69 collects every comic image on that page.",
    "ft.translate.h3": "AI finds the speech balloons and translates the text.", "ft.translate.h4": "Balloons are cleaned and re-lettered. Check the result, then download or publish.",
    "ft.ai.h1": "Write the story idea, long or short.", "ft.ai.h2": "AI lays out pages, panels and dialogue.", "ft.ai.h3": "Check and edit the script.", "ft.ai.h4": "Go on to the art: generate it or upload your own.",
    "ft.own.h1": "Choose your artwork. One image becomes one panel, ordered by file name.", "ft.own.h2": "Add speech balloons to each panel.", "ft.own.h3": "Preview the pages.", "ft.own.h4": "Download or publish.",
    "ft.new.h1": "Fill in the title and type.", "ft.new.h2": "Write the script: pages, panels and balloons.", "ft.new.h3": "Fill each panel with AI art or your own.", "ft.new.h4": "Preview, translate, then publish.",
    "fl.title": "Translating the comic from the link...", "fl.done": "Done! The translation is below.", "fl.failed": "Translation stopped",
    "fl.s1": "Getting the images from the page", "fl.s2": "Reading & translating the balloons", "fl.s3": "Checking leftover text", "fl.s4": "Writing the translation into the images",
    "lk.fromLink": "From a link", "lk.fromFile": "From files on this computer", "lk.go": "Get pages", "lk.added": "pages added",
    "lk.d": "Paste the link of a chapter page on a website. comic69 gets its images, finds the speech balloons, then translates and re-letters them automatically. Image links, ZIP/CBZ, Google Drive or Dropbox work too.",
    "lk.ph": "https://example.com/comic/chapter-1", "lk.need": "Paste a link or choose files first.", "lk.untitled": "Translated comic",
    "lk.rights": "Only translate comics you own, or whose owner allows it.",
    "lk.NOT_FOUND": "Nothing found at that link. Check it again (copy it straight from the browser).",
    "lk.NO_LINK": "No link found. Paste a link that starts with http:// or https://.",
    "lk.FOLDER_LINK": "Google Drive folder links can't be read. Share the ZIP file, or a link to each image.",
    "lk.BLOCKED": "That site refuses downloads outside a browser. Save the images to your computer, then upload them as files.",
    "lk.NO_IMAGES": "No comic pages found at that link. The site may load images with JavaScript. Try direct image links, or save the images and upload them.",
    "lk.NOT_COMIC": "That link is not an image, a ZIP/CBZ, or a web page with images.",
    "ai.ready": "Ready", "ai.needLogin": "Needs sign-in", "ai.notConnected": "Not connected", "ai.connect": "Connect", "ai.manage": "Manage",
    "ai.otherWays": "Other ways: your own model or an API key", "ai.chosenByYou": "Chosen by you.",
    "ai.d.custom": "Ollama, LM Studio, OpenRouter, Groq, DeepSeek, or any OpenAI-compatible server.",
    "ai.d.anthropic": "Claude API key from Anthropic. Pay per use.", "ai.d.openai": "OpenAI (GPT) API key. Pay per use.", "ai.d.gemini": "Google Gemini API key. Has a free tier.",
    "cx.install": "Install on this computer", "cx.installed": "Installed", "cx.install.d": "Click Install automatically. comic69 installs it for you (1–3 minutes).",
    "cx.installBtn": "Install automatically", "cx.manual": "Manual steps", "cx.installing": "Installing, please wait...",
    "cx.needNode": "This tool needs Node.js. Download and install Node.js (the LTS button), then come back and click Install automatically.",
    "cx.login": "Sign in to your account", "cx.login.d": "Click Open sign-in window. A Terminal window opens and usually opens your browser to sign in. Finish there, then come back and click Check again.",
    "cx.login.opencode": "Optional: OpenCode has free models that work right away. Sign in only to use another account (Claude, ChatGPT, GitHub Copilot, OpenRouter, etc.).",
    "cx.login.free": "Ready to use with free models", "cx.loggedIn": "Signed in", "cx.login.unknown": "Can't tell the sign-in status yet. If unsure, click Open sign-in window, or just try the connection test below.",
    "cx.loginBtn": "Open sign-in window", "cx.loginOpened": "Sign-in window opened. Follow it, then click Check again.",
    "cx.key": "Enter the API key", "cx.key.d": "Create a key on the provider's site, copy it, and paste it here.", "cx.key.get": "Get a key",
    "cx.server": "Server address", "cx.model": "Choose a model", "cx.model.d": "Keep Default if unsure. Pick from the list, or type a model name.",
    "cx.model.custom": "Pick a model your server offers, or type its name.",
    "cx.model.default": "Default (recommended)", "cx.model.type": "Type my own...", "cx.model.typePh": "model name", "cx.model.save": "Save model", "cx.model.count": "models available",
    "cx.loadingModels": "Loading models...", "cx.firstSteps": "Finish the steps above first; the model list appears here.",
    "cx.test": "Test the connection", "cx.test.d": "Send a short message to make sure this AI really works.", "cx.testBtn": "Test now", "cx.testing": "Waiting for the AI...",
    "cx.test.ok": "It works! The AI answered", "cx.test.odd": "The AI answered, but not as asked", "cx.test.fail": "Not connected yet.", "cx.sec": "seconds",
    "cx.using": "This AI is in use", "cx.useQ": "Use this AI for scripts and translation?", "cx.use.d": "You can switch any time.", "cx.useBtn": "Use this AI",
    "ai.title": "AI for text (script, translation, reading text on pages)",
    "ai.default": "Text AI to use", "ai.plans": "Use a subscription you already have",
    "ai.plans.hint": "No API key. comic69 runs these tools on your computer, so usage counts against your own plan (Claude Pro/Max, ChatGPT, Google account, etc.). Install the tool and sign in once, then click Check again.",
    "ai.installed": "Installed", "ai.missing": "Not installed", "ai.install": "How to install", "ai.recheck": "Check again",
    "ai.custom": "Your own model (Ollama, LM Studio, OpenRouter, etc.)",
    "ai.custom.hint": "Any OpenAI-compatible server. Pick an example below to fill in the address, then type the model name.",
    "ai.custom.url": "Server address", "ai.custom.model": "Model name", "ai.custom.key": "Key (if the server asks for one)",
    "ai.keys": "Or use API keys", "img.title": "AI pictures",
    "img.hint": "The subscriptions above are text only and can't make pictures here. For pictures use an API key (Gemini, OpenAI, Replicate), Stable Diffusion on this computer, or upload your own art. The OpenAI and Gemini keys above are used for pictures too.",
    "img.default": "Picture source to use", "ai.using": "Text AI: {x}. Change it under Connect AI.",
    "ai.none": "No text AI yet. Install Claude Code, Codex, Gemini CLI or OpenCode, add an API key, or use your own model.",
    "ai.setup": "Set up AI",
    "nav.menu": "Menu", "nav.comics": "My comics", "nav.settings": "Settings", "nav.home": "Home", "nav.ai": "Connect AI",
    "home.all": "See all", "home.newBtn": "New comic", "home.start": "Where do you want to start?", "comics.sub": "Every comic saved on this computer.",
    "ai.page.sub": "Choose the AI that writes scripts, translates, and reads text on comic pages. One is enough.",
    "ai.now.on": "In use", "ai.now.off": "No AI connected yet", "ai.now.offd": "Pick one below. Easiest: use a subscription you already have.",
    "ai.use": "Use this", "ai.autoPicked": "Picked automatically from what is available.", "ai.inuse": "In use", "ai.auto": "Choose automatically", "ai.saveConn": "Save & use",
    "ai.d.claude-code": "Use your Claude Pro / Max plan through Claude Code.", "ai.d.codex": "Use your ChatGPT Plus / Pro plan through the Codex CLI.",
    "ai.d.gemini-cli": "Use your Google account / Gemini plan through Gemini CLI.", "ai.d.opencode": "Free to start: has free models with no sign-in. Can also use Claude, ChatGPT, Copilot accounts, etc.",
    "ai.keys.d": "Pay per use, directly to the AI provider. Keys stay on this computer only.",
    "side.ai.on": "AI connected", "side.ai.off": "No AI connected", "side.ai.go": "Connect →",
    "del.comic": "Delete comic \"{x}\" with all its chapters and images? Files move to the .trash folder inside your comic69 folder, so you can restore them.",
    "del.comicBtn": "Delete comic", "del.chapter": "Delete chapter {x}? Files move to a .trash folder inside the comic folder.", "del.chapterBtn": "Delete chapter",
    "del.done": "Deleted", "ch.kindImages": "finished pages", "step.next": "Next",
    "step.script": "Write this chapter's story: each page has panels, each panel has a scene description and balloons. AI can draft it with the ✨ button above. Changes save by themselves.",
    "sc.unsaved": "Saving…", "sc.autosaved": "Saved",
    "step.art": "Fill every panel with a picture: generate with AI, upload your own, or paste a URL.",
    "step.preview": "See the finished pages with balloons. If something is off, go back to step 1.",
    "step.translate": "Optional: translate into another language. Check the result before saving.",
    "step.translateImages": "The AI reads and translates the text on the pages, then writes it back into the balloons. Check the result; fix any line and re-letter it.",
    "step.publish": "Download the result (ZIP, CBZ, PDF) or publish to Mangaters.",
    "step.pages": "Add the finished comic pages: upload files (images, ZIP, CBZ) or paste a link. First page first.",
    "prov.auto": "Automatic", "prov.autoNone": "Automatic (no AI key yet, add one in Settings)",
    "err.nokey": "This AI has no API key yet.", "err.badkey": "The API key was rejected. Check it again.", "err.quota": "AI quota or rate limit reached. Try later or check your AI account billing.",
    "home.hello": "What do you want to make today?", "home.sub": "Every feature has its own page. Pick what you want to do.",
    "home.new": "New comic", "home.new.d": "Write your own script, then fill the art with AI or your own drawings.",
    "home.ai": "Script from an idea (AI)", "home.ai.d": "Describe the idea; AI lays out pages, panels and dialogue.",
    "home.own": "Comic from my own art", "home.own.d": "Upload your drawings, then add speech balloons.",
    "home.translate": "Translate a finished comic", "home.translate.d": "Paste a link or upload pages (images, ZIP, CBZ); the text is translated automatically.",
    "home.export": "Download & publish", "home.export.d": "ZIP, CBZ, PDF, or publish to Mangaters from an existing comic.",
    "home.settings": "Settings & API keys", "home.settings.d": "OpenAI, Gemini, Claude, Replicate, Mangaters, updates.",
    "home.ai.ph": "A girl finds a talking sword in the night market...", "home.ai.hint": "Needs a text AI API key in Settings.",
    "home.own.files": "Your artwork (one image = one panel, ordered by file name)", "home.files": "files selected", "home.needFiles": "Choose image files first.",
    "home.tr.files": "Comic pages (several images, or one ZIP/CBZ file)", "home.tr.hint": "After uploading, click \"Translate pages\". Needs an AI that can read images.",
    "home.tr.go": "Continue →", "home.export.pick": "Pick a comic below, open its chapter, then the \"Save & Publish\" step.", "home.export.none": "No comics yet. Create or upload one first.",
    "home.title": "My comics", "home.empty": "No comics yet. Start with one of the options above.",
    "home.new": "New comic", "f.title": "Title", "f.language": "Script language", "f.format": "Format",
    "f.type": "Type", "f.status": "Status", "f.alt": "Alternative title", "f.author": "Writer", "f.artist": "Artist",
    "f.genres": "Genres (comma separated)", "f.synopsis": "Synopsis", "f.style": "Art style (for AI)",
    "f.negative": "Avoid in images (for AI)", "f.imageProvider": "Default AI image source", "f.cover": "Cover",
    "f.slug": "ID / slug on Mangaters", "f.uppercase": "All-caps balloon text",
    "create": "Create", "save": "Save", "saved": "Saved", "delete": "Delete", "cancel": "Cancel", "upload": "Upload",
    "chapters": "chapters", "tab.info": "Info", "tab.characters": "Characters", "tab.chapters": "Chapters",
    "ch.new": "New chapter", "ch.number": "Number", "ch.pages": "Starting pages", "ch.kind": "Chapter kind",
    "ch.kind.script": "I make it here (script + art)", "ch.kind.images": "Finished comic pages (to translate/publish)",
    "ch.empty": "No chapters yet.", "ch.open": "Open",
    "char.add": "Add character", "char.id": "ID (lowercase, no spaces)", "char.name": "Name", "char.desc": "Appearance",
    "char.ref": "Reference image", "char.gen": "Make reference with AI", "char.none": "No characters yet. Characters help AI draw consistent faces.",
    "tab.script": "Script", "tab.art": "Art", "tab.preview": "Preview", "tab.translate": "Translate", "tab.publish": "Save & Publish", "tab.pages": "Pages",
    "sc.ai": "Draft the script with AI", "sc.idea": "Idea for this chapter", "sc.pagesN": "Pages", "sc.panels": "Panels per page",
    "sc.write": "Write script", "sc.overwrite": "This replaces the current script. Continue?", "sc.chTitle": "Chapter title",
    "sc.page": "Page", "sc.layout": "Rows (e.g. 1,2 = 1 panel then 2)", "sc.panel": "Panel",
    "sc.desc": "What is visible in the panel", "sc.descPh": "e.g. Rina runs through a rainy night market, neon lights reflecting in puddles", "sc.shot": "Camera shot", "sc.chars": "Characters in panel",
    "sc.balloon": "balloon", "sc.addBalloon": "+ Balloon", "sc.addPanel": "+ Panel", "sc.addPage": "+ Page",
    "sc.text": "Text", "sc.speaker": "Speaker", "sc.pos": "Position & tail (optional, 0-1)", "sc.at": "Balloon centre x,y", "sc.tail": "Tail tip x,y",
    "b.speech": "Speech", "b.thought": "Thought", "b.shout": "Shout", "b.whisper": "Whisper", "b.caption": "Caption", "b.sfx": "Sound effect",
    "art.provider": "AI image source", "art.genAll": "Generate all missing images", "art.gen": "Generate with AI", "art.regen": "Regenerate",
    "art.file": "My own image", "art.url": "From URL", "art.urlAsk": "Paste the image URL:", "art.none": "No image yet",
    "art.prompt": "Prompt sent to the AI", "art.saveFirst": "Save the script before adding images.",
    "pv.lang": "Language", "pv.render": "Render pages", "pv.none": "Click \"Render pages\" to see the result.",
    "tr.to": "Translate to", "tr.provider": "Translator (AI)", "tr.auto": "Translate automatically", "tr.edit": "Review and fix the translation",
    "tr.src": "Original", "tr.dst": "Translation", "tr.saveRender": "Save & render", "tr.none": "No translation for this language yet.",
    "tr.from": "Source language", "tr.detector": "Text detector", "tr.det.llm": "AI vision (default)", "tr.det.local": "Local detector (tidier, one-time ~60 MB download)",
    "tr.rtl": "Right-to-left (manga)", "tr.images": "Translate pages", "tr.retypeset": "Save & re-letter",
    "tr.regions": "Text found", "tr.result": "Result",
    "pub.target": "Target", "pub.lang": "Language to publish", "pub.dry": "Dry run (send nothing)",
    "pub.replace": "Replace the chapter if it exists", "pub.draft": "Upload as draft (hidden)", "pub.cover": "Upload the cover too",
    "pub.meta": "Update title, synopsis, genres", "pub.go": "Publish", "pub.confirm": "This chapter will be visible to readers. Continue?",
    "pub.hint": "For Mangaters, set the site address and API key in Settings. Translations publish as separate comics, e.g. title-en.",
    "pg.add": "Add pages: select several images at once (ordered by file name), or one ZIP/CBZ file", "pg.none": "No pages yet.",
    "set.title": "Settings", "set.hint": "API keys are stored in a .env file in your comics folder, on this computer only. Leave a field empty to keep it unchanged.",
    "set.defaults": "Defaults", "set.image": "AI image source", "set.llm": "AI for text (script & translation)", "set.saved": "saved",
    "set.notset": "not set", "set.clear": "Remove key", "set.mangaters": "Mangaters", "set.url": "Site address (e.g. https://mangaters.example.com)",
    "set.advanced": "Advanced (models, local servers, your own commands)", "set.folder": "Comics folder",
    "job.running": "Running", "job.done": "Done", "job.error": "Failed", "close": "Close",
    "none": "(none)", "original": "original",
    "src.ai": "AI", "src.file": "own image", "src.url": "from URL",
    "up.title": "Updates", "up.checking": "Checking for the latest version...", "up.available": "Version {v} is available (you have {c}).",
    "up.latest": "You have the latest version ({v}).", "up.unknown": "Could not check for updates (offline?).",
    "up.now": "Update now", "up.restarting": "Updated. Reloading...",
    "dl.title": "Download", "dl.hint": "Save the finished pages to your computer without sending them anywhere. Upload them yourself to any site or app.",
    "dl.zip": "ZIP of images (PNG)", "dl.zipjpg": "ZIP of images (JPG, smaller)", "dl.preparing": "Preparing download...",
    "pub.title": "Publish", "tgt.mangaters": "Mangaters (via API)", "tgt.folder": "Folder on this computer (publish/)", "tgt.cbz": "CBZ file in publish/",
    "act.generate": "Generating images", "act.script": "Writing script", "act.render": "Rendering pages", "act.translate_script": "Translating",
    "act.translate_images": "Translating pages", "act.publish": "Publishing",
  },
};
let LANG = localStorage.getItem("c69lang") || "id";
const t = (k) => (T[LANG] && T[LANG][k]) || T.en[k] || k;

const LANG_NAMES = {
  id: { id: "Indonesia", en: "Inggris", ja: "Jepang", ko: "Korea", zh: "Mandarin (Tiongkok)", ms: "Melayu", th: "Thai", vi: "Vietnam", es: "Spanyol", pt: "Portugis", fr: "Prancis", de: "Jerman", tl: "Filipina" },
  en: { id: "Indonesian", en: "English", ja: "Japanese", ko: "Korean", zh: "Chinese", ms: "Malay", th: "Thai", vi: "Vietnamese", es: "Spanish", pt: "Portuguese", fr: "French", de: "German", tl: "Filipino" },
};
const LANGS = new Proxy({}, { get: (_, k) => (LANG_NAMES[LANG] || LANG_NAMES.id)[k], ownKeys: () => Object.keys(LANG_NAMES.id),
  getOwnPropertyDescriptor: (_, k) => ({ enumerable: true, configurable: true, value: (LANG_NAMES[LANG] || LANG_NAMES.id)[k] }) });
const TYPES = ["Manhwa", "Manga", "Manhua"];
const STATUSES = ["Ongoing", "Completed"];
const SHOTS = ["", "wide", "medium", "close-up", "extreme close-up", "over-the-shoulder", "bird's-eye", "low angle"];
const SHOT_ID = { "": "-", wide: "Jauh (seluruh adegan)", medium: "Sedang (setengah badan)", "close-up": "Dekat (wajah)", "extreme close-up": "Sangat dekat (detail)",
  "over-the-shoulder": "Dari balik bahu", "bird's-eye": "Dari atas", "low angle": "Dari bawah" };
const shotLabel = (s) => (LANG === "id" ? SHOT_ID[s] : s) || s || "-";
const BTYPES = ["speech", "thought", "shout", "whisper", "caption", "sfx"];
let INFO = { image: [], llm: [], targets: [] };

// ---------------- helpers ----------------
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "value") e.value = v;
    else if (k === "checked") e.checked = !!v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c.nodeType ? c : String(c));
  return e;
}
const $app = () => document.getElementById("app");
function toast(msg, err) {
  const n = el("div", { class: "toast" + (err ? " err" : "") }, msg);
  document.getElementById("toasts").append(n);
  setTimeout(() => n.remove(), err ? 7000 : 2600);
}
async function api(method, path, body) {
  const opt = { method, headers: { "X-Comic69": "1" } };
  if (body !== undefined) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  const r = await fetch("/api/" + path, opt);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
async function upload(path, file) {
  const r = await fetch("/api/" + path + (path.includes("?") ? "&" : "?") + "name=" + encodeURIComponent(file.name),
    { method: "POST", headers: { "X-Comic69": "1", "Content-Type": file.type || "application/octet-stream" }, body: file });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
const fileUrl = (slug, rel, v) => `/api/projects/${encodeURIComponent(slug)}/file?path=${encodeURIComponent(rel)}&v=${v || Date.now()}`;
const safe = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message, true); } };
function field(label, input) { return el("div", {}, el("label", {}, label), input); }
function select(options, value, attrs) {
  return el("select", attrs || {}, options.map((o) => {
    const [v, l] = Array.isArray(o) ? o : [o, o];
    return el("option", { value: v, selected: String(v) === String(value ?? "") }, l);
  }));
}
function filePicker(accept, multiple, onPick, label) {
  const inp = el("input", { type: "file", accept, multiple, style: "display:none", onchange: () => { onPick([...inp.files]); inp.value = ""; } });
  return el("span", {}, inp, el("button", { class: "ghost small", onclick: () => inp.click() }, label || t("upload")));
}
const langOptions = (extra) => [...(extra || []), ...Object.entries(LANGS)];
const parsePair = (s) => { const p = String(s || "").split(",").map((x) => parseFloat(x)); return p.length === 2 && p.every((x) => !isNaN(x)) ? p : undefined; };

// ---------------- provider choices ----------------
const PLABEL = {
  placeholder: { id: "Contoh abu-abu (gratis, untuk uji tata letak)", en: "Grey sample (free, for testing layout)" },
  openai: { id: "OpenAI (GPT)", en: "OpenAI (GPT)" }, gemini: { id: "Google Gemini", en: "Google Gemini" },
  anthropic: { id: "Claude (Anthropic)", en: "Claude (Anthropic)" }, replicate: { id: "Replicate (Flux, dll.)", en: "Replicate (Flux, etc.)" },
  a1111: { id: "Stable Diffusion di komputer sendiri", en: "Stable Diffusion on this computer" },
  command: { id: "Program sendiri (lanjutan)", en: "Your own program (advanced)" },
  "claude-code": { id: "Claude Code (langganan Claude)", en: "Claude Code (Claude plan)" },
  codex: { id: "Codex (langganan ChatGPT)", en: "Codex (ChatGPT plan)" },
  "gemini-cli": { id: "Gemini CLI (akun Google)", en: "Gemini CLI (Google account)" },
  opencode: { id: "OpenCode", en: "OpenCode" },
  custom: { id: "Model sendiri (Ollama, OpenRouter, dll.)", en: "Your own model (Ollama, OpenRouter, etc.)" },
};
const AGENT_URL = { "claude-code": "https://claude.com/claude-code", codex: "https://developers.openai.com/codex", "gemini-cli": "https://geminicli.com", opencode: "https://opencode.ai" };
function aiStatus() {
  const auto = (INFO.auto || {}).llm;
  if (auto) return el("div", { class: "hint" }, t("ai.using").replace("{x}", plabel(auto)));
  return el("div", { class: "hint warn" }, t("ai.none"), " ", el("a", { href: "#/ai" }, t("ai.setup") + " →"));
}
const plabel = (n) => (PLABEL[n] && PLABEL[n][LANG]) || n;
function providerSelect(kind, value) {
  const auto = (INFO.auto || {})[kind];
  const autoLabel = auto ? `${t("prov.auto")}: ${plabel(auto)}` : t("prov.autoNone");
  // only what can work now (key set, tool installed); more are added under Hubungkan AI / Pengaturan
  const usable = ((INFO.ready || {})[kind] || INFO[kind]).filter((n) => n !== auto || value === n);
  if (value && !usable.includes(value)) usable.push(value);
  return select([["", autoLabel], ...usable.map((n) => [n, plabel(n)])], value || "");
}
function linkErr(msg) {
  for (const k of ["NO_LINK", "FOLDER_LINK", "BLOCKED", "NO_IMAGES", "NOT_COMIC", "NOT_FOUND"]) if ((msg || "").includes(k)) return t("lk." + k);
  return null;
}
function friendlyError(msg) {
  const l = linkErr(msg); if (l) return l;
  const inst = /INSTALL_FAILED: (.+?) could not be installed/.exec(msg || "");
  if (inst) return t("err.install").replace("{tool}", inst[1]);
  if (/AI_LOGIN/.test(msg || "")) return t("err.ailogin");
  if (/AI_LIMIT/.test(msg || "")) return t("err.ailimit");
  if (/AI_FAILED/.test(msg || "")) return t("err.aifailed");
  if (/is not set|No AI text provider|No LLM provider/i.test(msg || "")) return t("err.nokey");
  if (/HTTP 401|HTTP 403|invalid.*key|Incorrect API key/i.test(msg || "")) return t("err.badkey");
  if (/HTTP 429|quota|rate limit/i.test(msg || "")) return t("err.quota");
  return null;
}

// ---------------- jobs ----------------
function runJob(slug, num, action, params, onDone) {
  return api("POST", `projects/${slug}/chapters/${num}/run`, { action, params }).then(({ job }) => watchJob(job, onDone, `${t("act." + action)} · Ch ${num}`));
}
function watchJob(id, onDone, label, onErr) {
  const box = el("div", { class: "job" });
  document.getElementById("jobs").append(box);
  const tick = async () => {
    let j;
    try { j = await api("GET", "jobs/" + id); } catch (e) { j = { status: "error", error: e.message, log: [] }; }
    box.className = "job " + j.status;
    box.replaceChildren(...[
      el("div", { class: "row" },
        j.status === "running" ? el("span", { class: "spin" }) : null,
        el("b", { class: "grow" }, label || j.title || ""),
        el("span", { class: j.status === "error" ? "bad" : j.status === "done" ? "ok" : "muted" }, t("job." + j.status) || j.status),
        j.status !== "running" ? el("button", { class: "ghost small", onclick: () => box.remove() }, t("close")) : null),
      j.error && friendlyError(j.error) ? el("div", { class: "bad" }, friendlyError(j.error), " ", linkErr(j.error) ? null : el("a", { href: "#/ai" }, t("nav.ai") + " →")) : null,
      j.error ? el("div", { class: "bad small" }, j.error) : null,
      (j.log || []).length && j.status !== "done" ? el("pre", {}, j.log.map(logLine).filter(Boolean).join("\n")) : null].filter(Boolean));
    if (j.status === "running") return setTimeout(tick, 1000);
    if (j.status === "done") { setTimeout(() => box.remove(), 4000); onDone && onDone(j.result); }
    if (j.status === "error" && onErr) onErr(j.error);
  };
  tick();
}

// ---------------- router ----------------
function drawSide(section) {
  document.querySelectorAll("[data-nav]").forEach((a) => a.classList.toggle("on", a.dataset.nav === section));
  const auto = (INFO.auto || {}).llm;
  const box = document.getElementById("sideAi");
  box.className = "side-ai" + (auto ? " on" : "");
  box.replaceChildren(el("span", { class: "dot" }), el("b", {}, t(auto ? "side.ai.on" : "side.ai.off")),
    el("small", {}, auto ? plabel(auto) : t("side.ai.go")));
  document.getElementById("version").textContent = "comic69 v" + (INFO.version || "");
}
async function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  document.querySelectorAll("[data-t]").forEach((n) => (n.textContent = t(n.dataset.t)));
  document.getElementById("langToggle").textContent = LANG === "id" ? "EN" : "ID";
  const section = { settings: "settings", ai: "ai", agents: "agents", comics: "comics", p: "comics", translate: "translate", idea: "idea", own: "own", new: "new" }[parts[0]] || "home";
  drawSide(section);
  window.scrollTo(0, 0);
  try {
    if (parts[0] === "settings") return await viewSettings();
    if (parts[0] === "ai" && parts[1]) return await viewConnect(parts[1]);
    if (parts[0] === "ai") return await viewAI();
    if (parts[0] === "agents") return await viewAgents();
    if (parts[0] === "comics") return await viewComics();
    if (FEATURE_OF[parts[0]]) return await viewFeature(parts[0]);
    if (parts[0] === "p" && parts[2] === "c") return await viewChapter(parts[1], parts[3], parts[4] || "");
    if (parts[0] === "p") return await viewProject(parts[1], parts[2] || "chapters");
    return await viewHome();
  } catch (e) {
    $app().replaceChildren(el("div", { class: "card bad" }, e.message));
  }
}
window.addEventListener("hashchange", () => { document.body.classList.remove("menu-open"); route(); });
document.getElementById("menuBtn").onclick = () => document.body.classList.toggle("menu-open");
document.getElementById("langToggle").onclick = () => { LANG = LANG === "id" ? "en" : "id"; localStorage.setItem("c69lang", LANG); route(); };
// A newer comic69 started (after an update): reload so the page matches it.
window.addEventListener("focus", async () => {
  try { const i = await api("GET", "info"); if (INFO.version && i.version !== INFO.version) location.reload(); else { INFO = i; drawSide(document.querySelector("[data-nav].on")?.dataset.nav); } } catch (e) { /* offline */ }
});

// ---------------- home: an entrance to every feature ----------------
const FEATURES = [["translate", "🌐", "translate"], ["ai", "✨", "idea"], ["own", "🖌️", "own"], ["new", "✏️", "new"]];
const FEATURE_OF = Object.fromEntries(FEATURES.map(([k, icon, r]) => [r, [k, icon]]));
async function viewHome() {
  const { projects } = await api("GET", "projects");
  const auto = (INFO.auto || {}).llm;
  const recent = projects.slice(0, 7);
  $app().replaceChildren(
    el("div", { class: "hero" }, el("h1", {}, t("home.hello")), el("p", {}, t("home.sub")),
      el("div", { class: "row" },
        el("a", { class: "btn big", href: "#/translate" }, "🌐 " + t("home.translate")),
        el("a", { class: "btn ghost big", href: "#/idea" }, "✨ " + t("home.ai")),
        auto ? null : el("a", { class: "badge warn", href: "#/ai" }, "⚠ " + t("side.ai.off")))),
    el("div", { class: "section-title" }, el("h2", {}, t("home.start"))),
    el("div", { class: "tiles" }, ...FEATURES.map(([k, icon, r]) => el("a", { class: "tile", href: "#/" + r },
      el("span", { class: "tile-icon" }, icon), el("b", {}, t("home." + k)), el("span", { class: "muted small" }, t("home." + k + ".d")),
      el("span", { class: "tile-go" }, t("home.open") + " →")))),
    el("div", { class: "section-title" }, el("h2", {}, t("home.title")), projects.length > recent.length ? el("a", { href: "#/comics" }, t("home.all") + " →") : null),
    projects.length ? comicGrid(recent) : el("div", { class: "empty-state" }, el("div", { class: "big" }, "📚"), t("home.empty")));
}

// ---------------- one page per feature ----------------
const TYPES_DEFAULT = "Manhwa";
async function viewFeature(fname) {
  const [mode, icon] = FEATURE_OF[fname];
  const f = { title: el("input", { placeholder: t("f.title.ph") }), language: select(langOptions(), LANG === "id" ? "id" : "en"),
    format: select([["webtoon", "Webtoon"], ["page", "Manga / " + t("sc.page").toLowerCase()]], "webtoon"), type: select(TYPES, TYPES_DEFAULT) };
  async function createComic(extra) {
    const r = await api("POST", "projects", { title: f.title.value, language: f.language.value, format: f.format.value, type: f.type.value, ...(extra || {}) });
    return r.slug;
  }
  const go = (slug, tab) => (location.hash = `#/p/${encodeURIComponent(slug)}/c/1/${tab}`);
  const basic = el("div", { class: "fields" }, field(t("f.title"), f.title), field(t("f.language"), f.language), field(t("f.format"), f.format), field(t("f.type"), f.type));
  let main = [];

  if (mode === "new") {
    main = [el("div", { class: "card" }, el("h2", {}, t("ft.aboutComic")), basic, el("div", { class: "spacer" }),
      el("button", { class: "big", onclick: safe(async () => {
        if (!f.title.value.trim()) throw new Error(t("ft.needTitle"));
        const slug = await createComic();
        await api("POST", `projects/${slug}/chapters`, { number: 1, title: "", pages: 1 });
        go(slug, "script");
      }) }, t("ft.new.go")))];
  }
  if (mode === "ai") {
    const idea = el("textarea", { placeholder: t("home.ai.ph"), rows: 6 }), pages = el("input", { type: "number", value: 3, min: 1 });
    main = [aiStatus(),
      el("div", { class: "card" }, el("h2", {}, t("sc.idea")), idea, el("div", { class: "fields" }, field(t("sc.pagesN"), pages))),
      el("div", { class: "card" }, el("h2", {}, t("ft.aboutComic")), basic),
      el("button", { class: "big", onclick: safe(async (ev) => {
        if (!(INFO.auto || {}).llm) { location.hash = "#/ai"; return; }
        if (!idea.value.trim()) throw new Error(t("ft.needIdea"));
        if (!f.title.value.trim()) f.title.value = idea.value.trim().split(/\s+/).slice(0, 5).join(" ");
        ev.currentTarget.disabled = true;
        const slug = await createComic({ synopsis: idea.value });
        await api("POST", `projects/${slug}/chapters`, { number: 1, title: "", pages: 1 });
        go(slug, "script");
        await runJob(slug, 1, "script", { idea: idea.value, pages: pages.value }, () => route());
      }) }, "✨ " + t("sc.write"))];
  }
  if (mode === "own") {
    let files = [];
    const list = el("div", { class: "file-list muted small" }, t("ft.noFiles"));
    main = [el("div", { class: "card drop" }, el("div", { class: "drop-icon" }, "🖼️"), el("h2", {}, t("home.own.files")),
        filePicker("image/*", true, (fs) => { files = fs.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
          list.replaceChildren(`${files.length} ${t("home.files")}: `, files.slice(0, 6).map((x) => x.name).join(", ") + (files.length > 6 ? " …" : "")); }, "＋ " + t("ft.pickImages")), list),
      el("div", { class: "card" }, el("h2", {}, t("ft.aboutComic")), basic),
      el("button", { class: "big", onclick: safe(async (ev) => {
        if (!files.length) throw new Error(t("home.needFiles"));
        if (!f.title.value.trim()) throw new Error(t("ft.needTitle"));
        ev.currentTarget.disabled = true;
        const slug = await createComic();
        await api("POST", `projects/${slug}/chapters`, { number: 1, title: "", pages: 1 });
        const data = (await api("GET", `projects/${slug}/chapters/1`)).data;
        data.pages = files.map(() => ({ layout: [1], panels: [{ description: "", balloons: [] }] }));
        const C = await api("PUT", `projects/${slug}/chapters/1`, data);
        const ids = C.data.pages.map((p) => p.panels[0].id);
        for (let k = 0; k < files.length; k++) await upload(`projects/${slug}/chapters/1/panels/${ids[k]}/image`, files[k]);
        go(slug, "script");
      }) }, t("ft.own.go"))];
  }
  if (mode === "translate") {
    let files = [];
    const to = select(langOptions(), LANG === "id" ? "id" : "en");
    const link = el("input", { class: "big-input", placeholder: t("lk.ph"), type: "url" });
    const more = el("textarea", { placeholder: t("ft.moreLinks"), rows: 3 });
    const list = el("div", { class: "file-list muted small" }, t("ft.noFiles"));
    f.language.value = "ko";
    const start = safe(async (ev) => {
      const links = [link.value, more.value].join("\n");
      const hasLinks = /https?:\/\//.test(links);
      if (!files.length && !hasLinks) throw new Error(t("lk.need"));
      if (ev && ev.currentTarget) ev.currentTarget.disabled = true;
      const autoTitle = !f.title.value.trim();
      if (autoTitle) f.title.value = hasLinks ? (new URL(links.match(/https?:\/\/\S+/)[0]).hostname + " · " + t("lk.untitled")) : (files[0].name.replace(/\.[^.]+$/, "") || t("lk.untitled"));
      const slug = await createComic();
      await api("POST", `projects/${slug}/chapters`, { number: 1, title: "", kind: "images", language: f.language.value });
      sessionStorage.setItem("c69to", to.value);
      for (const file of files) await upload(`projects/${slug}/chapters/1/page-image`, file);
      if (hasLinks && !files.length) {
        const { job } = await api("POST", `projects/${slug}/chapters/1/run`, { action: "translate_link", params: { links, to: to.value, from: f.language.value, auto_title: autoTitle } });
        sessionStorage.setItem(`c69flow-${slug}-1`, job);
        go(slug, "translate");
      } else if (hasLinks) {
        go(slug, "pages");
        const { job } = await api("POST", `projects/${slug}/chapters/1/pages-from-links`, { links });
        watchJob(job, () => go(slug, "translate"), t("lk.fromLink"), () => route());
      } else go(slug, "translate");
    });
    link.onkeydown = (e) => { if (e.key === "Enter") start(e); };
    main = [aiStatus(),
      el("div", { class: "card link-card" }, el("h2", {}, "🔗 " + t("ft.tr.link")), el("p", { class: "muted" }, t("lk.d")),
        el("div", { class: "link-row" }, link, el("button", { class: "big", onclick: start }, t("ft.tr.go"))),
        el("div", { class: "fields", style: "margin-top:6px" }, field(t("tr.from"), f.language), field(t("tr.to"), to)),
        el("details", {}, el("summary", {}, t("ft.more")), more, el("div", { class: "fields" }, field(t("f.title"), f.title), field(t("f.type"), f.type)))),
      el("div", { class: "or" }, t("ft.or")),
      el("div", { class: "card drop" }, el("div", { class: "drop-icon" }, "📁"), el("h2", {}, t("lk.fromFile")), el("p", { class: "muted small" }, t("home.tr.files")),
        filePicker("image/*,.zip,.cbz", true, (fs) => { files = fs.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
          list.replaceChildren(`${files.length} ${t("home.files")}: `, files.slice(0, 6).map((x) => x.name).join(", ") + (files.length > 6 ? " …" : "")); }, "＋ " + t("ft.pickFiles")), list,
        el("div", { class: "spacer" }), el("button", { class: "ghost", onclick: start }, t("ft.tr.files"))),
      el("p", { class: "muted small" }, t("lk.rights"))];
  }

  const how = [1, 2, 3, 4].map((i) => t(`ft.${mode}.h${i}`)).filter((x) => !x.startsWith("ft."));
  $app().replaceChildren(
    el("div", { class: "crumbs" }, el("a", { href: "#/" }, "← " + t("nav.home"))),
    el("div", { class: "feat-head" }, el("span", { class: "feat-icon" }, icon), el("div", {}, el("h1", {}, t("home." + mode)), el("p", { class: "muted" }, t("home." + mode + ".d")))),
    el("div", { class: "feat-layout" }, el("div", { class: "feat-main" }, ...main),
      el("aside", { class: "card how" }, el("h3", {}, t("ft.how")), el("ol", {}, ...how.map((h) => el("li", {}, h))))));
}

function comicGrid(list, withAdd) {
  return el("div", { class: "grid" }, ...list.map((p) =>
    el("a", { class: "comic-card", href: `#/p/${encodeURIComponent(p.slug)}/chapters` },
      el("div", { class: "cover", style: p.cover ? `background-image:url('${fileUrl(p.slug, p.cover, 1)}')` : "" }, p.cover ? "" : (p.title || "?").trim()[0].toUpperCase()),
      el("div", { class: "meta" }, el("b", {}, p.title), el("div", { class: "small muted" },
        el("span", { class: "tag " + p.type }, p.type), `${p.chapters} ${t("chapters")}`)))),
    withAdd ? el("a", { class: "comic-card add", href: "#/new" }, el("span", { style: "font-size:2rem" }, "＋"), t("home.newBtn")) : null);
}

async function viewComics() {
  const { projects } = await api("GET", "projects");
  $app().replaceChildren(el("h1", {}, t("nav.comics")), el("p", { class: "muted" }, t("comics.sub")),
    el("div", { class: "spacer" }), comicGrid(projects, true));
}

// ---------------- project ----------------
function tabs(base, items, cur) {
  return el("div", { class: "tabs" }, items.map(([k, label]) => el("a", { href: `${base}/${k}`, class: k === cur ? "on" : "" }, label)));
}
async function viewProject(slug, tab) {
  const P = await api("GET", "projects/" + encodeURIComponent(slug));
  const d = P.data;
  const base = `#/p/${encodeURIComponent(slug)}`;
  const body = el("div");
  $app().replaceChildren(el("div", { class: "crumbs" }, el("a", { href: "#/comics" }, "← " + t("nav.comics"))),
    el("div", { class: "proj-head" },
      el("div", { class: "proj-cover", style: d.cover ? `background-image:url('${fileUrl(slug, d.cover, 1)}')` : "" }, d.cover ? "" : (d.title || "?").trim()[0].toUpperCase()),
      el("div", { class: "grow" }, el("h1", {}, d.title),
        el("div", { class: "muted small" }, el("span", { class: "tag " + d.type }, d.type || ""), `${P.chapters.length} ${t("chapters")} · ${(d.format || "webtoon")} · ${d.language || ""}`)),
      el("button", { class: "danger small", onclick: safe(async () => {
        if (!confirm(t("del.comic").replace("{x}", d.title))) return;
        await api("DELETE", "projects/" + encodeURIComponent(slug)); toast(t("del.done")); location.hash = "#/comics";
      }) }, "🗑 " + t("del.comicBtn"))),
    el("div", { class: "seg" }, [["chapters", t("tab.chapters")], ["characters", t("tab.characters")], ["info", t("tab.info")]].map(([k, label]) =>
      el("a", { href: `${base}/${k}`, class: k === tab ? "on" : "" }, label))), body);

  if (tab === "info") {
    const f = {};
    const inp = (k, ph) => (f[k] = el("input", { value: d[k] ?? "", placeholder: ph || "" }));
    const area = (k) => (f[k] = el("textarea", { value: d[k] ?? "" }));
    const cover = el("img", { class: "ref", style: "width:150px;height:200px", src: d.cover ? fileUrl(slug, d.cover) : "", alt: "" });
    body.append(el("div", { class: "card" },
      el("div", { class: "row", style: "align-items:flex-start" },
        el("div", {}, el("label", {}, t("f.cover")), cover, el("div", { class: "spacer" }),
          filePicker("image/*", false, safe(async ([file]) => { const r = await upload(`projects/${slug}/cover`, file); cover.src = fileUrl(slug, r.cover); toast(t("saved")); }))),
        el("div", { class: "grow" }, el("div", { class: "fields" },
          field(t("f.title"), inp("title")), field(t("f.alt"), inp("alt")), field(t("f.slug"), inp("id")),
          field(t("f.type"), (f.type = select(TYPES, d.type))), field(t("f.status"), (f.status = select(STATUSES, d.status))),
          field(t("f.author"), inp("author")), field(t("f.artist"), inp("artist")),
          field(t("f.language"), (f.language = select(langOptions(), d.language))),
          field(t("f.format"), (f.format = select([["webtoon", "Webtoon"], ["page", LANG === "id" ? "Halaman (gaya manga)" : "Pages (manga style)"]], d.format))),
          field(t("f.imageProvider"), (f.image_provider = providerSelect("image", d.image_provider === "placeholder" ? "" : d.image_provider)))),
          field(t("f.genres"), (f.genres = el("input", { value: (d.genres || []).join(", "), placeholder: "Action, Fantasy, Romance" }))),
          field(t("f.synopsis"), area("synopsis")), field(t("f.style"), area("style")), field(t("f.negative"), inp("negative")),
          el("label", { class: "check" }, (f.uppercase = el("input", { type: "checkbox", checked: d.uppercase })), t("f.uppercase")))),
      el("div", { class: "sticky-save" }, el("button", { onclick: safe(async () => {
        const out = {};
        for (const [k, n] of Object.entries(f)) out[k] = n.type === "checkbox" ? n.checked : n.value;
        out.genres = out.genres.split(",").map((s) => s.trim()).filter(Boolean);
        await api("PUT", "projects/" + slug, out); toast(t("saved"));
      }) }, t("save")))));
  }

  if (tab === "characters") {
    const chars = d.characters || {};
    const list = el("div", { class: "grid wide" });
    for (const [cid, c] of Object.entries(chars)) {
      const name = el("input", { value: c.name || "" }), desc = el("textarea", { value: c.description || "" });
      const img = el("img", { class: "ref", src: (c.refs || [])[0] ? fileUrl(slug, c.refs[0]) : "", alt: "" });
      list.append(el("div", { class: "card sub" },
        el("div", { class: "row", style: "align-items:flex-start" }, img,
          el("div", { class: "grow" }, el("b", {}, cid), field(t("char.name"), name), field(t("char.desc"), desc))),
        el("div", { class: "row", style: "margin-top:10px" },
          el("button", { class: "small", onclick: safe(async () => { await api("POST", `projects/${slug}/characters/${cid}`, { name: name.value, description: desc.value }); toast(t("saved")); }) }, t("save")),
          filePicker("image/*", false, safe(async ([file]) => { const r = await upload(`projects/${slug}/characters/${cid}/ref`, file); img.src = fileUrl(slug, r.ref); }), t("char.ref")),
          el("button", { class: "ghost small", onclick: safe(async () => {
            await api("POST", `projects/${slug}/characters/${cid}`, { name: name.value, description: desc.value });
            const { job } = await api("POST", `projects/${slug}/characters/${cid}/generate`, {});
            watchJob(job, (ref) => (img.src = fileUrl(slug, ref)), t("char.gen"));
          }) }, t("char.gen")),
          el("button", { class: "danger small", onclick: safe(async () => { if (confirm(t("delete") + " " + cid + "?")) { await api("DELETE", `projects/${slug}/characters/${cid}`); route(); } }) }, t("delete")))));
    }
    const nid = el("input", { placeholder: "rina" }), nname = el("input", { placeholder: "Rina" }), ndesc = el("textarea", { placeholder: "17 tahun, rambut hitam pendek, syal merah" });
    body.append(Object.keys(chars).length ? list : el("p", { class: "muted" }, t("char.none")),
      el("div", { class: "card" }, el("h2", {}, t("char.add")),
        el("div", { class: "fields" }, field(t("char.id"), nid), field(t("char.name"), nname)), field(t("char.desc"), ndesc), el("div", { class: "spacer" }),
        el("button", { onclick: safe(async () => {
          const id = nid.value.trim().toLowerCase().replace(/\s+/g, "-");
          await api("POST", `projects/${slug}/characters/${encodeURIComponent(id)}`, { name: nname.value || id, description: ndesc.value }); route();
        }) }, t("create"))));
  }

  if (tab === "chapters") {
    const next = Math.floor(Math.max(0, ...P.chapters.map((c) => Number(c.number)))) + 1;
    const num = el("input", { type: "number", step: "0.1", value: next }), title = el("input"), pages = el("input", { type: "number", value: 3, min: 1 });
    const kind = select([["script", t("ch.kind.script")], ["images", t("ch.kind.images")]], "script");
    body.append(
      el("div", { class: "card", style: "padding:0" }, P.chapters.length ? P.chapters.map((c) =>
        el("div", { class: "list-item" },
          el("a", { class: "grow row", href: `${base}/c/${c.number}` }, el("span", { class: "ch-num" }, String(c.number)),
            el("div", { class: "grow" }, el("b", {}, "Chapter " + c.number), el("div", { class: "small muted" }, c.title || "")),
            el("span", { class: "small muted" }, `${c.pages} ${t("sc.page").toLowerCase()}${c.kind === "images" ? " · " + t("ch.kindImages") : ""}`)),
          el("a", { class: "btn small", href: `${base}/c/${c.number}` }, t("ch.open")),
          el("button", { class: "danger small", title: t("delete"), onclick: safe(async () => {
            if (!confirm(t("del.chapter").replace("{x}", c.number))) return;
            await api("DELETE", `projects/${slug}/chapters/${c.number}`); toast(t("del.done")); route();
          }) }, "🗑"))) : el("p", { class: "muted", style: "padding:14px" }, t("ch.empty"))),
      el("div", { class: "card" }, el("h2", {}, t("ch.new")),
        el("div", { class: "fields" }, field(t("ch.number"), num), field(t("sc.chTitle"), title), field(t("ch.pages"), pages)),
        field(t("ch.kind"), kind), el("div", { class: "spacer" }),
        el("button", { onclick: safe(async () => {
          const r = await api("POST", `projects/${slug}/chapters`, { number: num.value, title: title.value, pages: kind.value === "images" ? 0 : pages.value, kind: kind.value });
          location.hash = `${base}/c/${r.number}`;
        }) }, t("create"))));
  }
}

// ---------------- chapter ----------------
async function viewChapter(slug, num, tab) {
  const [P, C] = await Promise.all([api("GET", "projects/" + slug), api("GET", `projects/${slug}/chapters/${num}`)]);
  const isImages = C.data.kind === "images";
  tab = tab || (isImages ? "pages" : "script");
  const base = `#/p/${encodeURIComponent(slug)}/c/${num}`;
  const body = el("div");
  const steps = (isImages ? ["pages", "translate", "publish"] : ["script", "art", "preview", "translate", "publish"])
    .map((k, i) => [k, `${i + 1}. ${t("tab." + k)}`]);
  const idx = steps.findIndex(([k]) => k === tab);
  const next = steps[idx + 1];
  $app().replaceChildren(
    el("div", { class: "crumbs" }, el("a", { href: "#/comics" }, t("nav.comics")), " / ", el("a", { href: `#/p/${encodeURIComponent(slug)}/chapters` }, P.data.title)),
    el("div", { class: "row", style: "margin-bottom:22px" }, el("h1", { class: "grow", style: "margin:0" }, `Chapter ${C.data.number}${C.data.title ? " · " + C.data.title : ""}`),
      el("button", { class: "danger small", onclick: safe(async () => {
        if (!confirm(t("del.chapter").replace("{x}", C.data.number))) return;
        await api("DELETE", `projects/${slug}/chapters/${num}`); toast(t("del.done")); location.hash = `#/p/${encodeURIComponent(slug)}/chapters`;
      }) }, "🗑 " + t("del.chapterBtn"))),
    el("div", { class: "ch-layout" },
      el("nav", { class: "stepper" }, steps.map(([k], i) => el("a", { href: `${base}/${k}`, class: i === idx ? "on" : i < idx ? "done" : "" },
        el("span", { class: "sn" }, i < idx ? "✓" : String(i + 1)), el("span", { class: "sl" }, t("tab." + k))))),
      el("div", {},
        el("div", { class: "step-head" }, el("h2", {}, steps[idx] ? steps[idx][1] : ""), el("p", {}, t("step." + (isImages && tab === "translate" ? "translateImages" : tab)))),
        body,
        next ? el("div", { class: "next-step" }, el("a", { class: "btn big", href: `${base}/${next[0]}` }, `${t("step.next")}: ${next[1]} →`)) : null)));
  const ctx = { slug, num, P, C, body, base };
  ({ script: tabScript, art: tabArt, preview: tabPreview, translate: isImages ? tabTranslateImages : tabTranslate, publish: tabPublish, pages: tabPages }[tab] || tabScript)(ctx);
}

function tabScript({ slug, num, P, C, body }) {
  const data = JSON.parse(JSON.stringify(C.data));
  data.pages = data.pages || [];
  const chars = P.data.characters || {};
  const isPage = C.format === "page";
  const editor = el("div");

  const idea = el("textarea", { placeholder: "Rina menemukan pedang yang bisa bicara di pasar malam..." });
  const nPages = el("input", { type: "number", value: 3, min: 1 }), nPanels = el("input", { value: "3-5" });
  const prov = providerSelect("llm", "");
  body.append(el("details", { class: "card", open: data.pages.length === 0 || undefined },
    el("summary", {}, el("b", {}, "✨ " + t("sc.ai"))),
    field(t("sc.idea"), idea), el("div", { class: "fields" }, field(t("sc.pagesN"), nPages), field(t("sc.panels"), nPanels), field(t("tr.provider"), prov)),
    el("div", { class: "spacer" }),
    el("button", { onclick: safe(async () => {
      if (data.pages.some((p) => (p.panels || []).some((x) => x.description && !x.description.startsWith("Describe"))) && !confirm(t("sc.overwrite"))) return;
      await runJob(slug, num, "script", { idea: idea.value, pages: nPages.value, panels: nPanels.value, provider: prov.value }, () => route());
    }) }, t("sc.write"))));

  const chTitle = el("input", { value: data.title || "", oninput: (e) => (data.title = e.target.value) });
  body.append(el("div", { class: "card" }, field(t("sc.chTitle"), chTitle)), editor);

  const move = (arr, i, d) => { const j = i + d; if (j < 0 || j >= arr.length) return; [arr[i], arr[j]] = [arr[j], arr[i]]; draw(); };
  let draw = function () {
    editor.replaceChildren(...data.pages.map((page, pi) => {
      page.panels = page.panels || [];
      return el("div", { class: "card page-card" },
        el("div", { class: "row" }, el("h2", { class: "grow", style: "margin:0" }, `${t("sc.page")} ${pi + 1}`),
          el("button", { class: "ghost small", onclick: () => move(data.pages, pi, -1) }, "↑"), el("button", { class: "ghost small", onclick: () => move(data.pages, pi, 1) }, "↓"),
          el("button", { class: "danger small", onclick: () => { if (confirm(t("delete") + "?")) { data.pages.splice(pi, 1); draw(); } } }, t("delete"))),
        isPage ? field(t("sc.layout"), el("input", { value: (page.layout || []).join(","), placeholder: "1,2", oninput: (e) => (page.layout = e.target.value.split(",").map((x) => parseInt(x)).filter((x) => x > 0)) })) : null,
        ...page.panels.map((pn, ki) => {
          pn.balloons = pn.balloons || [];
          const thumb = pn.id && C.panels[pn.id] && C.panels[pn.id].has_image ? el("img", { class: "ref", style: "width:72px;height:90px", src: fileUrl(slug, `chapters/${C.dir}/${pn.image}`, C.panels[pn.id].mtime) }) : null;
          return el("div", { class: "card sub panel-card", style: "margin-top:12px" },
            el("div", { class: "row" }, thumb, el("b", { class: "grow" }, `${t("sc.panel")} ${ki + 1}`, el("span", { class: "muted small" }, pn.id ? "  " + pn.id : "")),
              el("button", { class: "ghost small", onclick: () => move(page.panels, ki, -1) }, "↑"), el("button", { class: "ghost small", onclick: () => move(page.panels, ki, 1) }, "↓"),
              el("button", { class: "danger small", onclick: () => { page.panels.splice(ki, 1); draw(); } }, "✕")),
            field(t("sc.desc"), el("textarea", { value: pn.description || "", placeholder: t("sc.descPh"), oninput: (e) => (pn.description = e.target.value) })),
            el("div", { class: "fields" },
              field(t("sc.shot"), select(SHOTS.map((s) => [s, shotLabel(s)]), pn.shot, { onchange: (e) => (pn.shot = e.target.value || undefined) })),
              Object.keys(chars).length ? field(t("sc.chars"), el("div", {}, Object.entries(chars).map(([cid, c]) =>
                el("label", { class: "check" }, el("input", { type: "checkbox", checked: (pn.characters || []).includes(cid), onchange: (e) => {
                  pn.characters = (pn.characters || []).filter((x) => x !== cid); if (e.target.checked) pn.characters.push(cid);
                } }), c.name || cid)))) : null),
            ...pn.balloons.map((b, bi) => {
              const pos = el("details", {}, el("summary", {}, t("sc.pos")), el("div", { class: "fields" },
                field(t("sc.at"), el("input", { value: (b.at || []).join(","), placeholder: "0.3,0.2", oninput: (e) => (b.at = parsePair(e.target.value)) })),
                field(t("sc.tail"), el("input", { value: Array.isArray(b.tail) ? b.tail.join(",") : (b.tail || ""), placeholder: "0.4,0.7 / none", oninput: (e) => (b.tail = e.target.value.trim() === "none" ? "none" : parsePair(e.target.value)) }))));
              return el("div", {},
                el("div", { class: "balloon" },
                  select(BTYPES.map((x) => [x, t("b." + x)]), b.type || "speech", { onchange: (e) => (b.type = e.target.value) }),
                  Object.keys(chars).length ? select([["", t("sc.speaker") + ": -"], ...Object.entries(chars).map(([cid, c]) => [cid, c.name || cid])], b.speaker, { onchange: (e) => (b.speaker = e.target.value || undefined) }) : el("span"),
                  el("textarea", { value: b.text || "", placeholder: t("sc.text"), style: "min-height:42px", oninput: (e) => (b.text = e.target.value) }),
                  el("button", { class: "danger small", onclick: () => { pn.balloons.splice(bi, 1); draw(); } }, "✕")), pos);
            }),
            el("div", { class: "spacer" }),
            el("button", { class: "ghost small", onclick: () => { pn.balloons.push({ type: "speech", text: "" }); draw(); } }, t("sc.addBalloon")));
        }),
        el("div", { class: "spacer" }),
        el("button", { class: "ghost small", onclick: () => { page.panels.push({ description: "", characters: [], balloons: [] }); draw(); } }, t("sc.addPanel")));
    }), el("button", { class: "ghost", onclick: () => { data.pages.push({ layout: isPage ? [1, 2] : undefined, panels: [{ description: "", balloons: [] }] }); draw(); } }, t("sc.addPage")));
  }
  // every change is saved by itself a moment later, so nothing is lost when moving to the next step
  const status = el("span", { class: "muted small" });
  let timer = null, first = true;
  const autosave = () => {
    clearTimeout(timer);
    status.textContent = t("sc.unsaved");
    timer = setTimeout(async () => {
      try { const r = await api("PUT", `projects/${slug}/chapters/${num}`, data); Object.assign(C, r); status.textContent = "✓ " + t("sc.autosaved"); }
      catch (e) { status.textContent = e.message; }
    }, 900);
  };
  const drawOnly = draw;
  draw = () => { drawOnly(); if (!first) autosave(); };
  editor.addEventListener("input", autosave); editor.addEventListener("change", autosave); chTitle.addEventListener("input", autosave);
  drawOnly(); first = false;
  body.append(el("div", { class: "sticky-save" }, status, el("button", { onclick: safe(async () => {
    clearTimeout(timer);
    const r = await api("PUT", `projects/${slug}/chapters/${num}`, data);
    Object.assign(C, r); Object.assign(data, JSON.parse(JSON.stringify(r.data))); drawOnly(); status.textContent = "✓ " + t("sc.autosaved"); toast(t("saved"));
  }) }, t("save"))));
}

async function tabArt({ slug, num, P, C, body }) {
  const prompts = await api("GET", `projects/${slug}/chapters/${num}/prompts`).catch(() => ({}));
  const prov = providerSelect("image", P.data.image_provider === "placeholder" ? "" : P.data.image_provider);
  const grid = el("div", { class: "grid" });
  const panels = [];
  (C.data.pages || []).forEach((pg, pi) => (pg.panels || []).forEach((pn, ki) => panels.push({ pn, label: `${pi + 1}.${ki + 1}` })));
  const refresh = async () => { Object.assign(C, await api("GET", `projects/${slug}/chapters/${num}`)); draw(); };
  function draw() {
    grid.replaceChildren(...panels.map(({ pn, label }) => {
      const info = C.panels[pn.id] || {};
      const cur = (C.data.pages || []).flatMap((p) => p.panels || []).find((x) => x.id === pn.id) || pn;
      return el("div", { class: "card sub" },
        info.has_image ? el("img", { class: "thumb", src: fileUrl(slug, `chapters/${C.dir}/${cur.image}`, info.mtime) }) : el("div", { class: "thumb empty" }, t("art.none")),
        el("div", { class: "row", style: "margin:8px 0" }, el("b", {}, label), el("span", { class: "small muted grow" }, cur.source ? t("src." + cur.source) : "")),
        el("div", { class: "small muted", style: "max-height:4.5em;overflow:hidden" }, pn.description || ""),
        el("div", { class: "btn-row" },
          el("button", { class: "small", onclick: safe(() => runJob(slug, num, "generate", { provider: prov.value, ids: [pn.id], force: true }, refresh)) }, info.has_image ? t("art.regen") : t("art.gen")),
          filePicker("image/*", false, safe(async ([file]) => { Object.assign(C, await upload(`projects/${slug}/chapters/${num}/panels/${pn.id}/image`, file)); draw(); }), t("art.file")),
          el("button", { class: "ghost small", onclick: safe(async () => {
            const url = prompt(t("art.urlAsk")); if (!url) return;
            Object.assign(C, await api("POST", `projects/${slug}/chapters/${num}/panels/${pn.id}/image`, { url })); draw();
          }) }, t("art.url"))),
        prompts[pn.id] ? el("details", {}, el("summary", {}, t("art.prompt")), el("div", { class: "small muted" }, prompts[pn.id])) : null);
    }));
  }
  if (!panels.length || panels.some(({ pn }) => !pn.id)) body.append(el("div", { class: "hint" }, t("art.saveFirst")));
  if (!INFO.auto || !INFO.auto.image || INFO.auto.image === "placeholder")
    body.append(el("div", { class: "hint warn" }, t("art.onlyGrey"), " ", el("a", { href: "#/settings" }, t("nav.settings") + " →")));
  draw();
  body.append(el("div", { class: "card row" }, field(t("art.provider"), prov),
    el("div", { style: "align-self:flex-end" }, el("button", { onclick: safe(() => runJob(slug, num, "generate", { provider: prov.value }, refresh)) }, t("art.genAll")))), grid);
}

function langSelect(C, includeOriginal) {
  const opts = [];
  if (includeOriginal) opts.push([C.language, `${LANGS[C.language] || C.language} (${t("original")})`]);
  for (const l of new Set([...C.translations, ...Object.keys(C.rendered)])) if (l !== C.language) opts.push([l, LANGS[l] || l]);
  return select(opts, C.language);
}

function tabPreview({ slug, num, C, body }) {
  const lang = langSelect(C, true);
  const out = el("div", { class: "preview" });
  const show = (paths) => out.replaceChildren(...(paths || []).map((p) => el("img", { src: fileUrl(slug, p) })));
  lang.onchange = () => (C.rendered[lang.value] ? show(C.rendered[lang.value]) : out.replaceChildren(el("p", { class: "muted" }, t("pv.none"))));
  body.append(el("div", { class: "card row" }, field(t("pv.lang"), lang),
    el("div", { style: "align-self:flex-end" }, el("button", { onclick: safe(() => runJob(slug, num, "render", { lang: lang.value }, show)) }, t("pv.render")))), out);
  lang.onchange();
  if (!C.rendered[lang.value] && Object.keys(C.panels || {}).length) runJob(slug, num, "render", { lang: lang.value }, show).catch(() => {});
}

function tabTranslate({ slug, num, C, body }) {
  const to = select(langOptions().filter(([v]) => v !== C.language), C.translations[0] || (C.language === "en" ? "id" : "en"));
  const prov = providerSelect("llm", "");
  const table = el("div");
  const balloons = (C.data.pages || []).flatMap((p) => (p.panels || []).flatMap((pn) => pn.balloons || [])).filter((b) => String(b.text || "").trim());
  async function load() {
    const { items } = await api("GET", `projects/${slug}/chapters/${num}/i18n/${to.value}`);
    const inputs = {};
    const rows = [["_title", C.data.title || ""], ...balloons.map((b) => [b.id, b.text])].filter(([, s]) => s);
    table.replaceChildren(el("div", { class: "card" }, el("h2", {}, t("tr.edit")),
      Object.keys(items).length ? null : el("p", { class: "muted" }, t("tr.none")),
      el("table", {}, el("tr", {}, el("th", {}, t("tr.src")), el("th", {}, t("tr.dst"))),
        rows.map(([id, src]) => el("tr", {}, el("td", { style: "width:45%" }, src), el("td", {}, (inputs[id] = el("textarea", { value: items[id] || "", style: "min-height:42px" })))))),
      el("div", { class: "sticky-save" }, el("button", { onclick: safe(async () => {
        const out = {}; for (const [k, n] of Object.entries(inputs)) out[k] = n.value;
        await api("PUT", `projects/${slug}/chapters/${num}/i18n/${to.value}`, out);
        await runJob(slug, num, "render", { lang: to.value }, () => toast(t("saved")));
      }) }, t("tr.saveRender")))));
  }
  to.onchange = safe(load);
  body.append(el("div", { class: "card row" }, field(t("tr.to"), to), field(t("tr.provider"), prov),
    el("div", { style: "align-self:flex-end" }, el("button", { onclick: safe(() => runJob(slug, num, "translate_script", { to: to.value, provider: prov.value }, load)) }, t("tr.auto")))), table);
  load().catch((e) => toast(e.message, true));
}

// Job logs are written in English (they also go to the terminal); show them in the person's language.
const LOG_ID = [
  [/^Opening the page in a hidden browser/, () => "Membuka halaman di browser tersembunyi…"],
  [/^Opening /, () => "Membuka halaman…"],
  [/web page: (\d+) pictures/, (m) => `Mengunduh ${m[1]} gambar dari halaman…`],
  [/kept (\d+) comic pages/, (m) => `Dapat ${m[1]} halaman komik`],
  [/archive: (\d+) images/, (m) => `Dapat ${m[1]} gambar dari file ZIP/CBZ`],
  [/no pictures in the page source/, () => "Situs memuat gambar lewat JavaScript, membuka browser tersembunyi…"],
  [/refused a plain download/, () => "Situs menolak unduhan biasa, mencoba lewat browser tersembunyi…"],
  [/hidden browser (not available|failed)/, () => "Browser tersembunyi tidak bisa dipakai"],
  [/browser found (\d+) comic pages/, (m) => `Dapat ${m[1]} halaman komik`],
  [/security check/, () => "Situs meminta pemeriksaan keamanan: jendela browser dibuka, centang kotaknya bila diminta"],
  [/^Downloading a browser/, () => "Mengunduh browser untuk membaca halaman (sekali saja, ±150 MB)…"],
  [/^Installing the page reader/, () => "Memasang pembaca halaman (sekali saja)…"],
  [/^Installing the local detector/, () => "Memasang detektor lokal (sekali saja)…"],
  [/^Installed\.?$/, () => "Terpasang"],
  [/^Downloading the detector model/, () => "Mengunduh model detektor (sekali saja, ±45 MB)…"],
  [/^Local detector not available/, () => "Detektor lokal belum bisa dipakai, memakai AI vision"],
  [/^Local detector failed on (\S+)/, (m) => `Detektor lokal gagal di ${m[1]}, memakai AI vision`],
  [/^Reading (\d+) page\(s\): (\d+) AI call/, (m) => `Membaca ${m[1]} halaman (${m[2]} panggilan AI)…`],
  [/^Read (\d+) of (\d+) parts/, (m) => `Sudah dibaca ${m[1]} dari ${m[2]} bagian`],
  [/^AI usage: (\d+) call\(s\)(?:, ([\d,]+) tokens in, ([\d,]+) tokens out)?/, (m) => `Pemakaian AI: ${m[1]} panggilan` + (m[2] ? `, ${m[2]} token masuk, ${m[3]} token keluar` : "")],
  [/^Translated (\d+) text/, (m) => `${m[1]} teks diterjemahkan`],
  [/^\[typeset\] (\S+)/, (m) => `Menulis terjemahan di ${m[1]}`],
  [/^Rendered (\d+) page/, (m) => `${m[1]} halaman selesai dibuat`],
  [/^Rendered translated pages/, () => "Halaman terjemahan selesai dibuat"],
  [/^Writing the script/, () => "Menulis naskah…"],
  [/^Translating to/, () => "Menerjemahkan…"],
  [/^Done: /, () => "Selesai"],
  [/^\$ /, () => "Memasang…"],
];
function logLine(l) {
  if (LANG !== "id") return l;
  const line = (l || "").trim();
  for (const [re, fn] of LOG_ID) { const m = re.exec(line); if (m) return fn(m); }
  return null;
}

function flowCard(jobId, onDone) {
  const names = [t("fl.s1"), t("fl.s2"), t("fl.s3"), t("fl.s4")];
  const box = el("div", { class: "card flow" });
  const tick = async () => {
    let j;
    try { j = await api("GET", "jobs/" + jobId); } catch (e) { j = { status: "error", error: e.message, log: [] }; }
    if (j.status === "missing") { box.remove(); return onDone(false); }
    const steps = (j.log || []).map((l) => (l.match(/^STEP (\d)\/4/) || [])[1]).filter(Boolean);
    const cur = j.status === "done" ? 5 : Number(steps[steps.length - 1] || 1);
    const last = (j.log || []).filter((l) => !/^STEP/.test(l)).map(logLine).filter(Boolean).slice(-1)[0] || "";
    box.replaceChildren(...[el("h2", {}, j.status === "done" ? "✓ " + t("fl.done") : j.status === "error" ? t("fl.failed") : t("fl.title")),
      el("div", { class: "flow-steps" }, ...names.map((nm, i) => {
        const k = i + 1, state = k < cur ? "done" : k === cur ? (j.status === "error" ? "err" : "on") : "";
        return el("div", { class: "flow-step " + state }, el("span", { class: "sn" }, state === "done" ? "✓" : state === "on" ? el("span", { class: "spin" }) : state === "err" ? "!" : String(k)), nm);
      })),
      j.status === "running" ? el("p", { class: "muted small" }, last) : null,
      j.status === "error" ? el("div", { class: "hint warn" }, friendlyError(j.error) || j.error,
        linkErr(j.error) ? null : el("div", { class: "small muted" }, j.error)) : null].filter(Boolean));
    if (j.status === "running") return setTimeout(tick, 1200);
    onDone(j.status === "done");
  };
  tick();
  return box;
}

function tabTranslateImages({ slug, num, C, body }) {
  const to = select(langOptions().filter(([v]) => v !== C.language), sessionStorage.getItem("c69to") || C.translations[0] || Object.keys(C.rendered).find((l) => l !== C.language) || "id");
  const from = select(langOptions(), C.language);
  const prov = providerSelect("llm", "");
  const det = select([["llm", t("tr.det.llm")], ["local", t("tr.det.local")]], "llm");
  const rtl = el("input", { type: "checkbox" });
  const area = el("div");
  async function load() {
    const { pages } = await api("GET", `projects/${slug}/chapters/${num}/regions/${to.value}`);
    const fresh = await api("GET", `projects/${slug}/chapters/${num}`);
    const outs = fresh.rendered[to.value] || [];
    if (!pages.length) return area.replaceChildren();
    area.replaceChildren(el("div", { class: "card" }, el("h2", {}, t("tr.regions")),
      ...pages.map((pg) => el("div", { class: "card sub" }, el("b", {}, pg.image),
        el("table", {}, pg.regions.map((r) => el("tr", {}, el("td", { style: "width:45%" }, r.text),
          el("td", {}, el("textarea", { value: r.translation || "", style: "min-height:42px", oninput: (e) => (r.translation = e.target.value) }))))))),
      el("div", { class: "sticky-save" }, el("button", { onclick: safe(async () => {
        await api("PUT", `projects/${slug}/chapters/${num}/regions/${to.value}`, { pages });
        await runJob(slug, num, "translate_images", { to: to.value, typeset_only: true }, load);
      }) }, t("tr.retypeset")))),
      el("h2", {}, t("tr.result")), el("div", { class: "preview" }, outs.map((p) => el("img", { src: fileUrl(slug, p) }))));
  }
  to.onchange = safe(load);
  const flowKey = `c69flow-${slug}-${num}`;
  const flowJob = sessionStorage.getItem(flowKey);
  if (flowJob) body.append(flowCard(flowJob, (ok) => { sessionStorage.removeItem(flowKey); if (ok) { toast(t("fl.done")); route(); } }));
  body.append(el("div", { class: "card" }, el("div", { class: "fields" }, field(t("tr.from"), from), field(t("tr.to"), to), field(t("tr.provider"), prov), field(t("tr.detector"), det)),
    el("label", { class: "check" }, rtl, t("tr.rtl")), el("div", { class: "spacer" }),
    el("button", { onclick: safe(() => runJob(slug, num, "translate_images", { to: to.value, from: from.value, provider: prov.value, detector: det.value, rtl: rtl.checked }, load)) }, t("tr.images"))), area);
  load().catch((e) => toast(e.message, true));
}

function tabPages({ slug, num, C, body }) {
  const grid = el("div", { class: "grid" });
  function draw() {
    const pages = C.data.pages || [];
    grid.replaceChildren(...pages.map((pg, i) => {
      const pn = (pg.panels || [])[0] || {};
      return el("div", { class: "card sub" }, pn.image ? el("img", { class: "thumb", src: fileUrl(slug, `chapters/${C.dir}/${pn.image}`, (C.panels[pn.id] || {}).mtime) }) : el("div", { class: "thumb empty" }, "?"),
        el("div", { class: "row", style: "margin-top:8px" }, el("b", { class: "grow" }, `${t("sc.page")} ${i + 1}`),
          el("button", { class: "danger small", onclick: safe(async () => {
            if (!confirm(t("delete") + "?")) return;
            const data = JSON.parse(JSON.stringify(C.data)); data.pages.splice(i, 1);
            Object.assign(C, await api("PUT", `projects/${slug}/chapters/${num}`, data)); draw();
          }) }, "✕")));
    }));
    if (!pages.length) grid.replaceChildren(el("p", { class: "muted" }, t("pg.none")));
  }
  draw();
  const links = el("textarea", { placeholder: t("lk.ph"), rows: 3 });
  const reload = async () => { Object.assign(C, await api("GET", `projects/${slug}/chapters/${num}`)); draw(); };
  body.append(el("div", { class: "fields", style: "grid-template-columns:repeat(auto-fit,minmax(320px,1fr))" },
    el("div", { class: "card" }, el("h3", {}, "📁 " + t("lk.fromFile")), el("p", { class: "muted small" }, t("pg.add")),
      filePicker("image/*,.zip,.cbz", true, safe(async (files) => {
        files.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true }));
        for (const f of files) { Object.assign(C, await upload(`projects/${slug}/chapters/${num}/page-image`, f)); draw(); }
        toast(t("saved"));
      }), "＋ " + t("upload"))),
    el("div", { class: "card" }, el("h3", {}, "🔗 " + t("lk.fromLink")), el("p", { class: "muted small" }, t("lk.d")), links,
      el("div", { class: "spacer" }),
      el("button", { onclick: safe(async (ev) => {
        const btn = ev.currentTarget; btn.disabled = true;
        const { job } = await api("POST", `projects/${slug}/chapters/${num}/pages-from-links`, { links: links.value });
        watchJob(job, async (r) => { btn.disabled = false; links.value = ""; toast(`${r.added} ${t("lk.added")}`); await reload(); }, t("lk.fromLink"), () => { btn.disabled = false; });
      }) }, "⬇ " + t("lk.go")))),
    el("p", { class: "muted small" }, t("lk.rights")), grid);
}

function tabPublish({ slug, num, P, C, body }) {
  const dlLang = langSelect(C, true);
  const dl = (kind) => safe(async (ev) => {
    const btn = ev.currentTarget; btn.disabled = true; toast(t("dl.preparing"));
    try {
      const r = await fetch(`/api/projects/${encodeURIComponent(slug)}/chapters/${num}/download?as=${kind}&lang=${encodeURIComponent(dlLang.value)}`);
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
      const name = (/filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "") || [])[1] || "comic";
      const url = URL.createObjectURL(await r.blob());
      const a = el("a", { href: url, download: name }); document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } finally { btn.disabled = false; }
  });
  body.append(el("div", { class: "card" }, el("h2", {}, "⬇ " + t("dl.title")), el("p", { class: "muted small" }, t("dl.hint")),
    el("div", { class: "fields" }, field(t("pv.lang"), dlLang)), el("div", { class: "spacer" }),
    el("div", { class: "row" },
      el("button", { onclick: dl("zip") }, t("dl.zip")), el("button", { class: "ghost", onclick: dl("zip-jpg") }, t("dl.zipjpg")),
      el("button", { class: "ghost", onclick: dl("cbz") }, "CBZ"), el("button", { class: "ghost", onclick: dl("pdf") }, "PDF"))));
  body.append(el("h2", { style: "margin-top:24px" }, "🚀 " + t("pub.title")));
  const target = select(INFO.targets.map((x) => [x, t("tgt." + x) !== "tgt." + x ? t("tgt." + x) : x]), (P.data.publish || {}).target || "mangaters");
  const lang = langSelect(C, true);
  const opts = {};
  const box = (k) => el("label", { class: "check" }, (opts[k] = el("input", { type: "checkbox", checked: k === "dry_run" })), t({ dry_run: "pub.dry", replace: "pub.replace", draft: "pub.draft", cover: "pub.cover", update_meta: "pub.meta" }[k]));
  const result = el("div");
  body.append(el("div", { class: "card" }, el("div", { class: "hint" }, t("pub.hint")),
    el("div", { class: "fields" }, field(t("pub.target"), target), field(t("pub.lang"), lang)),
    el("div", {}, box("dry_run"), box("replace"), box("draft"), box("cover"), box("update_meta")), el("div", { class: "spacer" }),
    el("button", { onclick: safe(async () => {
      if (!opts.dry_run.checked && target.value === "mangaters" && !confirm(t("pub.confirm"))) return;
      const params = { target: target.value, lang: lang.value };
      for (const [k, n] of Object.entries(opts)) params[k] = n.checked;
      await runJob(slug, num, "publish", params, (where) => {
        result.replaceChildren(el("div", { class: "card" }, "✅ ", /^https?:/.test(where) ? el("a", { href: where, target: "_blank", rel: "noopener" }, where) : where));
      });
    }) }, t("pub.go"))), result);
}

// ---------------- settings ----------------
function updateCard() {
  const card = el("div", { class: "card" }, el("h2", {}, t("up.title")), el("p", { class: "muted" }, t("up.checking")));
  api("GET", "update").then((u) => {
    const status = u.newer ? el("p", {}, "✨ " + t("up.available").replace("{v}", u.latest).replace("{c}", u.current))
      : u.latest ? el("p", { class: "muted" }, t("up.latest").replace("{v}", u.current)) : el("p", { class: "muted" }, t("up.unknown"));
    const btn = el("button", { class: u.newer ? "" : "ghost", onclick: safe(async () => {
      btn.disabled = true;
      const { job } = await api("POST", "update");
      watchJob(job, async () => {
        await api("POST", "restart");
        toast(t("up.restarting"));
        setTimeout(() => location.reload(), 3500);
      }, t("up.title"));
    }) }, t("up.now"));
    card.replaceChildren(el("h2", {}, t("up.title")), status, btn);
  });
  return card;
}

async function viewSettings() {
  const S = await api("GET", "settings");
  const inputs = {};
  const secret = (k, label) => el("div", {}, el("label", {}, label, " · ", el("span", { class: S[k].set ? "ok" : "muted" }, S[k].set ? t("set.saved") : t("set.notset"))),
    el("div", { class: "row" }, (inputs[k] = el("input", { type: "password", class: "grow", placeholder: S[k].set ? "••••••••" : "", autocomplete: "off" })),
      S[k].set ? el("button", { class: "danger small", onclick: safe(async () => { await api("PUT", "settings", { [k]: "" }); route(); }) }, t("set.clear")) : null));
  const plain = (k, label, ph) => field(label, (inputs[k] = el("input", { value: S[k].value || "", placeholder: ph || "" })));
  const sel = (k, label, opts, kind) => {
    const auto = (INFO.auto || {})[kind];
    const first = auto && !S[k].value ? `${t("prov.auto")}: ${plabel(auto)}` : t("prov.auto");
    return field(label, (inputs[k] = select([["", first], ...opts], S[k].value)));
  };
  $app().replaceChildren(el("h1", {}, t("set.title")), updateCard(), el("div", { class: "hint" }, t("set.hint"), el("br"), t("set.folder") + ": ", el("code", {}, INFO.dir || "")),
    el("a", { class: "ai-now " + ((INFO.auto || {}).llm ? "on" : "off"), href: "#/ai", style: "color:var(--text)" }, el("span", { class: "big" }, "🤖"),
      el("div", { class: "grow" }, el("b", {}, t("nav.ai")), el("div", { class: "small muted" }, (INFO.auto || {}).llm ? plabel(INFO.auto.llm) : t("ai.now.off"))), el("span", {}, "→")),
    el("div", { class: "card" }, el("h2", {}, t("set.mangaters")), el("div", { class: "fields" },
      plain("MANGATERS_URL", t("set.url"), "https://"), secret("MANGATERS_API_KEY", "AGENT_API_KEY"))),
    el("details", { class: "card" }, el("summary", {}, t("set.advanced")), el("div", { class: "fields" },
      plain("OPENAI_BASE_URL", "OPENAI_BASE_URL", "https://api.openai.com/v1"), plain("COMIC69_OPENAI_MODEL", "COMIC69_OPENAI_MODEL", "gpt-5-mini"),
      plain("COMIC69_OPENAI_IMAGE_MODEL", "COMIC69_OPENAI_IMAGE_MODEL", "gpt-image-1.5"), plain("COMIC69_GEMINI_MODEL", "COMIC69_GEMINI_MODEL", "gemini-2.5-flash"),
      plain("COMIC69_GEMINI_IMAGE_MODEL", "COMIC69_GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"), plain("COMIC69_ANTHROPIC_MODEL", "COMIC69_ANTHROPIC_MODEL", "claude-sonnet-5-5"),
      plain("COMIC69_REPLICATE_MODEL", "COMIC69_REPLICATE_MODEL", "black-forest-labs/flux-schnell"),
      ...["CLAUDE_CODE", "CODEX", "GEMINI_CLI", "OPENCODE"].flatMap((x) => [plain(`COMIC69_${x}_MODEL`, `COMIC69_${x}_MODEL`), plain(`COMIC69_${x}_BIN`, `COMIC69_${x}_BIN`)]),
      plain("COMIC69_IMAGE_CMD", "COMIC69_IMAGE_CMD"), plain("COMIC69_LLM_CMD", "COMIC69_LLM_CMD", "ollama run llama3.2"), plain("COMIC69_INPAINT_CMD", "COMIC69_INPAINT_CMD"))),
    el("div", { class: "sticky-save" }, el("button", { onclick: safe(async () => {
      const out = {};
      for (const [k, n] of Object.entries(inputs)) if (n.type !== "password" || n.value) out[k] = n.value;
      await api("PUT", "settings", out); INFO = await api("GET", "info"); toast(t("saved")); route();
    }) }, t("save"))));
}


// ---------------- connect AI ----------------
const AGENT_COLOR = { "claude-code": "#E8A27C", codex: "#9fe3c0", "gemini-cli": "#8fb7ff", opencode: "#d9d9d9" };
const AGENT_LETTER = { "claude-code": "C", codex: "X", "gemini-cli": "G", opencode: "O" };
const AI_KIND = { "claude-code": "plan", codex: "plan", "gemini-cli": "plan", opencode: "plan", custom: "custom", anthropic: "key", openai: "key", gemini: "key" };
const AI_LOOK = {
  "claude-code": ["#E8A27C", "C"], codex: ["#9fe3c0", "X"], "gemini-cli": ["#8fb7ff", "G"], opencode: ["#d9d9d9", "O"],
  custom: ["#b69cff", "M"], anthropic: ["#E8A27C", "A"], openai: ["#9fe3c0", "O"], gemini: ["#8fb7ff", "G"],
};
const KEY_URL = { anthropic: "https://console.anthropic.com/settings/keys", openai: "https://platform.openai.com/api-keys", gemini: "https://aistudio.google.com/apikey" };
const avatar = (n) => el("span", { class: "avatar", style: `background:${AI_LOOK[n][0]}` }, AI_LOOK[n][1]);
function aiReady(n, st) {
  const x = st[n] || {};
  if (AI_KIND[n] === "plan") return x.installed && x.signed_in !== false;
  if (AI_KIND[n] === "key") return x.key;
  return !!(x.url && x.model);
}
async function viewAI() {
  const st = await api("GET", "ai/status");
  const S = await api("GET", "settings");
  const auto = (INFO.auto || {}).llm;
  const chosen = S.COMIC69_LLM_PROVIDER.value || "";
  const card = (n) => {
    const ready = aiReady(n, st);
    const x = st[n] || {};
    const badge = auto === n ? el("span", { class: "badge on" }, "✓ " + t("ai.inuse"))
      : ready ? el("span", { class: "badge on" }, "● " + t("ai.ready"))
      : AI_KIND[n] === "plan" && x.installed ? el("span", { class: "badge warn" }, t("ai.needLogin"))
      : el("span", { class: "badge" }, t("ai.notConnected"));
    return el("a", { class: "prov" + (auto === n ? " on" : ""), href: "#/ai/" + n, style: "color:var(--text)" },
      el("div", { class: "prov-top" }, avatar(n), el("div", { class: "grow" }, el("b", {}, plabel(n)), el("div", {}, badge))),
      el("p", {}, t("ai.d." + n)),
      el("div", { class: "row" }, el("span", { class: "btn small" + (ready ? " ghost" : "") }, (ready ? t("ai.manage") : t("ai.connect")) + " →"),
        x.model ? el("span", { class: "muted small" }, "· " + x.model) : null));
  };
  const imgSel = select([["", `${t("prov.auto")}: ${plabel((INFO.auto || {}).image)}`], ...INFO.image.map((n) => [n, plabel(n)])], S.COMIC69_IMAGE_PROVIDER.value);
  const rep = el("input", { type: "password", placeholder: S.REPLICATE_API_TOKEN.set ? "••••••••" : "", autocomplete: "off" });
  const a1 = el("input", { value: S.COMIC69_A1111_URL.value || "", placeholder: "http://127.0.0.1:7860" });
  $app().replaceChildren(el("h1", {}, t("nav.ai")), el("p", { class: "muted" }, t("ai.page.sub")), el("div", { class: "spacer" }),
    el("div", { class: "ai-now " + (auto ? "on" : "off") }, el("span", { class: "big" }, auto ? "✅" : "⚠️"),
      el("div", { class: "grow" }, el("b", {}, auto ? `${t("ai.now.on")}: ${plabel(auto)}` : t("ai.now.off")),
        el("div", { class: "small muted" }, auto ? (chosen ? t("ai.chosenByYou") : t("ai.autoPicked")) : t("ai.now.offd"))),
      chosen ? el("button", { class: "ghost small", onclick: safe(async () => { await api("PUT", "settings", { COMIC69_LLM_PROVIDER: "" }); INFO = await api("GET", "info"); route(); }) }, t("ai.auto")) : null),
    el("div", { class: "section-title" }, el("h2", {}, "① " + t("ai.plans"))), el("p", { class: "muted small", style: "margin-top:-6px" }, t("ai.plans.hint")),
    el("div", { class: "prov-grid" }, ...["opencode", "claude-code", "codex", "gemini-cli"].map(card)),
    el("div", { class: "section-title" }, el("h2", {}, "② " + t("ai.otherWays"))),
    el("div", { class: "prov-grid" }, ...["custom", "anthropic", "openai", "gemini"].map(card)),
    el("div", { class: "section-title" }, el("h2", {}, "🎨 " + t("img.title"))),
    el("div", { class: "card" }, el("div", { class: "hint" }, t("img.hint")),
      el("div", { class: "fields" }, field(t("img.default"), imgSel), field("Replicate API token" + (S.REPLICATE_API_TOKEN.set ? " · " + t("set.saved") : ""), rep), field(plabel("a1111"), a1)),
      el("div", { class: "spacer" }),
      el("button", { onclick: safe(async () => {
        const out = { COMIC69_IMAGE_PROVIDER: imgSel.value, COMIC69_A1111_URL: a1.value }; if (rep.value) out.REPLICATE_API_TOKEN = rep.value;
        await api("PUT", "settings", out); INFO = await api("GET", "info"); toast(t("saved")); route();
      }) }, t("save"))));
}

// ---------------- connect one AI: guided steps ----------------
async function viewConnect(n) {
  if (!AI_KIND[n]) { location.hash = "#/ai"; return; }
  const kind = AI_KIND[n];
  const st = await api("GET", "ai/status");
  const S = await api("GET", "settings");
  const x = st[n] || {};
  const auto = (INFO.auto || {}).llm;
  const refresh = async () => { INFO = await api("GET", "info"); route(); };
  const step = (num, done, title, ...content) => el("div", { class: "card wstep" + (done ? " done" : "") },
    el("div", { class: "wstep-head" }, el("span", { class: "wnum" }, done ? "✓" : String(num)), el("h2", {}, title)), ...content);
  const steps = [];
  let no = 1;

  if (kind === "plan") {
    // 1. install
    const installOut = el("div");
    steps.push(step(no++, x.installed, t("cx.install"),
      x.installed ? el("p", { class: "ok" }, "✓ " + t("cx.installed"), el("span", { class: "muted small" }, "  " + (x.path || "")))
        : el("div", {},
          el("p", { class: "muted" }, t("cx.install.d")),
          x.outdated ? el("div", { class: "hint warn" }, t("cx.outdated")) : null,
          !st.npm && (n === "codex" || n === "gemini-cli") ? el("div", { class: "hint warn" }, t("cx.needNode"), " ", el("a", { href: "https://nodejs.org", target: "_blank", rel: "noopener" }, "nodejs.org ↗")) : null,
          el("div", { class: "row" },
            el("button", { onclick: safe(async (ev) => {
              const btn = ev.currentTarget; btn.disabled = true;
              installOut.replaceChildren(el("p", { class: "muted" }, el("span", { class: "spin" }), " " + t("cx.installing")));
              const { job } = await api("POST", `ai/${n}/install`, {});
              watchJob(job, () => { toast(t("cx.installed")); refresh(); }, t("cx.install") + " · " + plabel(n),
                (err) => { btn.disabled = false; installOut.replaceChildren(el("div", { class: "hint warn" }, /NODE_MISSING/.test(err) ? t("cx.needNode") : (friendlyError(err) || err),
                  /NODE_MISSING/.test(err) ? null : el("div", { class: "small muted" }, err))); });
            }) }, "⬇ " + t("cx.installBtn")),
            el("a", { class: "btn ghost", href: x.install_url, target: "_blank", rel: "noopener" }, t("cx.manual") + " ↗")),
          installOut)));
    // 2. sign in
    const signed = x.signed_in;
    steps.push(step(no++, x.installed && signed === true, t("cx.login"),
      el("p", { class: "muted" }, t(n === "opencode" ? "cx.login.opencode" : "cx.login.d")),
      x.installed && signed === true ? el("p", { class: "ok" }, "✓ " + t(n === "opencode" ? "cx.login.free" : "cx.loggedIn")) : null,
      x.installed && signed === null ? el("p", { class: "muted small" }, t("cx.login.unknown")) : null,
      el("div", { class: "row" },
        el("button", { class: signed === true ? "ghost" : "", disabled: !x.installed || undefined, onclick: safe(async () => {
          await api("POST", `ai/${n}/login`, {}); toast(t("cx.loginOpened"));
        }) }, "🔑 " + t("cx.loginBtn")),
        el("button", { class: "ghost", disabled: !x.installed || undefined, onclick: safe(refresh) }, "↻ " + t("ai.recheck")))));
  }

  if (kind === "key") {
    const inp = el("input", { type: "password", placeholder: x.key ? "•••••••• (" + t("set.saved") + ")" : "API key", autocomplete: "off" });
    steps.push(step(no++, x.key, t("cx.key"),
      el("p", { class: "muted" }, t("cx.key.d"), " ", el("a", { href: KEY_URL[n], target: "_blank", rel: "noopener" }, t("cx.key.get") + " ↗")),
      el("div", { class: "row" }, el("div", { class: "grow" }, inp),
        el("button", { onclick: safe(async () => { if (!inp.value) return; await api("PUT", "settings", { [KEY_ENV_OF[n]]: inp.value }); toast(t("saved")); refresh(); }) }, t("save")),
        x.key ? el("button", { class: "danger small", onclick: safe(async () => { await api("PUT", "settings", { [KEY_ENV_OF[n]]: "" }); refresh(); }) }, t("set.clear")) : null)));
  }

  if (kind === "custom") {
    const cu = el("input", { value: S.COMIC69_CUSTOM_BASE_URL.value || "", placeholder: "http://localhost:11434/v1" });
    const ck = el("input", { type: "password", placeholder: S.COMIC69_CUSTOM_API_KEY.set ? "••••••••" : "", autocomplete: "off" });
    const presets = [["Ollama", "http://localhost:11434/v1"], ["LM Studio", "http://localhost:1234/v1"], ["OpenRouter", "https://openrouter.ai/api/v1"], ["Groq", "https://api.groq.com/openai/v1"], ["DeepSeek", "https://api.deepseek.com/v1"]];
    steps.push(step(no++, !!x.url, t("cx.server"),
      el("p", { class: "muted" }, t("ai.custom.hint")),
      el("div", { class: "row" }, ...presets.map(([name, url]) => el("button", { class: "ghost small", onclick: () => { cu.value = url; } }, name))),
      el("div", { class: "fields" }, field(t("ai.custom.url"), cu), field(t("ai.custom.key"), ck)),
      el("div", { class: "spacer" }),
      el("button", { onclick: safe(async () => { const out = { COMIC69_CUSTOM_BASE_URL: cu.value }; if (ck.value) out.COMIC69_CUSTOM_API_KEY = ck.value; await api("PUT", "settings", out); toast(t("saved")); refresh(); }) }, t("save"))));
  }

  // model
  const ready = aiReady(n, st) || (kind === "custom" && x.url);
  const modelBox = el("div", {}, el("p", { class: "muted" }, el("span", { class: "spin" }), " " + t("cx.loadingModels")));
  steps.push(step(no++, !!x.model, t("cx.model"), el("p", { class: "muted" }, t(kind === "custom" ? "cx.model.custom" : "cx.model.d")), modelBox));
  const drawModels = (list) => {
    const OTHER = "__other";
    const cur = x.model || (kind === "custom" ? list[0] || "" : "");  // a server's own model list: pick the first
    const opts = [["", kind === "custom" ? "—" : t("cx.model.default")], ...list.map((m) => [m, m])];
    if (cur && !list.includes(cur)) opts.push([cur, cur]);
    opts.push([OTHER, t("cx.model.type")]);
    const sel = select(opts, cur);
    const typed = el("input", { placeholder: kind === "custom" ? "qwen3" : t("cx.model.typePh") });
    const typedBox = el("div", { class: "grow", style: "display:none" }, typed);
    sel.onchange = () => { typedBox.style.display = sel.value === OTHER ? "" : "none"; if (sel.value === OTHER) typed.focus(); };
    modelBox.replaceChildren(el("div", { class: "row" }, el("div", { class: "grow" }, sel), typedBox,
      el("button", { onclick: safe(async () => {
        const v = sel.value === OTHER ? typed.value.trim() : sel.value;
        await api("PUT", "settings", { [MODEL_ENV_OF[n]]: v }); toast(t("saved")); refresh();
      }) }, t("cx.model.save"))),
      list.length ? el("p", { class: "muted small" }, `${list.length} ${t("cx.model.count")}`) : null);
  };
  if (ready) api("GET", `ai/${n}/models`).then((r) => drawModels(r.models || [])).catch(() => drawModels([]));
  else modelBox.replaceChildren(el("p", { class: "muted small" }, t("cx.firstSteps")));

  // test
  const testOut = el("div");
  const tested = sessionStorage.getItem("c69ok-" + n) === (x.model || "-");
  steps.push(step(no++, tested, t("cx.test"), el("p", { class: "muted" }, t("cx.test.d")),
    tested ? el("p", { class: "ok" }, "✓ " + t("cx.test.ok")) : null,
    el("button", { disabled: !ready || undefined, onclick: safe(async (ev) => {
      const btn = ev.currentTarget; btn.disabled = true;
      testOut.replaceChildren(el("p", { class: "muted" }, el("span", { class: "spin" }), " " + t("cx.testing")));
      const { job } = await api("POST", `ai/${n}/test`, {});
      watchJob(job, (r) => { btn.disabled = false; if (r.ok) sessionStorage.setItem("c69ok-" + n, x.model || "-"); testOut.replaceChildren(el("div", { class: "hint " + (r.ok ? "good" : "warn") },
        r.ok ? `✓ ${t("cx.test.ok")} (${r.seconds} ${t("cx.sec")})` : `${t("cx.test.odd")}: “${r.answer}”`)); }, t("cx.test") + " · " + plabel(n),
        (err) => { btn.disabled = false; testOut.replaceChildren(el("div", { class: "hint warn" }, friendlyError(err) || t("cx.test.fail"), el("div", { class: "small muted" }, err))); });
    }) }, "▶ " + t("cx.testBtn")), testOut));

  const using = auto === n;
  $app().replaceChildren(el("div", { class: "crumbs" }, el("a", { href: "#/ai" }, "← " + t("nav.ai"))),
    el("div", { class: "proj-head", style: "align-items:center" }, el("span", { class: "avatar", style: `background:${AI_LOOK[n][0]};width:56px;height:56px;font-size:1.4rem` }, AI_LOOK[n][1]),
      el("div", { class: "grow" }, el("h1", { style: "margin:0" }, plabel(n)), el("div", { class: "muted" }, t("ai.d." + n)))),
    ...steps,
    el("div", { class: "card use-bar" + (using ? " on" : "") },
      el("div", { class: "grow" }, el("b", {}, using ? "✓ " + t("cx.using") : t("cx.useQ")), el("div", { class: "muted small" }, t("cx.use.d"))),
      using ? null : el("button", { class: "big", disabled: !ready || undefined, onclick: safe(async () => {
        await api("PUT", "settings", { COMIC69_LLM_PROVIDER: n }); toast(t("saved")); refresh();
      }) }, t("cx.useBtn"))));
}
const KEY_ENV_OF = { anthropic: "ANTHROPIC_API_KEY", openai: "OPENAI_API_KEY", gemini: "GEMINI_API_KEY" };
const MODEL_ENV_OF = { "claude-code": "COMIC69_CLAUDE_CODE_MODEL", codex: "COMIC69_CODEX_MODEL", "gemini-cli": "COMIC69_GEMINI_CLI_MODEL", opencode: "COMIC69_OPENCODE_MODEL",
  anthropic: "COMIC69_ANTHROPIC_MODEL", openai: "COMIC69_OPENAI_MODEL", gemini: "COMIC69_GEMINI_MODEL", custom: "COMIC69_CUSTOM_MODEL" };

// ---------------- connect your AI agents (MCP) ----------------
Object.assign(T.id, {
  "nav.agents": "Hubungkan agent",
  "ag.sub": "Pakai comic69 langsung dari jendela chat agent AI-mu. Agent-mu sendiri yang membaca dan menerjemahkan komik, memakai langganan yang sudah kamu punya di agent itu. Tidak perlu kunci API.",
  "ag.how": "Cara pakai", "ag.how1": "Klik Hubungkan pada agent yang kamu pakai.", "ag.how2": "Tutup agent itu lalu buka lagi, supaya comic69 muncul di sana.",
  "ag.how3": "Minta lewat chat, misalnya:", "ag.example": "Pakai comic69: terjemahkan komik di link ini ke bahasa Indonesia, lalu tunjukkan hasilnya. https://...",
  "ag.how4": "Komik yang dibuat agent muncul juga di Komik saya, dan sebaliknya.",
  "ag.connected": "Terhubung", "ag.found": "Ada di komputer ini", "ag.notFound": "Belum ada di komputer ini",
  "ag.connect": "Hubungkan", "ag.disconnect": "Lepas", "ag.done": "Terhubung. Tutup lalu buka lagi {x}.", "ag.removed": "Dilepas dari {x}.",
  "ag.manual": "Cara manual", "ag.file": "Tempel ke file ini:", "ag.cmd": "Atau jalankan perintah ini di Terminal:", "ag.copy": "Salin", "ag.copied": "Disalin",
  "ag.serverOnly": "comic69 sedang berjalan di server. Menghubungkan agent hanya bisa dari comic69 di komputermu sendiri.",
  "ag.unreadable": "File pengaturan agent ini tidak bisa dibaca otomatis. Pakai Cara manual di bawah.",
  "ag.mg": "Mangaters langsung (tanpa comic69)",
  "ag.mg.d": "Agent juga bisa mengelola situs Mangaters langsung: melihat komik, mengubah info, mengunggah chapter dari link gambar, menerbitkan. Ini berjalan di situs Mangaters, jadi bisa dipakai dari komputer mana pun. Ganti KUNCI_API dengan kunci agent Mangaters (AGENT_API_KEY).",
  "ag.mg.nourl": "Isi dulu alamat situs Mangaters di Pengaturan, supaya alamatnya terisi otomatis di sini.",
  "ag.mg.other": "Agent lain (Codex, Gemini CLI, OpenCode, Cursor): tambahkan server MCP jenis HTTP dengan alamat dan header ini:",
});
Object.assign(T.en, {
  "nav.agents": "Connect agents",
  "ag.sub": "Use comic69 straight from your AI agent's chat. Your agent reads and translates the comic itself, on the plan you already have with it. No API key needed.",
  "ag.how": "How it works", "ag.how1": "Click Connect on the agent you use.", "ag.how2": "Close that agent and open it again, so comic69 shows up there.",
  "ag.how3": "Ask in the chat, for example:", "ag.example": "Use comic69: translate the comic at this link into English, then show me the result. https://...",
  "ag.how4": "Comics your agent makes show up in My comics too, and the other way round.",
  "ag.connected": "Connected", "ag.found": "On this computer", "ag.notFound": "Not on this computer",
  "ag.connect": "Connect", "ag.disconnect": "Remove", "ag.done": "Connected. Close and reopen {x}.", "ag.removed": "Removed from {x}.",
  "ag.manual": "Do it by hand", "ag.file": "Paste into this file:", "ag.cmd": "Or run this in a terminal:", "ag.copy": "Copy", "ag.copied": "Copied",
  "ag.serverOnly": "comic69 is running on a server. Agents can only be connected from comic69 on your own computer.",
  "ag.unreadable": "This agent's settings file can't be read automatically. Use Do it by hand below.",
  "ag.mg": "Mangaters directly (without comic69)",
  "ag.mg.d": "Agents can also manage your Mangaters site directly: list comics, edit details, upload chapters from image links, publish. It runs on the Mangaters site, so it works from any computer. Replace KUNCI_API with the Mangaters agent key (AGENT_API_KEY).",
  "ag.mg.nourl": "Fill in the Mangaters site address in Settings first, so it is filled in here.",
  "ag.mg.other": "Other agents (Codex, Gemini CLI, OpenCode, Cursor): add an HTTP MCP server with this address and header:",
});
const AG_LOOK = { "claude-code": ["#E8A27C", "C"], codex: ["#9fe3c0", "X"], "gemini-cli": ["#8fb7ff", "G"], opencode: ["#d9d9d9", "O"], "claude-desktop": ["#E8A27C", "D"], cursor: ["#c9c9c9", "▲"] };
function copyBox(text) {
  const btn = el("button", { class: "ghost small", onclick: async () => {
    try { await navigator.clipboard.writeText(text); } catch (e) { const ta = el("textarea", {}, text); document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    btn.textContent = "✓ " + t("ag.copied"); setTimeout(() => (btn.textContent = t("ag.copy")), 1500);
  } }, t("ag.copy"));
  return el("div", { class: "copybox" }, el("pre", {}, text), btn);
}
async function viewAgents() {
  const st = await api("GET", "agents");
  const card = (a) => {
    const badge = a.connected ? el("span", { class: "badge on" }, "✓ " + t("ag.connected"))
      : a.installed ? el("span", { class: "badge" }, "● " + t("ag.found")) : el("span", { class: "badge" }, t("ag.notFound"));
    const out = el("div");
    const manual = el("details", {}, el("summary", { class: "small muted" }, t("ag.manual")),
      el("p", { class: "small muted" }, t("ag.file"), " ", el("code", {}, a.file)), copyBox(a.text),
      a.command ? el("p", { class: "small muted" }, t("ag.cmd")) : null, a.command ? copyBox(a.command) : null);
    const act = (action) => safe(async (ev) => {
      ev.currentTarget.disabled = true;
      try { await api("POST", `agents/${a.name}/${action}`, {}); toast(t(action === "connect" ? "ag.done" : "ag.removed").replace("{x}", a.label)); route(); }
      catch (e) { ev.currentTarget.disabled = false; out.replaceChildren(el("div", { class: "hint warn" }, /SETTINGS_UNREADABLE/.test(e.message) ? t("ag.unreadable") : e.message)); manual.open = true; }
    });
    return el("div", { class: "prov" + (a.connected ? " on" : "") },
      el("div", { class: "prov-top" }, el("span", { class: "avatar", style: `background:${AG_LOOK[a.name][0]}` }, AG_LOOK[a.name][1]),
        el("div", { class: "grow" }, el("b", {}, a.label), el("div", {}, badge))),
      st.local ? el("div", { class: "row" },
        a.connected ? el("button", { class: "ghost small", onclick: act("disconnect") }, t("ag.disconnect"))
          : el("button", { class: "small" + (a.installed ? "" : " ghost"), disabled: !a.auto || undefined, onclick: act("connect") }, t("ag.connect"))) : null,
      out, manual);
  };
  const mgUrl = st.mangaters_url ? st.mangaters_url.replace(/\/+$/, "") + "/api/mcp" : "https://SITUS-MANGATERS/api/mcp";
  $app().replaceChildren(el("h1", {}, t("nav.agents")), el("p", { class: "muted" }, t("ag.sub")),
    el("div", {}, st.local ? null : el("div", { class: "hint warn" }, t("ag.serverOnly"))),
    el("div", { class: "card" }, el("h2", {}, t("ag.how")),
      el("ol", {}, el("li", {}, t("ag.how1")), el("li", {}, t("ag.how2")), el("li", {}, t("ag.how3"), copyBox(t("ag.example"))), el("li", {}, t("ag.how4")))),
    el("div", { class: "prov-grid" }, ...st.agents.map(card)),
    el("div", { class: "section-title" }, el("h2", {}, "📚 " + t("ag.mg"))),
    el("div", { class: "card" }, el("p", { class: "muted" }, t("ag.mg.d")),
      st.mangaters_url ? null : el("div", { class: "hint" }, t("ag.mg.nourl")),
      el("p", { class: "small muted" }, "Claude Code:"),
      copyBox(`claude mcp add --scope user --transport http mangaters ${mgUrl} --header "Authorization: Bearer KUNCI_API"`),
      el("p", { class: "small muted" }, t("ag.mg.other")),
      copyBox(`${mgUrl}\nAuthorization: Bearer KUNCI_API`)));
}

// ---------------- start ----------------
api("GET", "info").then((i) => { INFO = i; route(); }).catch((e) => $app().replaceChildren(el("div", { class: "card bad" }, e.message)));
