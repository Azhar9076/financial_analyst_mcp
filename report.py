"""Generate PDF reports for historical stock analysis."""

from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
)


REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def safe_filename(name: str) -> str:
    """Remove unsafe characters from filenames."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


def generate_pdf_report(
    ticker: str,
    period: str,
    metrics: dict,
    chart_path: str | None = None,
) -> str:
    """Generate a PDF report using calculated stock metrics."""

    filename = f"{safe_filename(ticker)}_{safe_filename(period)}_report.pdf"
    output_path = REPORTS_DIR / filename

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    story = []

    # Report title
    story.append(
        Paragraph(f"{ticker} Stock Analysis Report", title_style)
    )
    story.append(Spacer(1, 12))

    # Report period
    story.append(
        Paragraph(
            f"<b>Requested period:</b> {period}<br/>"
            f"<b>Data range:</b> {metrics.get('start_date', 'N/A')} "
            f"to {metrics.get('end_date', 'N/A')}",
            styles["Normal"],
        )
    )
    story.append(Spacer(1, 18))

    # Financial metrics
    story.append(Paragraph("Financial Metrics", styles["Heading2"]))

    metric_labels = {
        "last_close": "Latest Closing Price",
        "period_high": "Period High",
        "period_low": "Period Low",
        "total_return_pct": "Total Return (%)",
        "annualized_return_pct": "Annualized Return (%)",
        "annualized_volatility_pct": "Annualized Volatility (%)",
        "sharpe_ratio": "Sharpe Ratio",
        "max_drawdown_pct": "Maximum Drawdown (%)",
        "rsi_14": "RSI (14)",
        "trend": "Trend",
    }

    table_data = [["Metric", "Value"]]

    for key, label in metric_labels.items():
        value = metrics.get(key, "N/A")

        if value is None:
            value = "N/A"

        table_data.append([label, str(value)])

    table = Table(table_data, colWidths=[230, 230])

    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )

    story.append(table)
    story.append(Spacer(1, 20))

    # Include chart if available
    if chart_path and Path(chart_path).is_file():
        story.append(
            Paragraph("Historical Price Chart", styles["Heading2"])
        )
        story.append(Spacer(1, 8))

        chart = Image(chart_path, width=6.3 * inch, height=4.6 * inch)
        story.append(chart)
        story.append(Spacer(1, 15))

    # Disclaimer
    story.append(Paragraph("Disclaimer", styles["Heading2"]))
    story.append(
        Paragraph(
            "This report is for educational and informational purposes only. "
            "It presents historical stock data and calculated metrics. "
            "Past performance does not guarantee future results. "
            "This report does not provide personalized investment advice "
            "or recommendations to buy, sell, or hold securities.",
            styles["Normal"],
        )
    )

    doc.build(story)

    return str(output_path)