# Fabrika Maaş Dağıtım ve Sıra Yönetim Sistemi

Yaklaşık 1000 çalışanı olan fabrikalarda nakit maaş dağıtımı sırasında fiziki kuyrukları azaltmak, kağıt listedeki **Sayfa Numarası** ve **Satır Numarası** arama süresini sıfırlamak amacıyla geliştirilmiş yerel ağ (LAN) tabanlı hafif ve yüksek eşzamanlılıklı bir **Sıra Yönetim Sistemi**dir.

---

## 🌟 Öne Çıkan Özellikler

1. **📄 Excel Satır & Sayfa Tabanlı Eşleşme (Fiziki Liste Uyumu)**:
   - Veznedar ekranında **Sayfa No** ve **Satır No** devasa boyutlarda görüntülenir. Veznedar elindeki fiziki kağıt listeden ilgili satırı saniyeler içinde bulup imzalattırır.
2. **⚡ Kademeli Yükseltme (Hybrid Polling & WebSocket)**:
   - Önünde 10 kişiden fazla olan çalışanlar kaynak tasarrufu amacıyla **30 saniyede bir HTTP Polling** yapar.
   - Sıra ilk 10'a girdiğinde otomatik olarak **canlı WebSocket bağlantısına** geçiş yapılır ve anlık bildirim verilir.
3. **🔒 Atomik Sıra Üretimi (Race-Condition Koruması)**:
   - SQLite veritabanında `BEGIN IMMEDIATE` kilit mekanizması kullanılarak aynı anda 100 kişi sıra alsa bile mükerrer veya hatalı sıra numarası üretilmesi kesin olarak engellenir.
4. **🌐 Çoklu Dil ve RTL Desteği (Türkçe & Arapça)**:
   - Çalışan ekranı Türkçe ve Arapça dillerini destekler. Arapça seçildiğinde arayüz otomatik olarak **RTL (Sağdan Sola)** düzenine geçer.
5. **📺 TV / Bekleme Salonu Ekranı**:
   - Sesli ve görsel uyarılarla (Web Audio Chime) çağrılan sıra numarasını dev boyutta gösterir.
6. **📱 Mobil & Masaüstü Uyumlu (Responsive)**:
   - Mavi-beyaz yüksek kontrastlı modern tasarım.

---

## 🛠️ Teknolojik Mimari

- **Backend**: Python 3.10+, FastAPI (Asenkron API & WebSocket)
- **Veritabanı**: SQLite (Write-Ahead Logging / WAL modunda atomik kilitler)
- **Frontend**: HTML5, Vanilla JavaScript (SPA yapısı), TailwindCSS (CDN)
- **Excel İşleme**: `openpyxl`

---

## 🚀 Kurulum ve Yerel Ağda (LAN) Çalıştırma

### 1. Gereksinimler
- Python 3.10 veya üzeri
- `pip` paket yöneticisi

### 2. Bağımlılıkların Kurulması
Proje dizininde terminali açıp gerekli paketleri yükleyin:

```bash
pip install -r backend/requirements.txt
```

### 3. Sunucunun Yerel Ağda (LAN) Başlatılması
Sunucuyu tüm yerel ağa (`0.0.0.0`) açacak şekilde başlatmak için:

```bash
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 🌐 Yerel Ağ (LAN) Bağlantısı ve IP Adresi Alma

Sistem `--host 0.0.0.0` parametresi ile çalıştığı için aynı Wi-Fi/Ethernet ağına bağlı olan tüm telefonlar, tabletler ve bilgisayarlar sisteme erişebilir.

### Bilgisayarınızın Yerel IP Adresini Öğrenme:
- **Linux / Fedora / Ubuntu:** Terminalde `hostname -I` veya `ip addr` yazın. *(Örn: `192.168.1.105`)*
- **Windows:** CMD ekranında `ipconfig` yazın (*IPv4 Address* değerine bakın).

### Yerel Ağdaki Cihazların Erişimi:
Ağdaki çalışanlar kendi telefonlarının tarayıcısına bilgisayarınızın IP adresini girerek bağlanabilir:

| Ekran | Yerel Bağlantı Adresi (Örnek IP ile) |
| :--- | :--- |
| 🧑 **Çalışan Ekranı (Mobil)** | `http://192.168.1.105:8000/` |
| 🏦 **Vezne / Admin Paneli** | `http://192.168.1.105:8000/admin` |
| 📺 **TV / Bekleme Ekranı** | `http://192.168.1.105:8000/tv` |

> 💡 **İpucu (QR Kod):** `http://<IP_ADRESINIZ>:8000` adresi için bir QR Kod oluşturup fabrika girişine asarsanız, çalışanlar telefon kameralarıyla okutarak anında sıra alabilirler.

---

## 🛑 Sunucuyu Kapatma ve Durdurma

Sunucuyu durdurmak için 2 farklı yöntem kullanabilirsiniz:

### Yöntem 1: Terminal Üzerinden (Normal Kapatma)
Sunucunun çalıştığı terminal ekranındaysanız:
- **`CTRL + C`** tuşlarına basarak sunucuyu güvenle durdurabilirsiniz.

### Yöntem 2: Arka Planda Kaldıysa (Portu Boşaltma ve Kapatma)
Terminal kapandıysa veya sunucu arka planda çalışmaya devam edip `Address already in use` hatası veriyorsa:

```bash
# Linux / Fedora / Ubuntu:
fuser -k 8000/tcp

# Veya uvicorn sürecini tamamen öldürmek için:
pkill -f uvicorn
```

---

## 📁 Proje Klasör Yapısı


```
.
├── backend/
│   ├── data/                 # SQLite veritabanı dosyası (.db)
│   ├── routes/               # API Router endpoint'leri (queue, admin, tv)
│   ├── services/             # İş mantığı (queue_service, excel_service, websocket)
│   ├── database.py           # SQLite WAL modu & Bağlantı yönetimi
│   ├── models.py             # Pydantic veri modelleri
│   ├── main.py               # FastAPI uygulama başlangıcı & CORS & Statik Dosya Servisi
│   └── requirements.txt      # Python bağımlılıkları
├── frontend/
│   ├── css/
│   │   └── style.css         # Ana tasarım sistemi ve animasyonlar
│   ├── js/
│   │   ├── api.js            # Ortak API & WebSocket fonksiyonları
│   │   ├── i18n.js           # Türkçe / Arapça dil modülü
│   │   ├── app.js            # Çalışan ekranı SPA mantığı
│   │   ├── admin.js          # Admin paneli SPA mantığı
│   │   └── tv.js             # TV ekranı canlı takip ve ses mantığı
│   ├── index.html            # Çalışan arayüzü
│   ├── admin.html            # Vezne/Admin arayüzü
│   └── tv.html               # TV bekleme arayüzü
└── README.md
```

---

## 🔒 Oturum Kalıcılığı ve Güvenlik

- Çalışan sıra aldıktan sonra tarayıcıyı kapatsa veya sayfayı yenilese bile `localStorage` sayesinde sırasını kaybetmez, kaldığı yerden takibe devam eder.
- Excel dosyasındaki T.C. Kimlik numaralarının sadece **son 4 hanesi** sisteme kaydedilir ve doğrulanır, veri güvenliği sağlanır.
