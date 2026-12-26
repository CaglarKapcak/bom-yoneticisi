import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from recete.bom import BomHatasi, Veritabani


@pytest.fixture
def db():
    d = Veritabani()
    P = lambda kod, ad, tur="Satın alma", m=0.0, ek=0.0: d.parca_kaydet(kod, ad, "adet", tur, m, ek)
    d.i = dict(urun=P("BSK", "Bisiklet", "İmalat", ek=50), cerceve=P("CRC", "Çerçeve", "İmalat", ek=30), boru=P("BRU", "Boru", m=10),
               tekerlek=P("TKR", "Tekerlek", "İmalat", ek=5), jant=P("JNT", "Jant", m=20), teli=P("TEL", "Teli", m=0.5), vida=P("VDA", "Vida", m=0.1))
    i = d.i
    d.satir_kaydet(i["urun"], i["cerceve"], 1); d.satir_kaydet(i["urun"], i["tekerlek"], 2); d.satir_kaydet(i["urun"], i["vida"], 10, 10)    # %10 fire
    d.satir_kaydet(i["cerceve"], i["boru"], 4); d.satir_kaydet(i["cerceve"], i["vida"], 6)
    d.satir_kaydet(i["tekerlek"], i["jant"], 1); d.satir_kaydet(i["tekerlek"], i["teli"], 36)
    return d


def test_maliyet_toplama(db):
    i = db.i
    # çerçeve = 30 + 4·10 + 6·0.1 = 70.6 ; tekerlek = 5 + 20 + 36·0.5 = 43 ; bisiklet = 50 + 70.6 + 2·43 + 10·1.1·0.1 = 207.7
    assert db.birim_maliyet(i["cerceve"]) == pytest.approx(70.6)
    assert db.birim_maliyet(i["tekerlek"]) == pytest.approx(43.0)
    assert db.birim_maliyet(i["urun"]) == pytest.approx(207.7)
    assert db.birim_maliyet(i["jant"]) == pytest.approx(20.0)                  # yaprak: kendi birim maliyeti

def test_patlatma_ve_fire(db):
    s = db.patlat(db.i["urun"], 10)
    q = {}
    for x in s:
        q[x["kod"]] = q.get(x["kod"], 0) + x["miktar"]
    assert q["TKR"] == pytest.approx(20) and q["JNT"] == pytest.approx(20) and q["TEL"] == pytest.approx(720)
    assert q["BRU"] == pytest.approx(40)
    assert q["VDA"] == pytest.approx(10 * 10 * 1.1 + 10 * 6)                       # doğrudan 110 (fireli) + çerçeve içinde 60 = 170
    assert [x["seviye"] for x in s][:3] == [1, 2, 2]                               # ağaç sırası: CRC → BRU, VDA …
    assert all(x["yaprak"] for x in s if x["kod"] in ("BRU", "JNT", "TEL", "VDA"))

def test_toplu_liste(db):
    tl = {k: (m, t) for k, _, _, m, _, t in db.toplu_liste(db.i["urun"], 1)}
    assert tl["VDA"][0] == pytest.approx(17.0) and tl["VDA"][1] == pytest.approx(1.7)
    assert tl["TEL"][0] == 72 and tl["TEL"][1] == pytest.approx(36.0)
    assert sum(t for _, t in tl.values()) == pytest.approx(207.7 - 50 - 30 - 2 * 5)   # yalnız satın alma kalemleri

def test_dongu_engeli(db):
    i = db.i
    with pytest.raises(BomHatasi, match="Döngü"):
        db.satir_kaydet(i["jant"], i["urun"], 1)
    with pytest.raises(BomHatasi, match="Döngü"):
        db.satir_kaydet(i["tekerlek"], i["urun"], 1)
    with pytest.raises(BomHatasi):
        db.satir_kaydet(i["jant"], i["jant"], 1)

def test_satir_dogrulama(db):
    i = db.i
    for m, f in ((0, 0), (-1, 0), (1, -1), (1, 100)):
        with pytest.raises(BomHatasi):
            db.satir_kaydet(i["urun"], i["boru"], m, f)
    for kotu in (("", "x"), ("K1", ""), ("BSK", "Aynı kod")):
        with pytest.raises(BomHatasi):
            db.parca_kaydet(*kotu)

def test_kullanildigi_yerler(db):
    k = {(s, kod) for s, _, kod, _, _ in db.kullanildigi_yerler(db.i["vida"])}
    assert k == {(1, "CRC"), (1, "BSK"), (2, "BSK")}        # BSK hem doğrudan hem çerçeve üzerinden
    j = [(s, kod) for s, _, kod, _, _ in db.kullanildigi_yerler(db.i["jant"])]
    assert j == [(1, "TKR"), (2, "BSK")]

def test_kok_parcalar(db):
    assert [p["kod"] for p in db.kok_parcalar()] == ["BSK"]

def test_karsilastirma_ve_kopya(db):
    i = db.i
    yeni = db.ayni_yapiyi_kopyala(i["urun"], "BSK-B", "Bisiklet rev. B", "B")
    db.satir_kaydet(yeni, i["teli"], 8)                                           # ek 8 teli
    db.satir_kaydet(yeni, i["vida"], 12, 10)                                      # vida miktarı değişti
    db.satir_sil(yeni, i["cerceve"]); 
    fark = {k: (ma, mb, d) for k, _, ma, mb, d in db.karsilastir(i["urun"], yeni)}
    assert fark["BRU"][2] == "Yalnız A" and fark["VDA"][2] == "Fark var"
    assert fark["JNT"][2] == "Aynı" and fark["TEL"][2] == "Fark var"
    assert db.parca_getir(yeni)["revizyon"] == "B"

def test_silme_zinciri(db):
    db.parca_sil(db.i["tekerlek"])
    assert all(b["kod"] != "TKR" for b in db.bilesenler(db.i["urun"]))
    assert db.birim_maliyet(db.i["urun"]) == pytest.approx(50 + 70.6 + 1.1)

def test_csv_ice_aktar(db, tmp_path):
    y = tmp_path / "bom.csv"
    y.write_text("ust_kod;alt_kod;miktar;fire_yuzde;alt_ad;birim;birim_maliyet\n"
                 "MOT;ROT;1;0;Rotor;adet;12,5\nMOT;STA;1;;Stator;adet;18\nMOT;CIV;4;5;Cıvata M6;adet;0,2\n"
                 "MOT;MOT;1;0;;;\nMOT;XXX;abc;;;;\nMOT;YYY;-3;;;;\n;ZZZ;1;;;;\n", encoding="utf-8-sig")
    n, hatalar = db.csv_ice_aktar(str(y))
    assert n == 3 and len(hatalar) == 4
    mot = db.parca_kodla("MOT"); assert mot["tur"] == "İmalat"
    assert db.birim_maliyet(mot["id"]) == pytest.approx(12.5 + 18 + 4 * 1.05 * 0.2)
    bad = tmp_path / "kotu.csv"; bad.write_text("a;b\n1;2\n")
    with pytest.raises(BomHatasi):
        db.csv_ice_aktar(str(bad))
