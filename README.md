# Trendyol Go API Research

**0.1.0-alpha.1 — geliştiriciler ve agent geliştiricileri için deneysel sürüm.**

İndirip klasörde şu komutları çalıştırın; demo için hesap ve ek paket gerekmez:

```powershell
python tgo.py demo
python tgo.py setup-status
```

`demo` tamamen yapay bir siparişin hazırlanma, kurye ve teslim aşamalarını JSON olarak gösterir. Hesabınıza bağlanmaz, sipariş vermez. `setup-status` gizli dosyaları açmadan kurulumda eksik olan adımları gösterir. [Adım adım başlangıç](docs/QUICKSTART.md) · [Sürüm notları](CHANGELOG.md).

Siparis takip JSON verisi icin `python tgo.py track` kullanin. Durum adimlari, ayri kurye durumu, varis araligi ve dogrulama sinirlari [TRACKING.md](TRACKING.md) icindedir. Takip GET okumalari 23 Ekim'de yeniden dogrulandi; aktif siparis gecisleri henuz canli test edilmedi.

Trendyol Go yemek/su keşfi, sepet hazırlığı ve Edenred ödeme akışı için bağımsız Python araştırma istemcisi. Resmî SDK değildir; Trendyol veya Edenred ile bağlantısı yoktur.

Proje, mevcut açık kaynak çalışmalarından yararlanılarak geliştirildi. [Food402](https://github.com/rersozlu/food402) API/checkout araştırmasına, [trendyol-yemek-mcp](https://github.com/yusuf-eren/trendyol-yemek-mcp) keşif ve filtreleme araştırmasına kaynak oldu. Python istemcisi ve yerel işlem mekanizmaları bu çalışma sırasında geliştirildi; bu, her satırın dış kaynaklardan bağımsız yazıldığı iddiası değildir. [Kod kökeni ve bilinen sınırlar](docs/PROVENANCE.md) ayrıca belgelenmiştir.

**Deneysel: başarılı bir sipariş baştan sona henüz doğrulanmadı.** Bu depoyu çalışan bir otomatik satın alma servisi olarak sunmuyoruz. Amaç, doğrulanmış parçaları paylaşmak ve kalan adımları birlikte tamamlamak.

## Doğrulama durumu

Ödeme başlangıcı gözlemleri 8 Ekim, arama/sepet/Edenred hazırlığı ve takip okumaları 23 Ekim 2026 tarihine aittir. Aralık ayındaki bu paketleme çalışmasında canlı ödeme veya yeni sipariş testi yapılmadı; eski gözlemler güncel servis garantisi değildir.

| Bölüm | Durum |
| --- | --- |
| Hesap ve kayıtlı adres okuma | Canlı gözlendi |
| Normal oturum yenileme | Aynı hesap kontrolüyle canlı gözlendi |
| Restoran arama, menü, açıklama ve seçenekler | Canlı gözlendi |
| Yemek/su sepetine ekleme ve yalnızca kendi eklediğini kaldırma | Canlı gözlendi |
| Edenred kayıtlı kartı ve ödeme hazırlığı | Canlı gözlendi |
| API ödeme başlangıcı ve SMS formu | Canlı gözlendi |
| Üç ödeme callback formu ve kodlu sonuç okuma | Canlı çalıştırıldı; süre aşımı yanıtları alındı |
| Süresi geçmemiş OTP ile başarılı ödeme ve yeni sipariş doğrulaması | **Tamamlanmadı** |
| Native yemek ödeme oturumunun otomatik yenilenmesi | **Tamamlanmadı** |
| Bağımsız bir kullanıcının temiz kurulumu | **Doğrulanmadı** |

## Yerel başlangıç

Python 3.11+ ve standart kütüphane kullanılır. Kimlik bilgilerini saklamak için Windows DPAPI, işlem kilidi için Windows `msvcrt` gerekir. Gerçek kullanım Windows'a bağlıdır; çevrimdışı testlerde bu bağımlılıklar taklit edilir.

```powershell
python -m unittest discover -s tests -v
python tgo.py doctor
```

Bu iki komut hesap oturumu olmadan çalışır ve sipariş vermez. Paket oturum, token, kart, adres, SMS kodu veya çalışan giriş hesabı içermez. SMS ile giriş ve native istek kaydı alma işlemleri henüz paketlenmemiştir. Kendi yetkili hesabınızdan alınmış bir istek kaydınız olmalıdır; başkasına ait kayıt kullanmayın.

İçe aktarma, HTTP Toolkit `events_get-outline` JSON biçimini bekler: dış `result.content[0].text` içinde JSON, onun `data.request.headers` alanında başlıklar. Doğrudan `data.request.headers` biçimi de kabul edilir. Ham kayıt dosyasını depoya koymayın.

```powershell
python tgo.py import-session --outline-file C:\private\member-outline.json
python tgo.py session-status
python tgo.py select-address --address-id KENDI_KAYITLI_ADRES_KIMLIGINIZ
python tgo.py operation-status
```

Tek kayıtlı adres varsa o kullanılır; birden fazla adres varsa açık seçim gerekir. Kullanıcıya veya mahalleye bağlı varsayılan yoktur. `select-address` seçimi DPAPI ile şifreli oturumda saklanır. `import-session` mevcut oturumu sessizce değiştirmez. Normal oturum yenilemesini doğrulamak için kendi hesabınızda `renew-session` gerekir.

Ödeme araştırması için ayrıca kendi uygulamanızın yemek kanalından alınmış bir istek kaydı gerekir:

```powershell
python tgo.py import-food-context --outline-file C:\private\food-outline.json
```

Bu komut kanalın yemek kanalı olduğunu ve normal oturumla aynı hesaba ait olduğunu kontrol eder. Bu kurulum yardımcıları yalnızca çevrimdışı test edildi; temiz kurulum doğrulaması katkı bekliyor.

## Okuma komutları

```powershell
python tgo.py food-search --query "tavuk pirzola"
python tgo.py menu --restaurant-id RESTORAN_KIMLIGI
python tgo.py cart --kind food
python tgo.py water-search --query damacana
python tgo.py edenred-status
python tgo.py orders
```

Fiyat, açık restoran, adres kapsamı ve ödeme desteğini her işlemde yeniden okuyun. Yanıtlar hesabınıza özel bilgi içerebilir; ham çıktıları issue'lara yapıştırmayın. `--output` alt komuttan önce gelir; dosya çıktıları otomatik anonimleştirilmez.

## Sepet ve ödeme araştırması

`food-add`, `water-add`, `checkout-prepare`, `edenred-prepare`, `edenred-begin` ve `edenred-otp` gerçek hesap durumunu değiştirir. Ödeme komutları gerçek para harcayabilir. Yalnızca gerçekten istenen sipariş için çalıştırın; CI ve testler canlı ödeme göndermez.

Sepet işlemleri şifreli kayıt ve tek süreç kilidiyle izlenir. Dolu kullanıcı sepeti korunur. Belirsiz sonuçta yazma isteği otomatik tekrarlanmaz. `pending` kaydını silerek yeniden denemeyin. `cleanup-owned` yalnızca agentın eklediği ve parmak izi değişmemiş ürünleri kaldırır.

Ödeme sırası ve gerçek callback sözleşmesi [API akışı](docs/API_FLOW.md) belgesindedir. Su için tamamlanmış ödeme, banka kartı, 3DS ve iade akışları bu sürümde doğrulanmış değildir.

## Katkı bekleyen işler

1. Temiz bir hesapta kurulum ve native oturum aktarımını doğrulamak.
2. Gerçekten istenen bir siparişte süresi geçmemiş OTP ile ödeme sonucunu ve yeni siparişi birlikte doğrulamak.
3. Native ödeme oturumunu aynı hesapta yenilemek.
4. Başarılı ödeme sonrası genel sipariş uzlaştırma komutu eklemek.
5. Windows dışı gizli veri deposu ve kilit desteği eklemek.

[Katkı rehberi](CONTRIBUTING.md) · [Gizli veri bildirimi](SECURITY.md) · [MIT lisansı](LICENSE) · [Kaynaklar ve üçüncü taraf lisansları](THIRD_PARTY_NOTICES.md)

MIT seçimi bu projenin özgün katkıları içindir; bütün kodun kökeninin satır satır doğrulandığı anlamına gelmez. Önceki araştırmada yararlanılan Food402 MIT, `trendyol-yemek-mcp` ise ISC beyan ediyor. Bu pakette orijinal TypeScript dosyalarının bulunmaması, Python'a uyarlama yapılmadığını kanıtlamaz. Üçüncü taraflardan alınan veya uyarlanan kod kendi telif/lisans bildirimlerini korumalıdır; bütün kaynakları MIT diye yeniden etiketlemiyoruz.

GitHub Actions yapılandırması [checkout](https://github.com/actions/checkout) ve [setup-python](https://github.com/actions/setup-python) belgelerindeki kullanımı izler. CI dosyası hazırdır; yerel test başarısı GitHub üzerinde çalıştırılmış CI anlamına gelmez.
