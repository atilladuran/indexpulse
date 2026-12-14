# IndexPulse

[English](README.md) | **Türkçe**

Salt okunur Elasticsearch index analizi, tahmini doküman hızı ve SIEM kapasite planlama aracı. Linux ve Python 3 standart kütüphanesi kullanılır.

## Mimari

```mermaid
flowchart LR
 A["REST / TLS / Kimlik doğrulama"] --> B["Cluster / Index keşfi"] --> C["Doküman / Boyut / Tarih"] --> D["EPS / Kapasite"] --> E["Terminal / İsteğe bağlı rapor"]
```

## Kurulum ve kullanım

```bash
git clone https://github.com/atilladuran/indexpulse.git
cd indexpulse
python3 indexpulse.py --interactive
python3 indexpulse.py --url https://localhost:9200 --pattern 'logs-*' --auth basic --username elastic --ca /path/to/http_ca.crt --retention 90 --replicas 1
python3 indexpulse.py --url http://localhost:9200 --pattern 'logs-*' --start 2026-11-01 --end 2026-11-30
python3 indexpulse.py --help
```

Seçilen indexler için index monitor ve cluster monitor yetkilerine sahip minimum yetkili hesap kullanın. Etkileşimli keşif ek index görünürlüğü gerektirebilir. TLS doğrulaması aktiftir; kimlik doğrulama HTTPS gerektirir. Parola veya kodlanmış API anahtarı gizli istemden ya da INDEXPULSE_PASSWORD / INDEXPULSE_API_KEY ortam değişkenlerinden alınır. Kimlik bilgileri raporlara yazılmaz. Yalnızca GET istekleri kullanılır; index ayarları ve retention politikaları değiştirilmez.

## Hesaplamalar

- Index adındaki son YYYY.MM.DD veya YYYY-MM-DD tarih bilgisi kullanılır; event timestamp sorgulanmaz.
- Güncel UTC günü varsayılan olarak hariçtir. Dahil edilirse 86400 saniye paydası kullanılır.
- Ortalama EPS = saklanan doküman sayısı / (gözlenen gün sayısı × 86400). Eksik günler sıfır kabul edilmez.
- CAT docs.count nested Lucene dokümanlarını içerebilir, silinen dokümanları içermez. Ölçülmüş ingestion veya lisans EPS değeri değildir.
- Primary ve toplam store boyutları GiB olarak ayrı gösterilir.
- Kapasite = ortalama günlük primary GiB × retention × (1 + replica) / (1 - boş alan oranı).
- Planlama EPS = en yüksek günlük tahmini EPS × (1 + headroom oranı). Anlık tepe değer veya lisans önerisi değildir.
- Tahmin sabit günlük hacim ve replica dağılımı varsayar; diğer indexler, sistem yükü, merge alanı ve node dağılımı dahil değildir.

## Güvenli çalışma

| Özellik | Varsayılan |
|---|---|
| API istek sayısı | 3; etkileşimli keşifte 4 olabilir |
| Timeout | 15 saniye |
| Yanıt boyutu | 8 MiB |
| Index satırı | 20.000 |
| Sanal adres alanı | 256 MiB |
| CPU | Nice +19 |
| Otomatik retry | Yok |
| TLS doğrulaması | Aktif |
| Rapor | Kapalı |

--timeout, --max-response-mib ve --max-indices ile sınırlar değiştirilebilir. Kullanıcı bazlı çalışma kilidi bulunur. Yönlendirmeler ve ortam proxy'leri kapalıdır. Kalıcı uygulama logu yoktur. --output-dir ile TXT, CSV, JSON ve HTML raporları oluşturulur; kullanıcı ve hedef başına 10 girdi sınırı vardır. Eski raporları manuel taşıyın.

İstemci limitleri Elasticsearch sunucu tarafındaki işi kesin olarak sınırlandırmaz. Dar index deseni kullanın; etkileşimli keşif maliyetli olabilir. Tarih filtreleri istemcide uygulanır. DNS ve bloklanan soket işlemleri süre sınırını aşabilir. Raporlarda hassas cluster ve index bilgileri bulunabilir.

## Testler

```bash
python3 -m py_compile indexpulse.py
python3 -m unittest discover -s tests -v
```

## Durum

Sürüm 1.1.0. Elasticsearch 7/8/9 uyumluluğu hedeftir; canlı entegrasyon doğrulaması bekleniyor. HTML raporu statik metin özetidir. Lisans seçilmedi.

![Sentetik terminal ön izlemesi](docs/terminal-preview.svg)

Görsel gerçek çalıştırma kaydı değildir.

## İlgili araçlar

[SyslogRadar](https://github.com/atilladuran/syslogradar) · [SyslogPulse](https://github.com/atilladuran/syslogpulse) · [ArchiveLens](https://github.com/atilladuran/archivelens)
