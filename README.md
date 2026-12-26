<p align="center"><img src="assets/logo.png" width="120" alt="Reçete"></p>

# Reçete — Ürün Ağacı (BOM) Yöneticisi

Çok seviyeli ürün ağacı, maliyet toplama, toplu malzeme listesi, "nerede kullanılıyor" ve revizyon karşılaştırma uygulaması.
Python + PySide6 + SQLite.

![Ürün ağacı](docs/urun_agaci.png)

## Özellikler
- **Parçalar:** kod, ad, birim, tür (imalat / satın alma), birim maliyet, ek maliyet (işçilik), tedarikçi, revizyon
- **Ürün ağacı:** çok seviyeli ağaç görünümü; miktarlar adede göre çarpılır, **fire yüzdesi** dahil; her seviyede maliyet toplanır
  (imalat parçası = ek maliyet + bileşenlerin toplamı). Bileşen ekle / miktar değiştir / çıkar, **döngü engeli** (A → B → A)
- **Toplu liste:** ürün adedi için satın alma kalemlerinin birleştirilmiş toplamı ve malzeme maliyeti
- **Nerede kullanılıyor:** bir parçanın doğrudan ve dolaylı kullanıldığı tüm üst parçalar
- **Karşılaştır:** iki ürünün (ör. revizyon A / B) malzeme listesindeki farklar (yalnız A, yalnız B, miktar farkı)
- **Revizyon kopyası:** mevcut ürün ağacını yeni koda kopyalar
- **CSV içe aktarma:** `ust_kod;alt_kod;miktar;fire_yuzde;alt_ad;birim;birim_maliyet`; eksik parçalar oluşturulur, hatalı satırlar atlanıp raporlanır
- **Dışa aktarma:** girintili ürün ağacı (Excel/CSV), toplu liste (Excel/CSV)

## Kurulum
    python -m pip install -r requirements.txt
    python -m recete --ornek-veri
Veritabanı: `%USERPROFILE%\Recete\bom.db` (`RECETE_VERI` ortam değişkeni ya da `--db` ile değişir).

## Test
    python -m pip install pytest
    python -m pytest tests -q
Maliyet toplama (örn. bisiklet = 207.7), fireli patlatma, toplu liste, döngü engeli, karşılaştırma ve hatalı CSV satırları elle hesaplanmış değerlerle sınanır.
