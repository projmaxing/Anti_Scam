"""PDF investigation brief generation."""
from __future__ import annotations

import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from ..ml.risk_engine import BASE_WEIGHTS, engine_metadata
from ..models import Dataset, Listing
from .queries import dataset_overview

INK = colors.HexColor("#10231F")
MUTED = colors.HexColor("#5F6E69")
ACCENT = colors.HexColor("#0E8F6F")
LINE = colors.HexColor("#DDE3DF")
CRITICAL = colors.HexColor("#C53B2D")
HIGH = colors.HexColor("#D96A28")
MEDIUM = colors.HexColor("#C29112")
LOW = colors.HexColor("#207C5C")


def _category_color(category: str):
    return {"Critical": CRITICAL, "High": HIGH, "Medium": MEDIUM, "Low": LOW}.get(category, MUTED)


def _category_hex(category: str) -> str:
    return "#" + _category_color(category).hexval()[2:]


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 14 * mm, 192 * mm, 14 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 9.5 * mm, "TrustLens · Confidential investigation brief · Risk scores are decision support, not proof of fraud.")
    canvas.drawRightString(192 * mm, 9.5 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_dataset_report_pdf(db: Session, dataset: Dataset, analyst_name: str) -> bytes:
    overview = dataset_overview(db, dataset)
    kpis = overview["kpis"]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=20 * mm,
        title=f"TrustLens report · {dataset.name}",
        author="TrustLens",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TLTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=INK, spaceAfter=4 * mm, alignment=0)
    subtitle_style = ParagraphStyle("TLSub", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, leading=13, textColor=MUTED, spaceAfter=5 * mm)
    h2 = ParagraphStyle("TLH2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=INK, spaceBefore=5 * mm, spaceAfter=2.5 * mm)
    body = ParagraphStyle("TLBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=9, leading=13, textColor=INK)
    small = ParagraphStyle("TLSmall", parent=body, fontSize=7.8, leading=10.5)
    small_muted = ParagraphStyle("TLSmallMuted", parent=small, textColor=MUTED)
    cell = ParagraphStyle("TLCell", parent=body, fontSize=7.8, leading=10)
    cell_bold = ParagraphStyle("TLCellBold", parent=cell, fontName="Helvetica-Bold")
    kpi_style = ParagraphStyle("TLKpi", parent=body, fontSize=8, leading=10.5, textColor=MUTED)
    kpi_value = ParagraphStyle("TLKpiValue", parent=body, fontName="Helvetica-Bold", fontSize=17, leading=20, textColor=INK, spaceAfter=1)

    story = []
    story.append(Paragraph("TrustLens Investigation Brief", title_style))
    story.append(
        Paragraph(
            f"<b>{escape(dataset.name)}</b> · Source file: {escape(dataset.original_filename)} · "
            f"Prepared for {escape(analyst_name)} · {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}",
            subtitle_style,
        )
    )

    # ---- KPI cards as a table ----------------------------------------------
    cards = [
        (f"{kpis['total_listings']}", "Listings analysed"),
        (f"{kpis['suspicious_listings']}", "Suspicious listings (High + Critical)"),
        (f"{kpis['flagged_reviews']} / {kpis['total_reviews']}", "Reviews flagged"),
        (f"{kpis['coordinated_accounts']}", "Accounts in coordinated clusters"),
    ]
    card_cells = [[Paragraph(value, kpi_value), Paragraph(value, kpi_value)] for value, _ in cards]
    label_cells = [[Paragraph(cards[0][1], kpi_style), Paragraph(cards[1][1], kpi_style)], [Paragraph(cards[2][1], kpi_style), Paragraph(cards[3][1], kpi_style)]]
    kpi_table = Table([[card_cells[0][0], card_cells[1][0], card_cells[2][0], card_cells[3][0]], [label_cells[0][0], label_cells[0][1], label_cells[1][0], label_cells[1][1]]], colWidths=[43.5 * mm] * 4)
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F6F4")),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 0),
        ("TOPPADDING", (0, 1), (-1, 1), 0),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
    ]))
    story.append(kpi_table)

    # ---- Executive summary --------------------------------------------------
    story.append(Paragraph("1. Executive summary", h2))
    top_campaign_text = ""
    if overview["top_campaigns"]:
        first = overview["top_campaigns"][0]
        top_campaign_text = (
            f" The strongest coordination cluster is <b>{escape(first['label'])}</b> with "
            f"{first['account_count']} accounts, {first['review_count']} reviews and {first['confidence'] * 100:.0f}% confidence."
        )
    story.append(
        Paragraph(
            f"TrustLens analysed {kpis['total_listings']} listings and {kpis['total_reviews']} reviews. "
            f"<b>{kpis['suspicious_listings']} listings ({kpis['suspicious_share']:.1f}%)</b> are rated High or Critical risk, "
            f"{kpis['flagged_reviews']} reviews crossed the review-language flag threshold, and "
            f"{kpis['coordinated_accounts']} accounts belong to coordination clusters.{top_campaign_text} "
            f"The mean listing risk score is {kpis['mean_risk']:.1f}/100.",
            body,
        )
    )

    # ---- Risk distribution --------------------------------------------------
    story.append(Paragraph("2. Risk distribution", h2))
    risk_rows = [[Paragraph("Risk band", cell_bold), Paragraph("Listings", cell_bold), Paragraph("Share", cell_bold)]]
    for row in overview["risk_distribution"]:
        risk_rows.append([
            Paragraph(f"<font color='{_category_hex(row['category'])}'><b>{row['category']}</b></font>", cell),
            Paragraph(str(row["count"]), cell),
            Paragraph(f"{row['percentage']:.1f}%", cell),
        ])
    risk_table = Table(risk_rows, colWidths=[70 * mm, 40 * mm, 40 * mm])
    risk_table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(risk_table)

    # ---- Priority queue -----------------------------------------------------
    story.append(Paragraph("3. Priority queue", h2))
    listings = (
        db.query(Listing)
        .filter(Listing.dataset_id == dataset.id, Listing.risk_category.in_(["Critical", "High"]))
        .order_by(Listing.risk_score.desc(), Listing.external_id.asc())
        .limit(15)
        .all()
    )
    if listings:
        queue_rows = [[Paragraph("ID", cell_bold), Paragraph("Listing", cell_bold), Paragraph("Risk", cell_bold), Paragraph("Band", cell_bold), Paragraph("Primary reason", cell_bold), Paragraph("Status", cell_bold)]]
        for listing in listings:
            primary = next((reason for reason in (listing.reasons or []) if reason.get("severity") != "info"), (listing.reasons or [{}])[0])
            queue_rows.append([
                Paragraph(escape(listing.external_id), cell),
                Paragraph(escape(listing.title[:70]), cell),
                Paragraph(f"<b>{listing.risk_score:.0f}</b>", cell),
                Paragraph(f"<font color='{_category_hex(listing.risk_category)}'><b>{listing.risk_category}</b></font>", cell),
                Paragraph(escape(str(primary.get("title", "—"))), cell),
                Paragraph(escape(listing.status.title()), cell),
            ])
        queue_table = Table(queue_rows, colWidths=[21 * mm, 49 * mm, 10 * mm, 16 * mm, 52 * mm, 17 * mm], repeatRows=1)
        queue_table.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, 0), 0.7, INK),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(queue_table)
        story.append(Spacer(1, 2 * mm))
        story.append(Paragraph("Listings below the High threshold are available in the dashboard and CSV export.", small_muted))
    else:
        story.append(Paragraph("No listings are rated High or Critical in this dataset.", body))

    # ---- Campaigns ----------------------------------------------------------
    story.append(Paragraph("4. Coordinated activity", h2))
    if overview["campaigns"]:
        for campaign in overview["campaigns"]:
            story.append(
                Paragraph(
                    f"<b>{escape(campaign['label'])}</b> · confidence {campaign['confidence'] * 100:.0f}% · "
                    f"{campaign['account_count']} accounts · {campaign['review_count']} reviews · {campaign['listing_count']} listings",
                    body,
                )
            )
            story.append(Paragraph(escape(campaign["summary"]), small))
            story.append(Spacer(1, 2 * mm))
    else:
        story.append(Paragraph("No coordinated activity clusters met the detection rule in this dataset.", body))

    # ---- Model transparency --------------------------------------------------
    story.append(PageBreak())
    story.append(Paragraph("5. Model transparency and limitations", h2))
    engine = engine_metadata()
    story.append(
        Paragraph(
            "TrustLens keeps content and behaviour analysis separate. AI-generated text, paid fake reviews and automated accounts "
            "are different phenomena, so each module is scored independently. The Trust Intelligence Engine combines the module "
            f"scores with these base weights: image {BASE_WEIGHTS['image'] * 100:.0f}%, review {BASE_WEIGHTS['review'] * 100:.0f}%, "
            f"behaviour {BASE_WEIGHTS['behavior'] * 100:.0f}%. A module without input keeps its weight and adds 0 points, so missing evidence never amplifies another signal.",
            body,
        )
    )
    model_rows = [
        [Paragraph("Module", cell_bold), Paragraph("Method", cell_bold), Paragraph("Validation / reported evidence", cell_bold)],
        [Paragraph("Image authenticity", cell), Paragraph("Swin Transformer image classifier (ONNX), 224×224 input, int8 quantised, with auxiliary ELA, noise and metadata checks.", cell), Paragraph("Upstream in-domain test: accuracy 98.2%, F1 98.2%. Out-of-domain accuracy is lower (e.g. Imagen 75.6%). These are author-reported values, not re-measured here.", cell)],
        [Paragraph("Review language", cell), Paragraph("TF-IDF word 1-2 grams + character 3-5 grams with logistic regression, trained on 16,776 DIFrauD Amazon product reviews.", cell), Paragraph("Held-out test (n=2,098): accuracy 66.2%, precision 65.1%, recall 70.1%, F1 67.5%, ROC-AUC 0.728, calibration error 0.026.", cell)],
        [Paragraph("Reviewer behaviour", cell), Paragraph("Isolation Forest on nine account-behaviour features plus a coordination graph based on near-duplicate text and 30-minute co-review bursts.", cell), Paragraph("Unsupervised. Anomaly scores are relative to the uploaded dataset. Clusters require repeated text plus burst activity on at least two listings.", cell)],
    ]
    model_table = Table(model_rows, colWidths=[28 * mm, 70 * mm, 67 * mm], repeatRows=1)
    model_table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, INK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(model_table)
    story.append(Paragraph("Key limitations", h2))
    limitations = [
        "All scores are probabilities or relative anomaly scores. They are decision support, not proof of fraud or intent.",
        "The review classifier was trained on English Amazon reviews. Performance on other categories, languages or newer review styles can be lower.",
        "The image classifier evaluates the whole image, not small edited regions. Compression, filters and heavy retouching change scores. The current image model is licensed for non-commercial use.",
        "Coordination clusters show that accounts acted together. They do not prove that every account is automated.",
        "This MVP analyses datasets synchronously with a limit of 2,000 listings and 5,000 reviews per upload.",
    ]
    for item in limitations:
        story.append(Paragraph(f"• {escape(item)}", small))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(f"Trust Intelligence Engine v{engine['version']} · Risk bands: Critical ≥75, High 55–74.9, Medium 30–54.9, Low <30.", small_muted))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()
