"""Reçete arayüzü."""
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from . import __version__, rapor
from .bom import BomHatasi, TURLER, Veritabani

STIL = """
QWidget { font-size: 13px; }
QPushButton { padding: 6px 14px; }
QPushButton#birincil { background: #0e7490; color: white; border-radius: 4px; }
QPushButton#birincil:hover { background: #1190b3; }
QHeaderView::section { background: #164e63; color: white; padding: 5px; border: 0; font-weight: 600; }
QGroupBox { font-weight: 600; margin-top: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""
KIRMIZI, YESIL, SARI, GRI = QColor("#b3261e"), QColor("#1b7f3b"), QColor("#b45309"), QColor("#777777")


def uygulama_olustur():
    app = QApplication.instance()
    if app is None:
        app = QApplication([]); app.setStyle("Fusion"); app.setStyleSheet(STIL)
    return app


def tablo_yap(sutunlar):
    t = QTableWidget(0, len(sutunlar)); t.setHorizontalHeaderLabels(sutunlar)
    t.verticalHeader().setVisible(False); t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setAlternatingRowColors(True); t.setSelectionBehavior(QAbstractItemView.SelectRows); t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents); t.horizontalHeader().setStretchLastSection(True)
    return t


def hucre(m, sag=False, renk=None, kalin=False, veri=None):
    h = QTableWidgetItem("" if m is None else str(m))
    if sag:
        h.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
    if renk:
        h.setForeground(renk)
    if kalin:
        f = h.font(); f.setBold(True); h.setFont(f)
    if veri is not None:
        h.setData(Qt.UserRole, veri)
    return h


def sayi(v):
    return f"{v:,.3f}".rstrip("0").rstrip(".").replace(",", " ")


def para(v):
    return f"{v:,.2f}".replace(",", " ")


def spin(v=1.0, alt=0.0, ust=1e9, ond=3):
    s = QDoubleSpinBox(); s.setDecimals(ond); s.setRange(alt, ust); s.setValue(v); return s


class Form(QDialog):
    def __init__(self, parent, baslik, alanlar, onay="Kaydet"):
        super().__init__(parent); self.setWindowTitle(baslik)
        f = QFormLayout()
        for e, w in alanlar:
            f.addRow(e, w)
        k = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        k.button(QDialogButtonBox.Ok).setText(onay); k.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        k.accepted.connect(self.accept); k.rejected.connect(self.reject)
        l = QVBoxLayout(self); l.addLayout(f); l.addWidget(k); self.setMinimumWidth(400)


def uyar(parent, e):
    QMessageBox.warning(parent, "Uyarı", str(e))


def parca_combo(db, sadece_bilesenli=False):
    c = QComboBox(); c.setMinimumWidth(280)
    ps = db.parcalar()
    if sadece_bilesenli:
        ps = [p for p in ps if db.bilesenler(p["id"])]
    for p in ps:
        c.addItem(f'{p["kod"]} — {p["ad"]}', p["id"])
    return c


def combo_yenile(c, db, sadece_bilesenli=False):
    simdi = c.currentData(); c.blockSignals(True); c.clear()
    ps = db.parcalar()
    if sadece_bilesenli:
        ps = [p for p in ps if db.bilesenler(p["id"])]
    for p in ps:
        c.addItem(f'{p["kod"]} — {p["ad"]}', p["id"])
    c.setCurrentIndex(max(0, c.findData(simdi))); c.blockSignals(False)


# ============================================================== Parçalar
class ParcaSekmesi(QWidget):
    def __init__(self, db, degisti):
        super().__init__(); self.db, self.degisti = db, degisti
        self.e_ara = QLineEdit(); self.e_ara.setPlaceholderText("Kod ya da ad ara…"); self.e_ara.textChanged.connect(self.yenile)
        b1 = QPushButton("Parça ekle"); b1.setObjectName("birincil"); b1.clicked.connect(self.ekle)
        b2 = QPushButton("Düzenle"); b2.clicked.connect(self.duzenle)
        b3 = QPushButton("Sil"); b3.clicked.connect(self.sil)
        b4 = QPushButton("CSV'den ürün ağacı yükle…"); b4.clicked.connect(self.ice_aktar)
        b5 = QPushButton("CSV şablonu kaydet…"); b5.clicked.connect(self.sablon)
        h = QHBoxLayout()
        for w in (self.e_ara, b1, b2, b3, b4, b5):
            h.addWidget(w)
        self.tablo = tablo_yap(["Kod", "Ad", "Tür", "Birim", "Birim maliyet", "Ek maliyet (işçilik)", "Tedarikçi", "Rev.", "Notlar"])
        self.tablo.doubleClicked.connect(lambda *_: self.duzenle())
        l = QVBoxLayout(self); l.addLayout(h); l.addWidget(self.tablo, 1); self.yenile()

    def secili(self):
        i = self.tablo.currentRow(); it = self.tablo.item(i, 0) if i >= 0 else None
        return it.data(Qt.UserRole) if it else None

    def yenile(self):
        ps = self.db.parcalar(self.e_ara.text().strip()); self.tablo.setRowCount(len(ps))
        for i, p in enumerate(ps):
            for j, x in enumerate((hucre(p["kod"], kalin=True, veri=p["id"]), hucre(p["ad"]), hucre(p["tur"]), hucre(p["birim"]), hucre(para(p["birim_maliyet"]), True),
                                   hucre(para(p["ek_maliyet"]), True), hucre(p["tedarikci"]), hucre(p["revizyon"]), hucre(p["notlar"]))):
                self.tablo.setItem(i, j, x)

    def _form(self, p=None):
        kod, ad, birim, ted, rev, nt = (QLineEdit(p[k] if p else d) for k, d in (("kod", ""), ("ad", ""), ("birim", "adet"), ("tedarikci", ""), ("revizyon", "A"), ("notlar", "")))
        tur = QComboBox(); tur.addItems(TURLER); tur.setCurrentText(p["tur"] if p else "Satın alma")
        bm, em = spin(p["birim_maliyet"] if p else 0, 0, 1e9, 4), spin(p["ek_maliyet"] if p else 0, 0, 1e9, 4)
        d = Form(self, "Parça düzenle" if p else "Parça ekle", [("Kod:", kod), ("Ad:", ad), ("Birim:", birim), ("Tür:", tur), ("Birim maliyet (satın alma):", bm),
                                                              ("Ek maliyet (işçilik vb.):", em), ("Tedarikçi:", ted), ("Revizyon:", rev), ("Notlar:", nt)])
        if d.exec() != QDialog.Accepted:
            return None
        return dict(kod=kod.text(), ad=ad.text(), birim=birim.text().strip() or "adet", tur=tur.currentText(), birim_maliyet=bm.value(), ek_maliyet=em.value(),
                    tedarikci=ted.text(), revizyon=rev.text() or "A", notlar=nt.text())

    def ekle(self):
        v = self._form()
        if v:
            try:
                self.db.parca_kaydet(**v)
            except BomHatasi as e:
                return uyar(self, e)
            self.degisti()

    def duzenle(self):
        i = self.secili()
        if i is None:
            return
        v = self._form(self.db.parca_getir(i))
        if v:
            try:
                self.db.parca_kaydet(id=i, **v)
            except BomHatasi as e:
                return uyar(self, e)
            self.degisti()

    def sil(self):
        i = self.secili()
        if i is not None and QMessageBox.question(self, "Sil", "Parça ve ürün ağaçlarındaki satırları silinsin mi?") == QMessageBox.Yes:
            self.db.parca_sil(i); self.degisti()

    def ice_aktar(self):
        y, _ = QFileDialog.getOpenFileName(self, "CSV aç", "", "CSV (*.csv)")
        if not y:
            return
        try:
            n, hatalar = self.db.csv_ice_aktar(y)
        except (BomHatasi, OSError) as e:
            return uyar(self, e)
        self.degisti()
        mesaj = f"{n} ürün ağacı satırı yüklendi."
        if hatalar:
            mesaj += f"\n\n{len(hatalar)} satır atlandı:\n" + "\n".join(hatalar[:15]) + ("\n…" if len(hatalar) > 15 else "")
        QMessageBox.information(self, "İçe aktarma", mesaj)

    def sablon(self):
        y, _ = QFileDialog.getSaveFileName(self, "Şablon", "bom_sablon.csv", "CSV (*.csv)")
        if y:
            with open(y, "w", encoding="utf-8-sig", newline="") as f:
                f.write(self.db.csv_ornek_metin() + "BSK;CRC;1;0;Çerçeve;adet;0\nBSK;TKR;2;0;Tekerlek;adet;0\nCRC;BRU;4;2;Boru;adet;10\n")


# ============================================================ Ürün ağacı
class AgacSekmesi(QWidget):
    SUTUN = ["Kod", "Ad", "Tür", "Miktar", "Birim", "Fire %", "Birim maliyet", "Tutar"]

    def __init__(self, db, degisti):
        super().__init__(); self.db, self.degisti = db, degisti
        self.c_urun = parca_combo(db); self.c_urun.currentIndexChanged.connect(self.yenile)
        self.s_adet = spin(1, 0.001, 1e9); self.s_adet.valueChanged.connect(self.yenile)
        b1 = QPushButton("Bileşen ekle"); b1.setObjectName("birincil"); b1.clicked.connect(self.ekle)
        b2 = QPushButton("Miktarı değiştir"); b2.clicked.connect(self.degistir)
        b3 = QPushButton("Bileşeni çıkar"); b3.clicked.connect(self.cikar)
        b4 = QPushButton("Revizyon kopyası…"); b4.clicked.connect(self.kopyala)
        b5 = QPushButton("Excel'e aktar…"); b5.clicked.connect(self.disari)
        h = QHBoxLayout()
        for w in (QLabel("Ürün:"), self.c_urun, QLabel("Adet:"), self.s_adet, b1, b2, b3, b4, b5):
            h.addWidget(w)
        h.addStretch()
        self.agac = QTreeWidget(); self.agac.setColumnCount(len(self.SUTUN)); self.agac.setHeaderLabels(self.SUTUN); self.agac.setAlternatingRowColors(True)
        self.agac.header().setSectionResizeMode(QHeaderView.ResizeToContents); self.agac.header().setStretchLastSection(True)
        self.l_toplam = QLabel(""); self.l_toplam.setStyleSheet("font-size:16px; font-weight:700; color:#0e7490")
        l = QVBoxLayout(self); l.addLayout(h); l.addWidget(self.agac, 1); l.addWidget(self.l_toplam)
        self.satirlar = []

    def parcalari_yenile(self):
        combo_yenile(self.c_urun, self.db); self.yenile()

    def yenile(self):
        self.agac.clear(); self.satirlar = []
        uid = self.c_urun.currentData()
        if uid is None:
            self.l_toplam.setText(""); return
        adet = self.s_adet.value()
        self.satirlar = self.db.patlat(uid, adet)
        ust = self.db.parca_getir(uid)
        kok = QTreeWidgetItem([ust["kod"], ust["ad"], ust["tur"], sayi(adet), ust["birim"], "", "", ""])
        for k in range(len(self.SUTUN)):
            f = kok.font(k); f.setBold(True); kok.setFont(k, f)
        self.agac.addTopLevelItem(kok)
        yigin = {0: kok}
        for s in self.satirlar:
            fire = self.db._s("SELECT fire FROM bom WHERE alt_id=? ORDER BY ust_id LIMIT 1", (s["id"],))
            ogeler = [s["kod"], s["ad"], s["tur"], sayi(s["miktar"]), s["birim"], f'{s["fire"]:g}' if s["fire"] else "", para(s["birim_maliyet"]), para(s["satir_maliyet"])]
            o = QTreeWidgetItem(ogeler); o.setData(0, Qt.UserRole, s["id"]); o.setData(1, Qt.UserRole, s["seviye"])
            for k in (3, 5, 6, 7):
                o.setTextAlignment(k, Qt.AlignRight | Qt.AlignVCenter)
            if not s["yaprak"]:
                f = o.font(0); f.setBold(True); o.setFont(0, f)
            yigin[s["seviye"]] = o
            yigin[s["seviye"] - 1].addChild(o)
        self.agac.expandAll()
        bm = self.db.birim_maliyet(uid)
        self.l_toplam.setText(f"Birim ürün maliyeti: {para(bm)}     ·     {sayi(adet)} adet için toplam: {para(bm * adet)}")

    def _secili_dogrudan(self):
        """Seçili öğe kök ürünün doğrudan bileşeniyse (üst_id, alt_id) döndürür; değilse ilgili üstü bularak döndürür."""
        o = self.agac.currentItem()
        if not o or o.parent() is None:
            return None
        ust = o.parent()
        ust_id = self.c_urun.currentData() if ust.parent() is None and ust is self.agac.topLevelItem(0) else ust.data(0, Qt.UserRole)
        return ust_id, o.data(0, Qt.UserRole)

    def ekle(self):
        o = self.agac.currentItem()
        ust_id = self.c_urun.currentData() if (o is None or o.parent() is None) else o.data(0, Qt.UserRole)
        if ust_id is None:
            return
        ust = self.db.parca_getir(ust_id)
        c = parca_combo(self.db); s = spin(1, 0.001); f = spin(0, 0, 99.99, 2)
        if Form(self, f"Bileşen ekle → {ust['kod']}", [("Bileşen:", c), ("Miktar (1 adet için):", s), ("Fire %:", f)], "Ekle").exec() != QDialog.Accepted:
            return
        try:
            self.db.satir_kaydet(ust_id, c.currentData(), s.value(), f.value())
        except BomHatasi as e:
            return uyar(self, e)
        self.degisti()

    def degistir(self):
        k = self._secili_dogrudan()
        if not k:
            return
        r = self.db._s("SELECT * FROM bom WHERE ust_id=? AND alt_id=?", k)[0]
        s = spin(r["miktar"], 0.001); f = spin(r["fire"], 0, 99.99, 2)
        if Form(self, "Satırı düzenle", [("Miktar:", s), ("Fire %:", f)]).exec() == QDialog.Accepted:
            try:
                self.db.satir_kaydet(k[0], k[1], s.value(), f.value())
            except BomHatasi as e:
                return uyar(self, e)
            self.degisti()

    def cikar(self):
        k = self._secili_dogrudan()
        if k and QMessageBox.question(self, "Çıkar", "Seçili bileşen bu ürün ağacından çıkarılsın mı?") == QMessageBox.Yes:
            self.db.satir_sil(*k); self.degisti()

    def kopyala(self):
        uid = self.c_urun.currentData()
        if uid is None:
            return
        p = self.db.parca_getir(uid)
        kod, ad, rev = QLineEdit(p["kod"] + "-B"), QLineEdit(p["ad"] + " (rev. B)"), QLineEdit("B")
        if Form(self, "Revizyon / varyant kopyası", [("Yeni kod:", kod), ("Yeni ad:", ad), ("Revizyon:", rev)], "Kopyala").exec() == QDialog.Accepted:
            try:
                yeni = self.db.ayni_yapiyi_kopyala(uid, kod.text(), ad.text(), rev.text())
            except BomHatasi as e:
                return uyar(self, e)
            self.degisti(); self.c_urun.setCurrentIndex(self.c_urun.findData(yeni))

    def disari(self):
        if not self.satirlar:
            return
        y, _ = QFileDialog.getSaveFileName(self, "Aktar", f"urun_agaci_{datetime.now():%Y%m%d}.xlsx", "Excel (*.xlsx);;CSV (*.csv)")
        if y:
            b = ["Seviye", "Kod", "Ad", "Tür", "Miktar", "Birim", "Birim maliyet", "Tutar"]
            s = [[x["seviye"], x["kod"], x["ad"], x["tur"], round(x["miktar"], 4), x["birim"], round(x["birim_maliyet"], 4), round(x["satir_maliyet"], 4)] for x in self.satirlar]
            (rapor.excel_yaz(y, "Ürün ağacı", b, s, girintili_sutun=1) if y.endswith(".xlsx") else rapor.csv_yaz(y, b, s))


# ========================================================== Toplu liste / nerede
class TopluSekmesi(QWidget):
    def __init__(self, db):
        super().__init__(); self.db = db
        self.c_urun = parca_combo(db); self.s_adet = spin(1, 0.001)
        for w in (self.c_urun,):
            w.currentIndexChanged.connect(self.yenile)
        self.s_adet.valueChanged.connect(self.yenile)
        b = QPushButton("Excel'e aktar…"); b.clicked.connect(self.disari)
        h = QHBoxLayout()
        for w in (QLabel("Ürün:"), self.c_urun, QLabel("Adet:"), self.s_adet, b):
            h.addWidget(w)
        h.addStretch()
        self.tablo = tablo_yap(["Kod", "Ad", "Birim", "Toplam miktar", "Birim maliyet", "Tutar"])
        self.l_top = QLabel(""); self.l_top.setStyleSheet("font-weight:700; color:#0e7490")
        l = QVBoxLayout(self); l.addLayout(h); l.addWidget(self.tablo, 1); l.addWidget(self.l_top)
        self.liste = []

    def parcalari_yenile(self):
        combo_yenile(self.c_urun, self.db); self.yenile()

    def yenile(self):
        uid = self.c_urun.currentData()
        self.liste = self.db.toplu_liste(uid, self.s_adet.value()) if uid is not None else []
        self.tablo.setRowCount(len(self.liste))
        for i, (k, ad, b, m, bm, t) in enumerate(self.liste):
            for j, x in enumerate((hucre(k, kalin=True), hucre(ad), hucre(b), hucre(sayi(m), True, None, True), hucre(para(bm), True), hucre(para(t), True))):
                self.tablo.setItem(i, j, x)
        self.l_top.setText(f"{len(self.liste)} farklı satın alma kalemi  ·  malzeme maliyeti: {para(sum(x[5] for x in self.liste))}")

    def disari(self):
        if not self.liste:
            return
        y, _ = QFileDialog.getSaveFileName(self, "Aktar", f"toplu_liste_{datetime.now():%Y%m%d}.xlsx", "Excel (*.xlsx);;CSV (*.csv)")
        if y:
            b = ["Kod", "Ad", "Birim", "Toplam miktar", "Birim maliyet", "Tutar"]
            s = [[k, ad, bi, round(m, 4), round(bm, 4), round(t, 4)] for k, ad, bi, m, bm, t in self.liste]
            (rapor.excel_yaz(y, "Toplu liste", b, s) if y.endswith(".xlsx") else rapor.csv_yaz(y, b, s))


class NeredeSekmesi(QWidget):
    def __init__(self, db):
        super().__init__(); self.db = db
        self.c_parca = parca_combo(db); self.c_parca.currentIndexChanged.connect(self.yenile)
        h = QHBoxLayout(); h.addWidget(QLabel("Parça:")); h.addWidget(self.c_parca); h.addStretch()
        self.tablo = tablo_yap(["Seviye", "Üst parça kodu", "Ad", "Bir adette miktar"])
        l = QVBoxLayout(self); l.addLayout(h); l.addWidget(self.tablo, 1)

    def parcalari_yenile(self):
        combo_yenile(self.c_parca, self.db); self.yenile()

    def yenile(self):
        pid = self.c_parca.currentData()
        r = self.db.kullanildigi_yerler(pid) if pid is not None else []
        self.tablo.setRowCount(len(r))
        for i, (sev, _, kod, ad, m) in enumerate(r):
            for j, x in enumerate((hucre("doğrudan" if sev == 1 else f"{sev}. seviye", False, None, sev == 1), hucre(kod, kalin=True), hucre(ad), hucre(sayi(m), True))):
                self.tablo.setItem(i, j, x)


class KarsilastirSekmesi(QWidget):
    def __init__(self, db):
        super().__init__(); self.db = db
        self.a, self.b = parca_combo(db), parca_combo(db)
        bt = QPushButton("Karşılaştır"); bt.setObjectName("birincil"); bt.clicked.connect(self.yenile)
        h = QHBoxLayout()
        for w in (QLabel("A:"), self.a, QLabel("B:"), self.b, bt):
            h.addWidget(w)
        h.addStretch()
        self.tablo = tablo_yap(["Kod", "Ad", "Miktar A", "Miktar B", "Fark", "Durum"])
        self.l_ozet = QLabel("")
        l = QVBoxLayout(self); l.addLayout(h); l.addWidget(self.tablo, 1); l.addWidget(self.l_ozet)

    def parcalari_yenile(self):
        for c in (self.a, self.b):
            combo_yenile(c, self.db)

    def yenile(self):
        if self.a.currentData() is None or self.b.currentData() is None:
            return
        r = self.db.karsilastir(self.a.currentData(), self.b.currentData())
        renk = {"Aynı": GRI, "Fark var": SARI, "Yalnız A": KIRMIZI, "Yalnız B": YESIL}
        self.tablo.setRowCount(len(r))
        for i, (k, ad, ma, mb, d) in enumerate(r):
            for j, x in enumerate((hucre(k, kalin=True), hucre(ad), hucre(sayi(ma), True), hucre(sayi(mb), True), hucre(f"{mb - ma:+g}".replace("+0", "0") if mb != ma else "0", True),
                                   hucre(d, False, renk[d], d != "Aynı"))):
                self.tablo.setItem(i, j, x)
        self.l_ozet.setText(f"{sum(1 for x in r if x[4] != 'Aynı')} farklı kalem / {len(r)} kalem")


class AnaPencere(QMainWindow):
    def __init__(self, db: Veritabani):
        super().__init__(); self.db = db
        self.setWindowTitle(f"Reçete — Ürün Ağacı (BOM) Yöneticisi  v{__version__}"); self.resize(1300, 760)
        self.parca = ParcaSekmesi(db, self.yenile); self.agac = AgacSekmesi(db, self.yenile); self.toplu = TopluSekmesi(db)
        self.nerede = NeredeSekmesi(db); self.karsi = KarsilastirSekmesi(db)
        t = QTabWidget()
        for w, ad in ((self.parca, "Parçalar"), (self.agac, "Ürün ağacı"), (self.toplu, "Toplu liste"), (self.nerede, "Nerede kullanılıyor"), (self.karsi, "Karşılaştır")):
            t.addTab(w, ad)
        self.setCentralWidget(t)
        self.yenile()
        m = self.menuBar().addMenu("&Dosya"); a = QAction("Çıkış", self); a.triggered.connect(self.close); m.addAction(a)

    def yenile(self):
        self.parca.yenile(); self.agac.parcalari_yenile(); self.toplu.parcalari_yenile(); self.nerede.parcalari_yenile(); self.karsi.parcalari_yenile()
