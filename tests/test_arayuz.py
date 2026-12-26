import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QFileDialog, QMessageBox
from recete.__main__ import ornek_veri
from recete.arayuz import AnaPencere, uygulama_olustur
from recete.bom import Veritabani


@pytest.fixture
def pencere(monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)           # beklenmeyen modal diyalog testi kilitlemesin
    app = uygulama_olustur(); db = Veritabani(); ornek_veri(db); p = AnaPencere(db); p.show()
    yield p
    p.close(); app.processEvents()


def ac(p, kod):
    p.agac.c_urun.setCurrentIndex(p.agac.c_urun.findText(next(x["kod"] + " — " + x["ad"] for x in p.db.parcalar() if x["kod"] == kod)))


def test_agac_gorunumu_ve_maliyet(pencere):
    ac(pencere, "BSK-100")
    kok = pencere.agac.agac.topLevelItem(0)
    assert kok.text(0) == "BSK-100" and kok.childCount() == 5
    assert "Birim ürün maliyeti" in pencere.agac.l_toplam.text()
    toplam = pencere.db.birim_maliyet(pencere.agac.c_urun.currentData()); assert toplam > 0
    pencere.agac.s_adet.setValue(3); assert f"{3 * toplam:,.2f}".replace(",", " ") in pencere.agac.l_toplam.text()


def test_toplu_nerede_karsilastir(pencere):
    t = pencere.toplu; t.c_urun.setCurrentIndex(t.c_urun.findText("BSK-100 — Şehir bisikleti")); t.yenile()
    assert t.tablo.rowCount() == 6
    n = pencere.nerede; n.c_parca.setCurrentIndex(n.c_parca.findText("VDA-06 — Vida M6")); n.yenile()
    assert n.tablo.rowCount() == 5          # CRC-10, BSK-100, BSK-100-B (doğrudan) + ikisi çerçeve üzerinden
    k = pencere.karsi; k.a.setCurrentIndex(k.a.findText("BSK-100 — Şehir bisikleti")); k.b.setCurrentIndex(k.b.findText("BSK-100-B — Şehir bisikleti rev. B")); k.yenile()
    assert "0 farklı" in k.l_ozet.text()


def test_dongu_uyarisi_ve_ice_aktarma(pencere, tmp_path, monkeypatch):
    uyari = []; monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: uyari.append(a[2]))
    ac(pencere, "TKR-20"); pencere.agac.agac.setCurrentItem(pencere.agac.agac.topLevelItem(0))
    from PySide6.QtWidgets import QDialog
    import recete.arayuz as A
    class Sahte:                                                                   # diyalogu otomatik onayla: bileşen = BSK-100 (döngü)
        def __init__(self, *a, **k): self.alanlar = a[2]
        def exec(self):
            self.alanlar[0][1].setCurrentIndex(self.alanlar[0][1].findText("BSK-100 — Şehir bisikleti")); return QDialog.Accepted
    monkeypatch.setattr(A, "Form", Sahte); pencere.agac.ekle()
    assert uyari and "Döngü" in uyari[0]
    y = tmp_path / "b.csv"; y.write_text("ust_kod;alt_kod;miktar;fire_yuzde;alt_ad;birim;birim_maliyet\nMOT;ROT;1;0;Rotor;adet;12,5\n;;;;;;\n", encoding="utf-8-sig")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(y), "")); monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    pencere.parca.ice_aktar(); assert pencere.db.parca_kodla("MOT") is not None


def test_excel_cikti(pencere, tmp_path, monkeypatch):
    ac(pencere, "BSK-100"); y = str(tmp_path / "a.xlsx"); monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (y, ""))
    pencere.agac.disari()
    from openpyxl import load_workbook
    ws = load_workbook(y).active; assert ws.max_row == 10 and ws["B2"].value == "CRC-10"
