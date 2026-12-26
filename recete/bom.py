"""Ürün ağacı (BOM) veri katmanı ve hesapları: patlatma, maliyet toplama, toplu liste, karşılaştırma, CSV içe/dışa aktarma."""
import csv
import io
import sqlite3
import threading
from collections import defaultdict

TURLER = ["İmalat", "Satın alma"]

SEMA = """
CREATE TABLE IF NOT EXISTS parca (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kod TEXT NOT NULL UNIQUE, ad TEXT NOT NULL, birim TEXT NOT NULL DEFAULT 'adet',
    tur TEXT NOT NULL DEFAULT 'Satın alma', birim_maliyet REAL NOT NULL DEFAULT 0, ek_maliyet REAL NOT NULL DEFAULT 0,
    tedarikci TEXT DEFAULT '', revizyon TEXT DEFAULT 'A', notlar TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS bom (
    ust_id INTEGER NOT NULL REFERENCES parca(id) ON DELETE CASCADE, alt_id INTEGER NOT NULL REFERENCES parca(id) ON DELETE CASCADE,
    miktar REAL NOT NULL CHECK (miktar > 0), fire REAL NOT NULL DEFAULT 0 CHECK (fire >= 0 AND fire < 100), PRIMARY KEY (ust_id, alt_id));
"""


class BomHatasi(ValueError):
    pass


class Veritabani:
    def __init__(self, yol=":memory:"):
        self.b = sqlite3.connect(yol, check_same_thread=False); self.b.row_factory = sqlite3.Row
        self.b.execute("PRAGMA foreign_keys = ON"); self.b.executescript(SEMA); self.kilit = threading.RLock()

    def _y(self, sql, a=()):
        with self.kilit:
            c = self.b.execute(sql, a); self.b.commit(); return c

    def _s(self, sql, a=()):
        with self.kilit:
            return self.b.execute(sql, a).fetchall()

    # ---------------------------------------------------------------- parça
    def parca_kaydet(self, kod, ad, birim="adet", tur="Satın alma", birim_maliyet=0.0, ek_maliyet=0.0, tedarikci="", revizyon="A", notlar="", id=None):
        kod, ad = kod.strip(), ad.strip()
        if not kod or not ad:
            raise BomHatasi("Parça kodu ve adı boş olamaz.")
        if tur not in TURLER:
            raise BomHatasi("Geçersiz parça türü.")
        if birim_maliyet < 0 or ek_maliyet < 0:
            raise BomHatasi("Maliyet negatif olamaz.")
        try:
            if id is None:
                return self._y("INSERT INTO parca(kod,ad,birim,tur,birim_maliyet,ek_maliyet,tedarikci,revizyon,notlar) VALUES(?,?,?,?,?,?,?,?,?)",
                               (kod, ad, birim, tur, birim_maliyet, ek_maliyet, tedarikci, revizyon, notlar)).lastrowid
            self._y("UPDATE parca SET kod=?,ad=?,birim=?,tur=?,birim_maliyet=?,ek_maliyet=?,tedarikci=?,revizyon=?,notlar=? WHERE id=?",
                    (kod, ad, birim, tur, birim_maliyet, ek_maliyet, tedarikci, revizyon, notlar, id)); return id
        except sqlite3.IntegrityError:
            raise BomHatasi(f"'{kod}' kodlu parça zaten var.")

    def parca_sil(self, id):
        self._y("DELETE FROM parca WHERE id=?", (id,))

    def parca_getir(self, id):
        r = self._s("SELECT * FROM parca WHERE id=?", (id,)); return r[0] if r else None

    def parca_kodla(self, kod):
        r = self._s("SELECT * FROM parca WHERE kod=?", (kod.strip(),)); return r[0] if r else None

    def parcalar(self, ara=""):
        if ara:
            k = f"%{ara.lower()}%"
            return self._s("SELECT * FROM parca WHERE lower(kod) LIKE ? OR lower(ad) LIKE ? ORDER BY kod", (k, k))
        return self._s("SELECT * FROM parca ORDER BY kod")

    # ------------------------------------------------------------------ bom
    def _ulasilabilir(self, baslangic, hedef):
        """baslangic'tan alt bileşenler yoluyla hedefe ulaşılabilir mi (döngü kontrolü)."""
        yigin, gorulen = [baslangic], set()
        while yigin:
            x = yigin.pop()
            if x == hedef:
                return True
            if x in gorulen:
                continue
            gorulen.add(x)
            yigin += [r["alt_id"] for r in self._s("SELECT alt_id FROM bom WHERE ust_id=?", (x,))]
        return False

    def satir_kaydet(self, ust_id, alt_id, miktar, fire=0.0):
        if ust_id == alt_id:
            raise BomHatasi("Bir parça kendi ürün ağacında bileşen olamaz.")
        if miktar <= 0:
            raise BomHatasi("Miktar 0'dan büyük olmalı.")
        if not 0 <= fire < 100:
            raise BomHatasi("Fire yüzdesi 0 ile 100 arasında olmalı.")
        if self._ulasilabilir(alt_id, ust_id):
            u, a = self.parca_getir(ust_id)["kod"], self.parca_getir(alt_id)["kod"]
            raise BomHatasi(f"Döngü oluşur: {a} zaten {u} parçasını içeriyor.")
        self._y("INSERT OR REPLACE INTO bom(ust_id,alt_id,miktar,fire) VALUES(?,?,?,?)", (ust_id, alt_id, miktar, fire))

    def satir_sil(self, ust_id, alt_id):
        self._y("DELETE FROM bom WHERE ust_id=? AND alt_id=?", (ust_id, alt_id))

    def bilesenler(self, ust_id):
        return self._s("""SELECT b.*, p.kod, p.ad, p.birim, p.tur, p.birim_maliyet, p.ek_maliyet FROM bom b JOIN parca p ON p.id=b.alt_id
                          WHERE b.ust_id=? ORDER BY p.kod""", (ust_id,))

    def kullanildigi_yerler(self, alt_id, tum_seviyeler=True):
        """[(seviye, ust_id, kod, ad, miktar)] — doğrudan ve dolaylı üst parçalar."""
        sonuc, kuyruk, gorulen = [], [(alt_id, 1)], set()
        while kuyruk:
            x, sev = kuyruk.pop(0)
            for r in self._s("SELECT b.ust_id, b.miktar, p.kod, p.ad FROM bom b JOIN parca p ON p.id=b.ust_id WHERE b.alt_id=? ORDER BY p.kod", (x,)):
                if (x, r["ust_id"]) in gorulen:
                    continue
                gorulen.add((x, r["ust_id"])); sonuc.append((sev, r["ust_id"], r["kod"], r["ad"], r["miktar"]))
                if tum_seviyeler:
                    kuyruk.append((r["ust_id"], sev + 1))
        return sonuc

    def kok_parcalar(self):
        """Hiçbir yerde bileşen olmayan (üst seviye ürün) ve bileşeni olan parçalar."""
        return self._s("""SELECT * FROM parca WHERE id IN (SELECT ust_id FROM bom) AND id NOT IN (SELECT alt_id FROM bom) ORDER BY kod""")

    # --------------------------------------------------------------- hesaplar
    def patlat(self, ust_id, adet=1.0):
        """Ağaç sırasıyla satırlar: dict(seviye, id, kod, ad, birim, tur, miktar (toplam, fire dahil), birim_maliyet, satir_maliyet, yaprak)."""
        onbellek = {}

        def maliyet(pid):
            if pid in onbellek:
                return onbellek[pid]
            p = self.parca_getir(pid); alt = self.bilesenler(pid)
            if alt:
                m = p["ek_maliyet"] + sum(maliyet(b["alt_id"]) * b["miktar"] * (1 + b["fire"] / 100) for b in alt)
            else:
                m = p["birim_maliyet"] + p["ek_maliyet"]
            onbellek[pid] = m
            return m

        satirlar = []

        def yuru(pid, q, sev):
            for b in self.bilesenler(pid):
                miktar = q * b["miktar"] * (1 + b["fire"] / 100)
                birim_m = maliyet(b["alt_id"])
                alt = self.bilesenler(b["alt_id"])
                satirlar.append(dict(seviye=sev, id=b["alt_id"], kod=b["kod"], ad=b["ad"], birim=b["birim"], tur=b["tur"], miktar=miktar,
                                     birim_maliyet=birim_m, satir_maliyet=miktar * birim_m, yaprak=not alt, fire=b["fire"]))
                yuru(b["alt_id"], miktar, sev + 1)

        yuru(ust_id, adet, 1)
        return satirlar

    def birim_maliyet(self, ust_id):
        """Bir adet ürünün toplam (toplanmış) maliyeti."""
        p = self.parca_getir(ust_id)
        return p["ek_maliyet"] + sum(s["satir_maliyet"] for s in self.patlat(ust_id, 1) if s["seviye"] == 1) if self.bilesenler(ust_id) else p["birim_maliyet"] + p["ek_maliyet"]

    def toplu_liste(self, ust_id, adet=1.0):
        """Yaprak (satın alma) parçaların birleştirilmiş toplamı: [(kod, ad, birim, miktar, birim_maliyet, tutar)]."""
        toplam = defaultdict(float); bilgi = {}
        for s in self.patlat(ust_id, adet):
            if s["yaprak"]:
                toplam[s["kod"]] += s["miktar"]; bilgi[s["kod"]] = s
        return [(k, bilgi[k]["ad"], bilgi[k]["birim"], toplam[k], bilgi[k]["birim_maliyet"], toplam[k] * bilgi[k]["birim_maliyet"]) for k in sorted(toplam)]

    def karsilastir(self, a_id, b_id):
        """İki ürünün toplu listelerini karşılaştırır. Döndürür: [(kod, ad, miktar_a, miktar_b, durum)]
        durum: 'Yalnız A' | 'Yalnız B' | 'Fark var' | 'Aynı'."""
        A = {k: (ad, m) for k, ad, _, m, _, _ in self.toplu_liste(a_id)}
        B = {k: (ad, m) for k, ad, _, m, _, _ in self.toplu_liste(b_id)}
        out = []
        for k in sorted(set(A) | set(B)):
            ma, mb = A.get(k, (None, 0))[1], B.get(k, (None, 0))[1]
            ad = (A.get(k) or B.get(k))[0]
            d = "Yalnız A" if k not in B else ("Yalnız B" if k not in A else ("Aynı" if abs(ma - mb) < 1e-9 else "Fark var"))
            out.append((k, ad, ma, mb, d))
        return out

    def ayni_yapiyi_kopyala(self, kaynak_id, yeni_kod, yeni_ad, revizyon="B"):
        """Revizyon/varyant için ürünü ve doğrudan bileşen satırlarını kopyalar."""
        p = self.parca_getir(kaynak_id)
        yeni = self.parca_kaydet(yeni_kod, yeni_ad, p["birim"], p["tur"], p["birim_maliyet"], p["ek_maliyet"], p["tedarikci"], revizyon, p["notlar"])
        for b in self.bilesenler(kaynak_id):
            self.satir_kaydet(yeni, b["alt_id"], b["miktar"], b["fire"])
        return yeni

    # ------------------------------------------------------- içe/dışa aktarma
    def csv_ice_aktar(self, yol):
        """CSV sütunları (başlık satırı zorunlu): ust_kod; alt_kod; miktar [; fire_yuzde; alt_ad; birim; tur; birim_maliyet].
        Eksik parçalar oluşturulur. Döndürür: (eklenen_satir, [hata mesajları]). Hatalı satırlar atlanır, diğerleri işlenir."""
        with open(yol, newline="", encoding="utf-8-sig") as f:
            ornek = f.read(2048); f.seek(0)
            ayirici = ";" if ornek.count(";") >= ornek.count(",") else ","
            okuyucu = csv.DictReader(f, delimiter=ayirici)
            alanlar = [a.strip().lower() for a in (okuyucu.fieldnames or [])]
            for gerekli in ("ust_kod", "alt_kod", "miktar"):
                if gerekli not in alanlar:
                    raise BomHatasi(f"CSV'de '{gerekli}' sütunu yok. Gerekli sütunlar: ust_kod, alt_kod, miktar.")
            okuyucu.fieldnames = alanlar
            eklenen, hatalar = 0, []
            for n, s in enumerate(okuyucu, start=2):
                try:
                    ust, alt = (s.get("ust_kod") or "").strip(), (s.get("alt_kod") or "").strip()
                    if not ust or not alt:
                        raise BomHatasi("ust_kod/alt_kod boş")
                    sayi = lambda v, d=0.0: float(str(v).replace(",", ".")) if str(v or "").strip() else d
                    try:
                        miktar, fire, maliyet = sayi(s.get("miktar")), sayi(s.get("fire_yuzde")), sayi(s.get("birim_maliyet"))
                    except ValueError:
                        raise BomHatasi("sayı okunamadı")
                    for kod, ad_alani in ((ust, None), (alt, s.get("alt_ad"))):
                        if not self.parca_kodla(kod):
                            self.parca_kaydet(kod, (ad_alani or kod).strip() or kod, (s.get("birim") or "adet").strip() if kod == alt else "adet",
                                              "Satın alma", maliyet if kod == alt else 0.0)
                    self.satir_kaydet(self.parca_kodla(ust)["id"], self.parca_kodla(alt)["id"], miktar, fire)
                    eklenen += 1
                except BomHatasi as e:
                    hatalar.append(f"Satır {n}: {e}")
        # ağaçta bileşeni olan parçalar imalat sayılır
        self._y("UPDATE parca SET tur='İmalat' WHERE id IN (SELECT ust_id FROM bom)")
        return eklenen, hatalar

    def csv_ornek_metin(self):
        return "ust_kod;alt_kod;miktar;fire_yuzde;alt_ad;birim;birim_maliyet\n"
