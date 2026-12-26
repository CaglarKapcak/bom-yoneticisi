"""CSV / Excel dışa aktarma."""
import csv


def csv_yaz(yol, baslik, satirlar):
    with open(yol, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";"); w.writerow(baslik); w.writerows(satirlar)


def excel_yaz(yol, sayfa, baslik, satirlar, girintili_sutun=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = sayfa[:31]
    ws.append(list(baslik))
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0E7490")
    for s in satirlar:
        ws.append(list(s))
    if girintili_sutun is not None:                       # 'Seviye' sütunundan girinti üret
        for r in range(2, ws.max_row + 1):
            sev = ws.cell(r, 1).value
            if isinstance(sev, int):
                ws.cell(r, girintili_sutun + 1).alignment = Alignment(indent=sev - 1)
    ws.freeze_panes = "A2"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = max(10, min(42, max(len(str(c.value or "")) for c in col) + 2))
    wb.save(yol)
