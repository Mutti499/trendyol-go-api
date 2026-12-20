# Siparis takip verisi

Bu calismanin ciktisi JSON verisidir; panel entegrasyonu gerekli degildir.

```powershell
python tgo.py track
python tgo.py --output private/current-tracking.json track
python tgo.py track --order-id KENDI_SIPARIS_ID
```

Komut siparis/sepet/odeme degistirmez. Normal oturum yenilemesi gerekebilir. JSON ciktiyi da hesap gecmisi olarak ozel tutun: siparis kimligi ve restoran adi bulunur. Ham yanitlar, takip UUID'si, telefon, adres, kart ve koordinatlar yayinlanmaz. `private/` paylasim disidir.

## Okuma akisi ve kanit

1. `GET web-checkout-apicheckout-santral/orders?page=1&pageSize=10`: son on siparis, sayfa 1.
2. `GET meal-mmcheckout-sfxorders-santral/orders/detail?orderId=...`: native detay. Yalnizca 400/404 durumunda web detay ucuna geri donulur.
3. Aktif siparisin kendi detayinda verilen takip baglantisindan UUID alinir. Sabit izinli hedefte `GET delivery-orange-externalgateway-service/api/v1/deliveries/live-tracking?uuid=...` okunur. Bu uca hesap Authorization basligi gonderilmez; yonlendirmeler izlenmez. UUID bir erisim anahtari gibi korunur.

Yerel hesabin gecmis siparisleriyle uc GET yolu da HTTP 200 ile dogrulandi. Web detayda `shipment.summary.eta` ilk teslimat suresi metni; native detayda `summary.estimatedDeliveryTime` saat araligidir. Teslim edilmis siparisin metadata yanitinda `state=DELIVERED` ve `showTracking=true` birlikte goruldu. Dolayisiyla showTracking tek basina aktif siparis kaniti degildir.

Son on sipariste aktif siparis bulunmadi. Aktif siparisin tum gecisleri, canli kurye konumu ve ETA yenilenmesi henuz canli dogrulanmadi. Bos gecmis `state.statuses` listesi, aktif sipariste de adim bulunmadigi anlamina gelmez. Su siparisinin ayni native/takip akisini kullanmasi ayrica dogrulanmadi.

## JSON alanlari

| Alan | Anlami |
| --- | --- |
| `observedAt`, `isStale` | Okuma zamani ve verinin eskimis olup olmadigi |
| `coverage` | Taranan sayfa, liste ve detay sayisi; tum gecmis taranmis sayilmaz |
| `orders[].status` | Siparis durumu, duz metin etiketi ve bilinen/aktif/sonlanmis bilgisi |
| `orders[].phase` | Siparis veya kurye kodundan turetilen genel asama; kaynak ve derived isareti korunur |
| `orders[].statusSteps` | API'nin `shipments[].items[].state.statuses` adimlari; sevkiyat/kalem/adim indeksi korunur. Bunlar tamamlanmis olay gecmisi sayilmaz |
| `orders[].tracking.deliveryState` | Siparisten ayri kurye teslimat durumu |
| `orders[].tracking.deliveryFinalized` | Kurye akisinin sonlandigi; tek basina yemek siparisinin iptal oldugu anlamina gelmez |
| `orders[].estimate` | API saat araligi, kaynagi, hesaplanmis kalan dakika araligi ve gecikme bilgisi |
| `orders[].orderedAt`, `deliveredAt` | Varsa ISO 8601 zaman; verilmemis teslim zamani null kalir |
| `orders[].tracking.straightLineDistanceMeters` | Gecerli aktif koordinatlardan hesaplanmis kus ucusu mesafe; koordinatlar ciktiya eklenmez |

Ilk tahmini sure olan `20 - 30 dk` kalan sureye cevrilmez. Saat araligi siparis gunune baglanir; gece yarisi devri ele alinir. Bitmis sipariste geri sayim ve kurye konumu kullanilmaz. Gecikmis aralik icin `overdue=true` olur. Yol mesafesi ve kuryenin yolculuk suresi bulunamadigi icin `roadDistanceMeters` ve `courierTravelMinutes` null'dir. Dakika, mesafeden hiz varsayilarak uydurulmaz.

## Takip uygulamasinda bulunan protokol

Kendi siparisimizin yonlendirdigi birinci taraf takip uygulamasinin incelenen acik JavaScript paketinde asagidaki teslimat durumlari tanimlidir. Bu statik protokol kanitidir; her birinin bu hesapta canli goruldugu iddia edilmez:

- `PREPARING`, `ASSIGNED`, `WAITING_REASSIGN`, `ON_PICKUP`, `AT_PICKUP`, `ON_DELIVERY`, `AT_DELIVERY`, `DELIVERED`
- `STACKED`, `WAITING_FOR_SINGLE_MISSION`, `WAITING_FOR_BUNDLE_MISSION`, `WAITING_FOR_MATCHING`
- Takip sonlandirma durumlari: `NO_COURIER`, `UNASSIGNABLE`, `SELLER_CANCELLED`, `SYSTEM_CANCELLED`, `ADMIN_CANCELLED`, `ADMIN_FINISHED`, `DELIVERED`

Ornegin `ON_PICKUP` kurye restorana gidiyor; `AT_PICKUP` kurye restoranda; `ON_DELIVERY` teslimat yolunda; `AT_DELIVERY` teslimat adresinde olarak yorumlanir. Siparis alindi/hazirlaniyor bilgisi kurye durumundan ayri okunur. Genel `RECEIVED` gibi siparis kodu eslemeleri uyumluluk amaclidir; hepsi bu hesapta gozlemlenmis degildir. Bilinmeyen kod korunur ve aktif oldugu varsayilmaz.

| WebSocket mesaj turu | Degisen alan |
| --- | --- |
| `DELIVERY_STATE` | `state` |
| `LOCATION` | `coordinate.coordinates` -> kurye konumu |
| `ETA_RECALCULATED` | `estimatedDeliveryTimeMin`, `estimatedDeliveryTimeMax` |
| `TRACK` | `showTracking` |
| `KICK_OUT` | Kurye isaretini kaldirir |
| `COURIER_APPROACHING_TO_BUYER` | `buyerCallCourierEnabled`; sayisal varis suresi degildir |

`apply_delivery_event()` bu mesajlarin bilinen alanlarini isleyen, sentetik verilerle test edilen bir hazirlik fonksiyonudur. CLI WebSocket acmaz; `track` tek GET anlik goruntusu alir. Surekli olay kaydi ve tum gecislerin gercek zamanli kaydi henuz uygulanmadi. Yeni gercek siparis olmadan gecmis siparise olay gecmisi uydurulmaz.

`tracking-serve` deneysel ek bir HTTP yuzeyidir. Yerel CLI GET dogrulamasi, panel sunucusunun uctan uca dogrulandigi anlamina gelmez; panel entegrasyonu bu asamanin kapsami disindadir.

## Kaynak ve tekrar test

Web siparis detay yolu ve `state.statuses` alaninin onceki acik kaynak referansi: [Food402 getOrderDetail](https://github.com/rersozlu/food402/blob/master/shared/api.ts) ve [tipleri](https://github.com/rersozlu/food402/blob/master/shared/types.ts). Native detay, takip metadata yolu ve olay alanlari ayrica yetkili kendi hesap okumalari ve [birinci taraf takip uygulamasi](https://hizligonderitakip.tgoapps.com/) incelenerek arastirildi. Uygulama paketi veya minify edilmis JavaScript bu kaynak dagitimina kopyalanmadi. Ust projenin kaynak/lisans kayitlari korunur.

Testler sentetik fiksturlerle zaman araligi, gece yarisi, terminal durum, kurye/siparis ayrimi, olay tekrar oynatma, adimlar, hassas alanlari dislama, GET davranisi ve onbellek eskimesini kontrol eder. Bir sonraki kullanici tarafindan istenen gercek sipariste alinma -> hazirlanma -> yolda -> teslim gecisleri ve ETA degisimi ayrica gozlemlenmelidir. Sadece test amaciyla onaysiz satin alma yapilmaz.
