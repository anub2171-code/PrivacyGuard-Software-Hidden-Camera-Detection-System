"""
pdf_reports/report_generator.py
Generates clean, structured downloadable PDF inspection reports using ReportLab.
"""

import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def generate_scan_pdf(
    output_path: str,
    report_code: str,
    user_info: dict,
    scan_data: dict,
    findings: list[dict],
    network_devices: list[dict],
) -> str:
    """Create a complete PrivacyGuard PDF report at output_path."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PGTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "PGSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "PGSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = styles["Normal"]

    elements = []

    # Header
    elements.append(
        Paragraph("PrivacyGuard – Software-Based Hidden Camera Detection System", title_style)
    )
    elements.append(
        Paragraph(f"Official Privacy Inspection Report · Report ID: {report_code}", subtitle_style)
    )

    # Final Safety Declaration Banner
    is_unsafe = "WARNING" in scan_data.get("final_safety_status", "")
    banner_bg = colors.HexColor("#FEE2E2") if is_unsafe else colors.HexColor("#DCFCE7")
    banner_fg = colors.HexColor("#991B1B") if is_unsafe else colors.HexColor("#166534")
    status_table = Table(
        [[Paragraph(f"<b>Final Safety Status:</b> {scan_data['final_safety_status']}", body_style)]],
        colWidths=[174 * mm],
    )
    status_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), banner_bg),
            ("TEXTCOLOR", (0, 0), (-1, -1), banner_fg),
            ("BOX", (0, 0), (-1, -1), 1, banner_fg),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ])
    )
    elements.append(status_table)
    elements.append(Spacer(1, 10))

    # User & Scan Metadata Table
    elements.append(Paragraph("Inspection Metadata", section_style))
    meta_rows = [
        ["Report ID", report_code, "Scan Code", scan_data.get("scan_code", "")],
        ["User Name", user_info.get("full_name", ""), "User Email", user_info.get("email", "")],
        ["Scan Date", scan_data.get("scan_date", ""), "Scan Time", scan_data.get("scan_time", "")],
        ["Scan Type", scan_data.get("scan_type", ""), "Scanning Mode", scan_data.get("scanning_mode", "").upper()],
        ["Location Label", scan_data.get("location_label") or "Not specified", "Lighting", scan_data.get("lighting_condition", "normal")],
        ["Suspicious Objects", str(scan_data.get("suspicious_count", 0)), "Max Confidence", f"{scan_data.get('max_confidence', 0):.1f}%"],
    ]
    meta_table = Table(meta_rows, colWidths=[34 * mm, 53 * mm, 34 * mm, 53 * mm])
    meta_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
            ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    elements.append(meta_table)

    # Summary
    elements.append(Paragraph("Inspection Summary", section_style))
    elements.append(Paragraph(scan_data.get("inspection_summary", ""), body_style))

    # Visual Findings Table
    if findings:
        elements.append(Paragraph("Visual & Optical Inspection Details", section_style))
        f_rows = [["Object / Indicator", "Method", "Confidence", "Details"]]
        for f in findings:
            f_rows.append([
                Paragraph(str(f.get("object_label", "")), body_style),
                Paragraph(str(f.get("detection_method", "")), body_style),
                f"{float(f.get('confidence', 0)):.1f}%",
                Paragraph(str(f.get("details", "")), body_style),
            ])
        f_table = Table(f_rows, colWidths=[40 * mm, 34 * mm, 24 * mm, 76 * mm])
        f_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ])
        )
        elements.append(f_table)

    # Network Devices Table
    if network_devices:
        elements.append(Paragraph("Network Scan Devices", section_style))
        n_rows = [["Device / IP", "MAC / Vendor", "Status", "Assessment"]]
        for d in network_devices:
            flag = "SUSPICIOUS" if d.get("is_suspicious") else "Normal"
            n_rows.append([
                Paragraph(f"{d.get('device_name')}<br/>{d.get('ip_address')}", body_style),
                Paragraph(f"{d.get('mac_address') or 'N/A'}<br/>{d.get('manufacturer') or 'Unknown'}", body_style),
                flag,
                Paragraph(str(d.get("suspicion_reason") or ""), body_style),
            ])
        n_table = Table(n_rows, colWidths=[42 * mm, 42 * mm, 24 * mm, 66 * mm])
        n_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ])
        )
        elements.append(n_table)

    doc.build(elements)
    return output_path
