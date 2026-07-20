[README.md](https://github.com/user-attachments/files/30203997/README.md)
# 14 — Bulut Notu Servisi (Şifreli)

Flask + SQLite + **Fernet (AES) şifreleme**. Not içerikleri diske şifreli yazılır; ana parola PBKDF2 ile anahtara dönüştürülür. Etiketleme + arama.

## Çalıştır
```bash
pip install -r requirements.txt
python app.py
```
http://localhost:5000 → ilk açılışta **ana parola belirle** (notlar bununla şifrelenir; unutursan çözülemez). Sonraki girişlerde aynı parola ile aç. "🔒 Kilitle" oturumu kapatır.

> Not: `notes.db` içindeki gövdeler şifreli BLOB'tur; `.salt` dosyası anahtar türetme tuzu.


<!-- hardened-config -->
## Yapılandırma & Üretim

Ayarlar ortam değişkenlerinden okunur (`.env.example` dosyasına bakın):

| Değişken | Varsayılan | Açıklama |
|----------|-----------|----------|
| `SECRET_KEY` | dev fallback | Oturum imzalama anahtarı — **üretimde mutlaka değiştirin** |
| `HOST` | `127.0.0.1` | Dinlenecek arayüz |
| `PORT` | `5000` | Port |
| `FLASK_DEBUG` | `0` | `1` = geliştirme modu (üretimde `0`) |

```bash
pip install -r requirements.txt
cp .env.example .env        # değerleri düzenleyin

# Geliştirme
python app.py

# Üretim (waitress, çapraz platform WSGI sunucusu)
waitress-serve --listen=0.0.0.0:5000 app:app
```
