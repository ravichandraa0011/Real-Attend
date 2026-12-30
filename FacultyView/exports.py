"""Official server-side XLSX (openpyxl) and A4 PDF (reportlab) attendance exports."""

import io
from django.conf import settings
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


NAVY_HEX = "0B2545"
GOLD_HEX = "C8962E"
SUBTLE_HEX = "F1F5F9"
OK_BG = "ECFDF5"
OK_INK = "0D7A5F"
WARN_BG = "FEF3F2"
WARN_INK = "B42318"


def _thin_border():
    side = Side(style="thin", color="CBD5E1")
    return Border(left=side, right=side, top=side, bottom=side)


def build_session_xlsx_bytes(session, state: dict) -> bytes:
    """Generate a formatted Excel workbook for a single attendance session."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"{session.course.code[:28]}"

    navy_fill = PatternFill("solid", fgColor=NAVY_HEX)
    gold_fill = PatternFill("solid", fgColor=GOLD_HEX)
    subtle_fill = PatternFill("solid", fgColor=SUBTLE_HEX)
    ok_fill = PatternFill("solid", fgColor=OK_BG)
    bad_fill = PatternFill("solid", fgColor=WARN_BG)
    border = _thin_border()

    ws.merge_cells("A1:J1")
    ws["A1"] = f"{settings.INSTITUTION_NAME}, {settings.INSTITUTION_LOCATION}"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells("A2:J2")
    ws["A2"] = f"Official Attendance Register — {session.course.code}: {session.course.name}"
    ws["A2"].font = Font(name="Calibri", size=11, bold=True, color="071A33")
    ws["A2"].fill = gold_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    meta = [
        ("Faculty", session.course.faculty_name, "Room", session.room, "Min Required", f"{session.course.min_percent}%"),
        ("Session Date", session.started_at.strftime("%d %b %Y, %H:%M"), "Present", state["present_count"], "Total Eligible", state["total_eligible"]),
        ("Status", "Live" if session.is_active else "Closed", "Absent", state["absent_count"], "Attendance %", f"{state['percentage']}%"),
    ]
    for idx, row_vals in enumerate(meta, start=4):
        for col_idx, val in enumerate(row_vals, start=1):
            cell = ws.cell(row=idx, column=col_idx, value=val)
            cell.border = border
            if col_idx in (1, 3, 5):
                cell.font = Font(bold=True, color=NAVY_HEX, size=10)
                cell.fill = subtle_fill
            else:
                cell.font = Font(size=10)

    headers = ["#", "USN", "Student Name", "Branch", "Year", "Sec", "Status", "Marked At", "Method", "Flag / Notes"]
    hdr_row = 8
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=hdr_row, column=c_idx, value=h)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center" if c_idx in (1, 4, 5, 6, 7, 8, 9) else "left", vertical="center")
        cell.border = border
    ws.row_dimensions[hdr_row].height = 22

    for i, r in enumerate(state["roster"], start=1):
        row_idx = hdr_row + i
        values = [
            i,
            r["roll"],
            r["name"],
            r["branch"],
            r["year"],
            r["section"],
            r["status"].title(),
            r["marked_at"] or "-",
            (r["method"] or "-").upper(),
            r["flag_reason"] or ("FLAGGED" if r["is_flagged"] else ""),
        ]
        for c_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_idx, column=c_idx, value=val)
            cell.border = border
            cell.font = Font(size=10)
            if c_idx == 7:
                if r["present"]:
                    cell.fill = ok_fill
                    cell.font = Font(size=10, bold=True, color=OK_INK)
                else:
                    cell.fill = bad_fill
                    cell.font = Font(size=10, bold=True, color=WARN_INK)
            if c_idx in (1, 4, 5, 6, 7, 8, 9):
                cell.alignment = Alignment(horizontal="center", vertical="center")

    widths = [5, 15, 28, 10, 7, 6, 12, 12, 10, 32]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[chr(64 + idx)].width = w
    ws.freeze_panes = "A9"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_shortage_xlsx_bytes(shortage_rows: list[dict], threshold_default: int) -> bytes:
    """Generate a styled Excel shortage report respecting per-student thresholds."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Shortage List"

    navy_fill = PatternFill("solid", fgColor=NAVY_HEX)
    gold_fill = PatternFill("solid", fgColor=GOLD_HEX)
    bad_fill = PatternFill("solid", fgColor=WARN_BG)
    border = _thin_border()

    ws.merge_cells("A1:H1")
    ws["A1"] = f"{settings.INSTITUTION_NAME} — Attendance Shortage Report"
    ws["A1"].font = Font(size=13, bold=True, color="FFFFFF")
    ws["A1"].fill = navy_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 26

    ws.merge_cells("A2:H2")
    ws["A2"] = f"Generated {timezone.localtime():%d %b %Y, %H:%M IST} • Default Threshold: {threshold_default}% • Count: {len(shortage_rows)}"
    ws["A2"].font = Font(size=10, bold=True, color="071A33")
    ws["A2"].fill = gold_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)

    headers = ["USN", "Student Name", "Branch", "Year", "Sec", "Email", "Attended / Held", "Attendance %"]
    for c_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=4, column=c_idx, value=h)
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.fill = navy_fill
        cell.border = border

    for i, row in enumerate(shortage_rows, start=5):
        st = row["student"]
        vals = [
            st.s_roll,
            st.full_name,
            st.s_branch.code,
            st.s_year.year,
            st.s_section.section,
            st.email,
            f"{row['attended']} / {row['total_classes']}",
            f"{row['percentage']}%",
        ]
        for c_idx, v in enumerate(vals, start=1):
            cell = ws.cell(row=i, column=c_idx, value=v)
            cell.border = border
            if c_idx == 8:
                cell.fill = bad_fill
                cell.font = Font(bold=True, color=WARN_INK, size=10)

    for idx, w in enumerate([15, 26, 10, 7, 6, 34, 16, 14], start=1):
        ws.column_dimensions[chr(64 + idx)].width = w
    ws.freeze_panes = "A5"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_session_pdf_bytes(session, state: dict) -> bytes:
    """Generate an official A4 NAAC-ready PDF attendance register using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"SU Attendance — {session.course.code}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SUTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#0B2545"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "SUSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )

    elements = [
        Paragraph(f"{settings.INSTITUTION_NAME}, {settings.INSTITUTION_LOCATION}", title_style),
        Paragraph(
            f"Official Attendance Register &bull; {session.course.code} — {session.course.name}",
            sub_style,
        ),
    ]

    meta_data = [
        ["Faculty", session.course.faculty_name, "Room", session.room],
        ["Date & Time", session.started_at.strftime("%d %b %Y, %H:%M"), "Required %", f"{session.course.min_percent}%"],
        ["Present / Total", f"{state['present_count']} / {state['total_eligible']} ({state['percentage']}%)", "Generated", timezone.localtime().strftime("%d %b %Y, %H:%M IST")],
    ]
    meta_tbl = Table(meta_data, colWidths=[30 * mm, 64 * mm, 28 * mm, 60 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(meta_tbl)
    elements.append(Spacer(1, 8))

    rows = [["#", "USN", "Student Name", "Cohort", "Status", "Time", "Method", "Notes"]]
    for i, r in enumerate(state["roster"], start=1):
        rows.append([
            str(i),
            r["roll"],
            r["name"],
            f"{r['branch']} {r['year']}{r['section']}",
            r["status"].title(),
            r["marked_at"] or "-",
            (r["method"] or "-").upper(),
            "FLAGGED" if r["is_flagged"] else "",
        ])

    tbl = Table(rows, repeatRows=1, colWidths=[9 * mm, 26 * mm, 48 * mm, 20 * mm, 20 * mm, 18 * mm, 18 * mm, 23 * mm])
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B2545")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (3, 0), (6, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    for idx, r in enumerate(state["roster"], start=1):
        if r["present"]:
            tbl_style.append(("TEXTCOLOR", (4, idx), (4, idx), colors.HexColor("#0D7A5F")))
        else:
            tbl_style.append(("TEXTCOLOR", (4, idx), (4, idx), colors.HexColor("#B42318")))
    tbl.setStyle(TableStyle(tbl_style))
    elements.append(tbl)
    elements.append(Spacer(1, 16))

    sig_tbl = Table(
        [["________________________", "________________________"], ["Faculty Signature", "Head of Department (HoD)"]],
        colWidths=[91 * mm, 91 * mm],
    )
    sig_tbl.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#475569")),
    ]))
    elements.append(sig_tbl)

    doc.build(elements)
    return buf.getvalue()
