from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo

SOURCE = Path(r"C:\Users\ZHTE\Marathonmyanmar Dropbox\Zin Min Htet\Marathon Myanmar\trip plan.xlsx")
OUTPUT = Path(r"C:\Users\ZHTE\Marathonmyanmar Dropbox\Zin Min Htet\Marathon Myanmar\trip plan - professional.xlsx")
NAVY, BLUE, TEAL = "17365D", "2F75B5", "0F6B78"
PALE_BLUE, LIGHT_BLUE, GRAY, TEXT, WHITE = "EEF5FB", "D9EAF7", "F3F6F8", "203040", "FFFFFF"
THIN = Side(style="thin", color="D9E2F3")

def travel_info(name):
    mapping = {
        "wai phyo aung": (datetime(2026, 12, 9), "Mandalay"),
        "tun lin kyaw": (datetime(2026, 12, 8), "Mandalay"),
        "kaung myat kyaw": (datetime(2026, 12, 10), "Mandalay"),
        "zin moh moh aung": (datetime(2026, 12, 10), "Mandalay"),
        "zune phue wai": (datetime(2026, 12, 10), "Mandalay"),
        "zune phuu wai": (datetime(2026, 12, 10), "Mandalay"),
    }
    return mapping.get(str(name).casefold().strip(), (datetime(2026, 12, 15), "Naypyidaw"))

wb = load_workbook(SOURCE)
source = wb[wb.sheetnames[0]]
source.title = "Source Data"
if "Trip Plan" in wb.sheetnames:
    del wb["Trip Plan"]
plan = wb.create_sheet("Trip Plan", 0)
plan.sheet_view.showGridLines = False
plan.freeze_panes = "H9"
plan.sheet_properties.pageSetUpPr.fitToPage = True
plan.page_setup.fitToWidth, plan.page_setup.fitToHeight = 1, 0
plan.print_title_rows, plan.print_area = "1:8", "A1:O46"

plan.merge_cells("A1:O1"); plan["A1"] = "MARATHON MYANMAR | BUSINESS TRIP PLAN"
plan["A1"].font = Font(name="Aptos Display", size=16, bold=True, color=WHITE)
plan["A1"].fill = PatternFill("solid", fgColor=NAVY); plan["A1"].alignment = Alignment(vertical="center")
plan.row_dimensions[1].height = 30
plan.merge_cells("A2:O2"); plan["A2"] = "December 2026 travel roster, accommodation and transport coordination"
plan["A2"].font = Font(name="Aptos", size=10, italic=True, color="5B6B7A")
plan.row_dimensions[2].height = 20

cards = [("A4:C4", "A5:C5", "PLANNED SHIRT QTY", "=SUM('Source Data'!D3:D28)", BLUE), ("D4:F4", "D5:F5", "MANDALAY QTY", '=SUMIF(I9:I34,"Mandalay",E9:E34)', TEAL), ("G4:I4", "G5:I5", "NAYPYIDAW QTY", '=SUMIF(I9:I34,"Naypyidaw",E9:E34)', NAVY), ("J4:M4", "J5:M5", "PLANNED HOTEL COST", "=SUM(L9:L34)", "7A5A00")]
for label_range, value_range, label, formula, color in cards:
    plan.merge_cells(label_range); plan.merge_cells(value_range)
    lc, vc = plan[label_range.split(":")[0]], plan[value_range.split(":")[0]]
    lc.value, lc.font, lc.fill = label, Font(name="Aptos", size=9, bold=True, color=WHITE), PatternFill("solid", fgColor=color)
    lc.alignment = Alignment(horizontal="center", vertical="center")
    vc.value, vc.font, vc.fill = formula, Font(name="Aptos Display", size=16, bold=True, color=TEXT), PatternFill("solid", fgColor="F8FAFC")
    vc.alignment = Alignment(horizontal="center", vertical="center")
plan.row_dimensions[4].height, plan.row_dimensions[5].height = 20, 30
plan["J5"].number_format = "#,##0"

plan.merge_cells("A7:O7"); plan["A7"] = "TRAVEL ROSTER"
plan["A7"].font = Font(name="Aptos", size=11, bold=True, color=WHITE); plan["A7"].fill = PatternFill("solid", fgColor=NAVY)
headers = ["No.", "Traveler / Group", "Gender", "Shirt", "Qty", "BKK", "Local", "Travel date", "Destination", "Hotel nights", "Hotel rate", "Hotel total", "Car / transport note", "Train fare", "Departure / time"]
for col, header in enumerate(headers, 1):
    cell = plan.cell(8, col, header); cell.font = Font(name="Aptos", size=9, bold=True, color=WHITE); cell.fill = PatternFill("solid", fgColor=BLUE)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); cell.border = Border(bottom=Side(style="medium", color=BLUE))
plan.row_dimensions[8].height = 32

for out_row, src_row in enumerate(range(3, 29), 9):
    name = source.cell(src_row, 1).value or ""
    date_value, destination = travel_info(name)
    values = [out_row - 8, f"='Source Data'!A{src_row}", f"='Source Data'!B{src_row}", f"='Source Data'!C{src_row}", f"='Source Data'!D{src_row}", f"='Source Data'!E{src_row}", f"='Source Data'!F{src_row}", date_value, destination, f"='Source Data'!K{src_row}", f"='Source Data'!H{src_row}", f'=IF(OR(J{out_row}="",K{out_row}=""),"",J{out_row}*K{out_row})', f"='Source Data'!N{src_row}", f"='Source Data'!O{src_row}", f"='Source Data'!P{src_row}"]
    for col, value in enumerate(values, 1):
        cell = plan.cell(out_row, col, value); cell.font = Font(name="Aptos", size=9, color=TEXT); cell.border = Border(bottom=THIN)
        cell.alignment = Alignment(vertical="center", horizontal="right" if col in (1, 5, 6, 7, 10, 11, 12, 14) else "left", wrap_text=col in (2, 13, 15))
        if out_row % 2 == 0: cell.fill = PatternFill("solid", fgColor=PALE_BLUE)
    plan.cell(out_row, 8).number_format = "dd mmm yyyy"; plan.cell(out_row, 11).number_format = "#,##0"; plan.cell(out_row, 12).number_format = "#,##0"
    plan.row_dimensions[out_row].height = 28 if plan.cell(out_row, 13).value else 20

table = Table(displayName="TripRoster", ref="A8:O34")
table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False, showRowStripes=False, showColumnStripes=False)
plan.add_table(table); plan.auto_filter.ref = "A8:O34"
plan.conditional_formatting.add("I9:I34", FormulaRule(formula=['I9="Mandalay"'], fill=PatternFill("solid", fgColor="E2F0D9")))
plan.conditional_formatting.add("I9:I34", FormulaRule(formula=['I9="Naypyidaw"'], fill=PatternFill("solid", fgColor="FFF2CC")))

plan.merge_cells("A37:F37"); plan["A37"] = "LOGISTICS NOTES"; plan["A37"].font = Font(name="Aptos", size=11, bold=True, color=WHITE); plan["A37"].fill = PatternFill("solid", fgColor=TEAL)
notes = [("Mandalay rail options", "ရန်ကုန် မနက် ၈ ခွဲ - မန္တလေး ညနေ့ ၆ နာရီခွဲ"), ("Alternative departure", "ရန်ကုန် မနက် ၆ နာရီ - မန္တလေး ညနေ့ ၄ နာရီ"), ("Rail timing reminder", "ဘူတာသို့ ၄၅ မိနစ်မှ ၁ နာရီ စောရောက်ရန်")]
for row, (label, text) in enumerate(notes, 38):
    plan.merge_cells(start_row=row, start_column=1, end_row=row, end_column=1); plan.cell(row, 1, label).font = Font(name="Aptos", size=9, bold=True, color=TEXT)
    plan.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6); plan.cell(row, 2, text)
    for col in range(1, 7): plan.cell(row, col).fill = PatternFill("solid", fgColor=GRAY); plan.cell(row, col).border = Border(bottom=THIN); plan.cell(row, col).alignment = Alignment(vertical="center", wrap_text=True)
    plan.row_dimensions[row].height = 24

plan.merge_cells("H37:M37"); plan["H37"] = "SHIRT ALLOCATION SUMMARY"; plan["H37"].font = Font(name="Aptos", size=11, bold=True, color=WHITE); plan["H37"].fill = PatternFill("solid", fgColor=NAVY)
for col, header in enumerate(["Size", "Female", "Male", "Total", "Check", ""], 8):
    cell = plan.cell(38, col, header); cell.font = Font(name="Aptos", size=9, bold=True, color=WHITE); cell.fill = PatternFill("solid", fgColor=BLUE); cell.alignment = Alignment(horizontal="center"); cell.border = Border(bottom=THIN)
for out_row, src_row in enumerate(range(34, 39), 39):
    for out_col, src_col in zip(range(8, 12), range(1, 5)):
        cell = plan.cell(out_row, out_col, f"='Source Data'!{chr(64 + src_col)}{src_row}"); cell.font = Font(name="Aptos", size=9, color=TEXT); cell.alignment = Alignment(horizontal="center"); cell.border = Border(bottom=THIN)
    plan.cell(out_row, 12, f'=IF(K{out_row}=L{out_row},"OK","CHECK")'); plan.cell(out_row, 12).font = Font(name="Aptos", size=9, bold=True, color=TEXT); plan.cell(out_row, 12).alignment = Alignment(horizontal="center"); plan.cell(out_row, 12).border = Border(bottom=THIN)
for col, value in zip(range(8, 12), ["Grand total", "='Source Data'!B39", "='Source Data'!C39", "='Source Data'!D39"]):
    cell = plan.cell(44, col, value); cell.font = Font(name="Aptos", size=9, bold=True, color=NAVY); cell.fill = PatternFill("solid", fgColor=LIGHT_BLUE); cell.border = Border(top=Side(style="medium", color=BLUE), bottom=THIN)

plan.merge_cells("A46:O46"); plan["A46"] = "Planning note: travel dates and destinations follow the approved travel-letter mapping. Confirm tickets, hotel bookings and final transport costs before departure."
plan["A46"].font = Font(name="Aptos", size=9, italic=True, color="5B6B7A"); plan["A46"].alignment = Alignment(wrap_text=True, vertical="center"); plan.row_dimensions[46].height = 28
for col, width in {"A": 6, "B": 23, "C": 10, "D": 8, "E": 8, "F": 8, "G": 8, "H": 15, "I": 14, "J": 13, "K": 12, "L": 13, "M": 34, "N": 12, "O": 40}.items(): plan.column_dimensions[col].width = width
wb.calculation.fullCalcOnLoad = True; wb.calculation.forceFullCalc = True; wb.calculation.calcMode = "auto"
wb.save(OUTPUT)
print(f"Saved: {OUTPUT}")
