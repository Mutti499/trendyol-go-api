# Başlangıç

Bu sürüm Python 3.11+ ile çalışan, standart kütüphaneyi kullanan bir araştırma istemcisidir. Gerçek hesap komutları Windows gerektirir. Telefonunu bağlayıp otomatik giriş yapan, son kullanıcıya hazır bir uygulama henüz değildir.

## 1. Hesapsız deneyin

Kaynak ZIP dosyasını çıkarın ve `tgo.py` dosyasının bulunduğu klasörde terminal açın:

```powershell
python tgo.py demo
python tgo.py setup-status
python -m unittest discover -s tests -v
```

Demo JSON'undaki `synthetic=true` alanı gerçek sipariş olmadığını belirtir. Son kare teslim edildi durumundadır ve geri sayımı kapatır. Bu komutlar token veya adres gerektirmez. Demo başarılıysa yalnızca çevrimdışı kodun çalıştığı doğrulanır.

## 2. Kendi hesabınızı kurun

Windows kullanın. Kendi yetkili hesabınızın normal uygulama istek kaydına ihtiyacınız var; bu pakette SMS giriş veya kayıt alma sihirbazı bulunmuyor. Kaydınız yoksa bu sürümde demo ile başlayabilirsiniz. Kimlik doğrulama korumalarını aşmayın; başkasının oturumunu kullanmayın.

`import-session`, HTTP Toolkit outline JSON biçimini kabul eder: `data.request.headers` veya dış `result.content[0].text` içinde aynı JSON. Kaydı depoya veya issue'ya eklemeyin.

```powershell
python tgo.py import-session --outline-file C:\private\member-outline.json
python tgo.py session-status
python tgo.py select-address --address-id KENDI_ADRES_KIMLIGINIZ
```

Tek adres varsa otomatik kullanılır; birden fazla adres için seçim gerekir. Adres kimliğini kendi hesabınızın kaydından alın; bu sürüm adres seçme arayüzü sunmaz. Oturum Windows kullanıcınıza bağlı DPAPI ile şifrelenir. Başka bilgisayara kopyalanması giriş sağlamaz. Bir dosyanın mevcut olması oturumun geçerli olduğu anlamına gelmez.

Edenred için ayrıca aynı hesaba ait native yemek kanalı kaydını aktarın:

```powershell
python tgo.py import-food-context --outline-file C:\private\food-outline.json
```

Bu komut aynı hesap kontrolü yapar. Native ödeme oturumu için otomatik yenileme henüz doğrulanmamıştır. 401 alırsanız aynı yetkili hesapla yeni kayıt gerekir; eski ödeme isteğini tekrar göndermeyin.

## 3. Önce okuyun

```powershell
python tgo.py operation-status
python tgo.py food-search --query tavuk
python tgo.py menu --restaurant-id RESTORAN_KIMLIGI
python tgo.py track
```

Gerçek fiyat, restoran kapsamı ve ödeme yöntemleri güncel yanıttan gelir. `track` tek anlık görüntüdür; arka planda sürekli takip başlatmaz. Son on siparişi tarar, aktif adayların en fazla üçünün detayını okur; bütün hesabın geçmişini taramaz. Alanlar ve sınırlamalar [TRACKING.md](../TRACKING.md) içinde açıklanır.

## 4. Gerçek sipariş araştırması

Arama ve detay komutları, sepet veya ödeme komutlarıyla aynı etkiye sahip değildir. `food-add` sepeti değiştirir; `edenred-begin` gerçek ödeme başlatır. Önce kullanıcının istediği ürünü, zorunlu seçenekleri, adresi, ödeme yöntemini ve son toplamı doğrulayın. [API akışını](API_FLOW.md) izleyin. Gerçek ödeme çevrimdışı testi veya kurulum testi değildir.

Başarılı ve süresi geçmemiş OTP ile tamamlanmış sipariş henüz doğrulanmadı. API 200 veya ara formdaki success alanı satın alma kanıtı değildir; yeni siparişi ayrıca doğrulamak gerekir. Belirsiz ödeme sonucunda kaydı silmeyin, isteği tekrar göndermeyin. Bu sürüm otomatik ve eksiksiz satın alma vaadiyle sunulmaz.

## Sorun bildirimi

Python sürümü, komut adı, HTTP durum kodu ve hassas bilgi içermeyen kısa hata özeti yeterlidir. Ham yanıt, takip bağlantısı, UUID, telefon, adres, kart, OTP veya oturum kaydı göndermeyin. İlgili test veya kurulum adımını [katkı rehberiyle](../CONTRIBUTING.md) birlikte belirtin.
