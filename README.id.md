# comic69

**Toolkit terbuka untuk membuat, menerjemahkan, dan menerbitkan komik, bisa dipakai dengan agen AI apa pun.**
Manga, manhwa, manhua, webtoon, maupun komik barat: dari ide ke naskah, gambar panel,
lettering, terjemahan, sampai chapter terbit.

[English](README.md) · Lisensi MIT

- **Naskah & storyboard**: halaman, panel, sudut kamera, karakter, dan balon kata dalam YAML biasa.
  Bisa dibuatkan draf oleh LLM, bisa juga ditulis sendiri.
- **Gambar panel dari mana saja**: AI (OpenAI, Gemini, Replicate, Stable Diffusion lokal, atau
  perintah apa pun), gambar karya sendiri, URL, atau gambar yang dibuat agen Anda sendiri.
  Gambar referensi karakter menjaga wajah tetap konsisten.
- **Tata letak**: strip vertikal webtoon atau halaman klasik dengan grid panel.
- **Lettering**: balon bicara, pikiran, teriakan, bisikan, kotak narasi, dan efek suara.
- **Terjemahan**: terjemahkan naskah lalu pasang ulang teksnya dengan rapi, atau terjemahkan
  **halaman komik yang sudah jadi** (deteksi teks, terjemahkan, bersihkan balon, tulis ulang).
- **Terbit**: ke pembaca [Mangaters](https://github.com/arkclennox/mangaters) lewat API agennya,
  atau ekspor ke CBZ / PDF / folder.
- **Untuk agen apa pun**: semua langkah berupa perintah CLI atas folder YAML dan gambar, ditambah
  [Agent Skills](skills/) (`SKILL.md`) dan [`AGENTS.md`](AGENTS.md). Tanpa kunci API pun bisa:
  agen mengerjakan langkah kreatifnya sendiri lewat file JSON.

## Cara termudah: aplikasi web (tanpa terminal)

1. Pasang [Python](https://www.python.org/downloads/). Di Windows, centang "Add python.exe to PATH".
2. Taruh peluncur comic69 di Desktop. Langkah ini cukup sekali:
   - **Mac**: buka Terminal, tempel
     `curl -fsSL https://raw.githubusercontent.com/arkclennox/comic69/main/start-mac.command -o ~/Desktop/comic69.command && chmod +x ~/Desktop/comic69.command`
   - **Windows**: buka PowerShell, tempel
     `iwr https://raw.githubusercontent.com/arkclennox/comic69/main/start-windows.bat -OutFile "$env:USERPROFILE\Desktop\comic69.bat"`
   - Atau unduh ZIP repo ini (tombol hijau **Code**) lalu pakai `start-mac.command` / `start-windows.bat` di dalamnya.
3. Klik dua kali **comic69** di Desktop. Saat pertama kali dijalankan, comic69 dipasang dulu
   (1 sampai 3 menit), lalu browser terbuka dengan sendirinya.

**Pembaruan otomatis:** setiap kali dijalankan, comic69 mengambil versi terbaru dari GitHub. Saat
aplikasi sedang terbuka, Anda juga bisa memperbarui lewat **Pengaturan → Pembaruan** dengan sekali
klik. Komik dan pengaturan Anda ada di `~/comic69/` (Windows: `%USERPROFILE%\comic69`) dan tidak
pernah tersentuh oleh pembaruan.

**Muncul pesan "Apple could not verify..." di Mac?** Itu terjadi pada peluncur yang diunduh lewat
browser. Pakai perintah Terminal di atas, atau klik **Done**, buka **System Settings → Privacy &
Security**, lalu klik **Open Anyway**.

Di aplikasi web Anda bisa membuat komik dan karakter, menulis naskah lewat formulir (atau
dibuatkan draf oleh AI), mengunggah gambar sendiri atau membuat panel dengan AI, melihat
pratinjau, menerjemahkan (naskah maupun halaman yang sudah jadi), dan menerbitkan ke Mangaters.
AI dihubungkan di menu **Hubungkan AI** (langganan, model sendiri, atau kunci API); kunci disimpan di `~/comic69/.env` di komputer Anda sendiri.
Komik disimpan di folder `~/comic69/`.

**Tidak punya kunci API? Pakai langganan yang sudah Anda bayar.** Kalau Claude Code, Codex (ChatGPT),
Gemini CLI atau OpenCode sudah terpasang dan login di komputer Anda, comic69 otomatis menemukannya dan
memakainya untuk pekerjaan teks (naskah, terjemahan, membaca teks di halaman), hanya-baca, di folder
sementara yang kosong. Pemakaiannya masuk ke paket langganan Anda dan mengikuti aturan alat itu; untuk
server bersama, pakai kunci API. Bisa juga memakai model sendiri lewat server yang mendukung format
OpenAI (Ollama, LM Studio, OpenRouter, dll.). Semua ini hanya untuk teks: gambar AI tetap butuh kunci
API gambar, Stable Diffusion di komputer sendiri, atau gambar karya Anda.

Aplikasi ini hanya bisa dibuka dari komputer Anda sendiri. Untuk memindahkannya ke server nanti:
isi `COMIC69_UI_PASSWORD`, jalankan `comic69 ui --host 0.0.0.0 --no-browser --dir /data/comics`,
lalu pasang HTTPS di depannya (misalnya Caddy atau nginx).

## Pakai dari agent AI-mu (MCP)

comic69 bisa dipakai langsung dari jendela chat agent AI-mu: Claude Code, Codex, Gemini CLI, OpenCode,
Claude Desktop, atau Cursor. Agent-mu sendiri yang menjadi AI-nya: ia melihat halaman komik, membaca dan
menerjemahkan teksnya memakai langganan yang sudah kamu punya. comic69 tidak memanggil AI lain dan tidak
butuh kunci API. comic69 mengerjakan sisanya: mengambil gambar dari link, menghapus teks lama di balon,
menulis terjemahan, menyusun, mengekspor, dan menerbitkan ke Mangaters.

Tambahkan comic69 di pengaturan MCP agent-mu, sama seperti server MCP lainnya:

```json
{ "mcpServers": { "comic69": { "command": "uvx", "args": ["--from", "git+https://github.com/arkclennox/comic69", "comic69", "mcp"] } } }
```

Untuk Claude Code: `claude mcp add --scope user comic69 -- uvx --from git+https://github.com/arkclennox/comic69 comic69 mcp`.
Lalu minta lewat chat, misalnya: *"Pakai comic69: terjemahkan komik di link ini ke bahasa Indonesia, lalu
tunjukkan halaman 1. https://..."*

Situs Mangaters juga punya server MCP sendiri di `https://<situsmu>/api/mcp` (header
`Authorization: Bearer <AGENT_API_KEY>`), jadi agent bisa mengelola situs dari komputer mana pun.
Contoh pengaturan untuk tiap agent ada di [docs/mcp.md](docs/mcp.md).

## Pasang (lewat terminal)

Python 3.10 atau lebih baru.

```bash
pip install "git+https://github.com/arkclennox/comic69"
```

Salin [`.env.example`](.env.example) menjadi `.env`, lalu isi hanya kunci yang Anda pakai.
Kunci hanya dibaca dari environment dan tidak pernah ditulis ke file mana pun.

## Mulai cepat

```bash
comic69 init komikku --title "Kucing Lentera" --lang id --format webtoon
cd komikku
comic69 character momo --name Momo --description "kucing hitam kecil bermata kuning, membawa lentera kertas"
comic69 chapter new 1 --title "Pasar Malam"
comic69 script write -c 1 --idea "Anak yang tersesat bertemu kucing penunjuk jalan pulang" --pages 3 --provider anthropic
comic69 panels generate -c 1 --provider gemini       # atau: panels import (gambar sendiri)
comic69 render -c 1
comic69 translate script -c 1 --to en --provider openai
comic69 render -c 1 --lang en
comic69 publish -c 1 --dry-run
```

Menerjemahkan halaman komik yang sudah jadi (dengan izin pemilik haknya):

```bash
comic69 translate images ./chapter-mentah --from ko --to id --provider gemini --out ./hasil
```

Terbit ke Mangaters: isi `MANGATERS_URL` dan `MANGATERS_API_KEY` (nilai `AGENT_API_KEY` situs
Anda) di `.env`, lalu `comic69 publish -c 1`. Versi terjemahan terbit sebagai komik terpisah
berakhiran `-<bahasa>`, misalnya `kucing-lentera-en`.

Daftar lengkap perintah, provider, dan cara membuat plugin ada di [README.md](README.md) (bahasa
Inggris) dan [docs/script-format.md](docs/script-format.md).

## Lisensi

MIT, lihat [LICENSE](LICENSE). Font bawaan berlisensi SIL Open Font License, lihat [NOTICE](NOTICE).
Pastikan Anda memiliki hak atas komik yang Anda terjemahkan atau terbitkan.
