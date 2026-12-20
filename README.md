# trendyol-go-api

Trendyol Go API’leri için Python istemcisi. Restoran ve ürün arama, sepet yönetimi, Edenred ödeme akışı ve sipariş takibi üzerinde çalışmak için geliştirildi.

## Özellikler

- Restoran arama, menü ve ürün seçeneklerini okuma
- Yemek ve su sepetlerini yönetme
- Kayıtlı Edenred kartıyla ödeme hazırlığı ve SMS doğrulama akışı
- Sipariş durumunu ve tahmini teslimat aralığını JSON olarak alma
- Hesap gerektirmeyen sipariş takip demosu

## Hızlı başlangıç

Python 3.11 veya üzeri yeterli; ek paket kurulumu gerekmez. Gerçek hesap işlemleri Windows üzerinde çalışır.

```bash
git clone https://github.com/Mutti499/trendyol-go-api.git
cd trendyol-go-api
python tgo.py demo
```

Demo, yapay bir siparişin hazırlanma, kurye ve teslim aşamalarını gösterir. Hesaba bağlanmaz veya sipariş vermez.

Kendi hesabını kullanmak için:

```bash
python tgo.py setup-status
```

Oturum kurulumu için kendi hesabına ait yetkili istek kaydını içe aktarman gerekir. Adımlar [kurulum rehberinde](docs/QUICKSTART.md).

## Kullanım

Hesap kurulumundan sonra:

```bash
# Yemek ara
python tgo.py food-search --query "tavuk"

# Restoran menüsünü oku
python tgo.py menu --restaurant-id RESTORAN_ID

# Mevcut sepeti görüntüle
python tgo.py cart --kind food

# Su ara
python tgo.py water-search --query "damacana"

# Siparişleri ve takip verisini al
python tgo.py orders
python tgo.py track
```

Sepet ve ödeme komutları için [API akışına](docs/API_FLOW.md), takip alanları için [takip belgesine](TRACKING.md) bakabilirsin.

## Projenin durumu

Proje alfa aşamasında. Arama, sepet, Edenred ödeme hazırlığı ve geçmiş siparişleri okuma denendi. Başarılı Edenred ödemesiyle tamamlanan sipariş ve aktif siparişin tüm takip aşamaları henüz doğrulanmadı. Otomatik giriş ve Windows dışı hesap desteği geliştirmeye açık.

## Katkıda bulunma

Hata bildirimleri ve PR’lar açık. Başlamak için [katkı rehberine](CONTRIBUTING.md) bakabilirsin.

```bash
python -m unittest discover -s tests -v
python scripts/check_public.py
```

Issue veya PR’lara token, SMS kodu, kart, adres ya da ham hesap kaydı ekleme.

## Kaynaklar ve lisans

Araştırmada [Food402](https://github.com/rersozlu/food402) ve [trendyol-yemek-mcp](https://github.com/yusuf-eren/trendyol-yemek-mcp) projelerinden yararlanıldı.

[MIT](LICENSE) · [Üçüncü taraf bildirimleri](THIRD_PARTY_NOTICES.md)

Trendyol Go veya Edenred ile bağlantılı resmî bir proje değildir.
