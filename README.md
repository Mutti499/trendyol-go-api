# trendyol-go-api

Trendyol Go API’leri için Python istemcisi. Restoran ve ürün arama, sepet yönetimi, farklı ödeme secenkelrı ve sipariş takibi üzerinde çalışmak için geliştirildi.

## Özellikler

- Restoran arama, menü ve ürün seçeneklerini okuma
- Yemek ve su sepetlerini yönetme
- Kayıtlı Edenred kartıyla ödeme hazırlığı ve SMS doğrulama akışı
- Sipariş durumunu ve tahmini teslimat aralığını JSON olarak alma
- Hesap gerektirmeyen sipariş takip demosu

## Hızlı başlangıç

Python 3.11 veya üzeri yeterlidir ek paket kurulumu gerekmez. Gerçek hesap işlemleri Windows üzerinde çalışır.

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

## Kaynaklar ve lisans

Araştırmada [Food402](https://github.com/rersozlu/food402) ve [trendyol-yemek-mcp](https://github.com/yusuf-eren/trendyol-yemek-mcp) projelerinden bolca yararlanıldı.

[MIT](LICENSE) · [Üçüncü taraf bildirimleri](THIRD_PARTY_NOTICES.md)

Trendyol Go ile bağlantılı resmî bir proje değildir.
