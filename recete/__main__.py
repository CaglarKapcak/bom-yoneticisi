"""Başlatma:  python -m recete [--db dosya.db] [--ornek-veri]"""
import argparse
import os
import sys
from pathlib import Path

from PySide6.QtGui import QIcon

from .arayuz import AnaPencere, uygulama_olustur
from .bom import Veritabani


def varsayilan_yol():
    k = Path(os.environ.get("RECETE_VERI") or Path.home() / "Recete"); k.mkdir(parents=True, exist_ok=True)
    return str(k / "bom.db")


def ornek_veri(db):
    if db.parcalar():
        return
    P = lambda kod, ad, tur="Satın alma", m=0.0, ek=0.0, ted="": db.parca_kaydet(kod, ad, "adet", tur, m, ek, ted)
    urun, cerceve, tekerlek = P("BSK-100", "Şehir bisikleti", "İmalat", ek=120), P("CRC-10", "Çelik çerçeve", "İmalat", ek=85), P("TKR-20", "Tekerlek takımı", "İmalat", ek=15)
    boru, jant, teli, vida, fren, gidon = (P("BRU-01", "Çelik boru Ø28", m=42, ted="Boru A.Ş."), P("JNT-26", "26'' jant", m=65, ted="Jant Ltd."), P("TEL-02", "Jant teli", m=0.8),
                                           P("VDA-06", "Vida M6", m=0.15), P("FRN-01", "Fren seti", m=190, ted="Fren San."), P("GDN-01", "Gidon", m=95))
    for ust, alt, q, f in ((urun, cerceve, 1, 0), (urun, tekerlek, 2, 0), (urun, fren, 1, 0), (urun, gidon, 1, 0), (urun, vida, 12, 10),
                           (cerceve, boru, 5, 3), (cerceve, vida, 8, 10), (tekerlek, jant, 1, 0), (tekerlek, teli, 36, 2)):
        db.satir_kaydet(ust, alt, q, f)
    db.ayni_yapiyi_kopyala(urun, "BSK-100-B", "Şehir bisikleti rev. B", "B")


def main(argv=None):
    p = argparse.ArgumentParser(prog="recete"); p.add_argument("--db"); p.add_argument("--ornek-veri", action="store_true")
    a = p.parse_args(argv)
    app = uygulama_olustur()
    ikon = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
    if ikon.exists():
        app.setWindowIcon(QIcon(str(ikon)))
    db = Veritabani(a.db or varsayilan_yol())
    if a.ornek_veri:
        ornek_veri(db)
    w = AnaPencere(db); w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
