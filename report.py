"""Generate PDF reports for single-stock and multi-stock historical analysis."""

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
import math
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Paths and layout constants
BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

PAGE_MARGIN = 45
USABLE_WIDTH = A4[0] - 2 * PAGE_MARGIN  # ~505.27 pt

# Color palette
NAVY = colors.HexColor("#142B4A")
BLUE = colors.HexColor("#2463A6")
LIGHT_BLUE = colors.HexColor("#EAF2FA")
BACKGROUND = colors.HexColor("#F4F7FB")
DARK = colors.HexColor("#263445")
GREY = colors.HexColor("#68778A")
LIGHT_GREY = colors.HexColor("#E1E7EF")
GREEN = colors.HexColor("#16845B")
RED = colors.HexColor("#C43D4B")
WHITE = colors.white

PRICE_KEYS = {"last_close", "period_high", "period_low"}
PERCENT_KEYS = {
    "total_return_pct",
    "annualized_return_pct",
    "annualized_volatility_pct",
    "max_drawdown_pct",
}
METRIC_LABELS = [
    ("start_date", "Start Date"),
    ("end_date", "End Date"),
    ("last_close", "Latest Closing Price"),
    ("period_high", "Period High"),
    ("period_low", "Period Low"),
    ("total_return_pct", "Total Return"),
    ("annualized_return_pct", "Annualized Return"),
    ("annualized_volatility_pct", "Annualized Volatility"),
    ("sharpe_ratio", "Sharpe Ratio"),
    ("max_drawdown_pct", "Maximum Drawdown"),
    ("rsi_14", "RSI (14-Day)"),
    ("trend", "Trend"),
]
DISCLAIMER_TEXT = (
    "<b>IMPORTANT DISCLAIMER</b><br/><br/>"
    "This report is intended solely for educational and informational purposes. "
    "It presents historical stock market data and calculated financial metrics. "
    "It does not constitute personalized investment advice or a recommendation to "
    "buy, sell, or hold any security. Past performance does not guarantee future "
    "results. Investing involves risk, including the possible loss of principal."
)


# ---------------------------------------------------------------------------
# Formatting and document helpers
# ---------------------------------------------------------------------------

def safe_filename(name: str) -> str:
    """Return a filesystem-safe filename component."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", str(name))
    return cleaned.strip("_") or "stock"


def format_number(value, decimals: int = 2) -> str:
    """Format finite numeric values safely; return 'N/A' otherwise."""
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        number = float(value)
        return f"{number:,.{decimals}f}" if math.isfinite(number) else "N/A"
    except (ValueError, TypeError):
        return str(value)


def format_metric(key: str, value, price_prefix: str = "INR ") -> str:
    """Format a financial metric with appropriate units and precision."""
    if value is None or isinstance(value, bool):
        return "N/A"
    if key in PRICE_KEYS:
        formatted = format_number(value)
        return "N/A" if formatted == "N/A" else f"{price_prefix}{formatted}"
    if key in PERCENT_KEYS:
        formatted = format_number(value)
        return "N/A" if formatted == "N/A" else f"{formatted}%"
    if key in {"sharpe_ratio", "rsi_14"} or isinstance(value, float):
        return format_number(value)
    if key == "trend":
        return str(value).replace("_", " ").strip()
    return str(value)


def _format_correlation(value) -> str:
    """Format a correlation value to 3 decimal places, or 'N/A'."""
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        number = float(value)
        return f"{number:.3f}" if math.isfinite(number) else "N/A"
    except (ValueError, TypeError):
        return "N/A"


def make_paragraph(text, style) -> Paragraph:
    """Create a ReportLab Paragraph with XML-escaped dynamic text."""
    return Paragraph(escape(str(text)), style)


def draw_page(canvas, doc) -> None:
    """Draw the consistent top accent bar and footer on every page."""
    canvas.saveState()
    page_w, page_h = A4
    canvas.setFillColor(BLUE)
    canvas.rect(0, page_h - 7, page_w, 7, fill=1, stroke=0)
    canvas.setStrokeColor(LIGHT_GREY)
    canvas.setLineWidth(0.6)
    canvas.line(PAGE_MARGIN, 35, page_w - PAGE_MARGIN, 35)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(PAGE_MARGIN, 22, "FINANCIAL ANALYST | HISTORICAL MARKET RESEARCH")
    canvas.drawRightString(page_w - PAGE_MARGIN, 22, f"Page {doc.page}")
    canvas.restoreState()


def _build_styles(table_font: float = 8.5) -> dict:
    """Create the shared paragraph styles used across all reports."""
    base = getSampleStyleSheet()
    cell = ParagraphStyle(
        "Cell", parent=base["Normal"],
        fontSize=table_font, leading=table_font + 3, textColor=DARK,
    )
    return {
        "eyebrow": ParagraphStyle(
            "Eyebrow", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=9, textColor=BLUE, spaceAfter=8,
        ),
        "title": ParagraphStyle(
            "Title", parent=base["Title"],
            fontName="Helvetica-Bold", fontSize=24, leading=30,
            textColor=NAVY, alignment=TA_LEFT, spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle", parent=base["Normal"], fontSize=10, leading=15, textColor=GREY,
        ),
        "section": ParagraphStyle(
            "Section", parent=base["Heading2"],
            fontName="Helvetica-Bold", fontSize=14, leading=19,
            textColor=NAVY, spaceBefore=10, spaceAfter=8,
        ),
        "body": ParagraphStyle(
            "Body", parent=base["BodyText"],
            fontSize=9, leading=14, textColor=DARK, alignment=TA_LEFT,
        ),
        "small": ParagraphStyle(
            "Small", parent=base["Normal"], fontSize=8, leading=11, textColor=GREY,
        ),
        "header": ParagraphStyle(
            "TableHeader", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=table_font,
            leading=table_font + 2.5, textColor=WHITE,
        ),
        "cell": cell,
        "label": ParagraphStyle("TableLabel", parent=cell, fontName="Helvetica-Bold"),
        "card_label": ParagraphStyle(
            "CardLabel", parent=base["Normal"],
            fontName="Helvetica-Bold", fontSize=7, textColor=GREY,
        ),
        "normal": base["Normal"],
    }


def _make_doc(output_path: Path, title: str, subject: str) -> SimpleDocTemplate:
    """Create a configured A4 PDF document."""
    return SimpleDocTemplate(
        str(output_path), pagesize=A4,
        leftMargin=PAGE_MARGIN, rightMargin=PAGE_MARGIN,
        topMargin=38, bottomMargin=50,
        title=title, author="Financial Analyst MCP", subject=subject,
    )


def _add_header(story: list, styles: dict, title: str, subtitle: str) -> None:
    """Append the report title banner and horizontal divider."""
    story.extend([
        Spacer(1, 12),
        Paragraph("FINANCIAL RESEARCH REPORT", styles["eyebrow"]),
        make_paragraph(title, styles["title"]),
        make_paragraph(subtitle, styles["subtitle"]),
        Spacer(1, 12),
        HRFlowable(width="100%", thickness=1.2, color=LIGHT_GREY, spaceAfter=14),
    ])


def _add_overview_box(
    story: list, styles: dict, items: list[tuple[str, str]], col_widths: list[float],
) -> None:
    """Append a shaded summary metadata box."""
    rows = [
        [Paragraph(f"<b>{escape(label)}</b>", styles["small"]) for label, _ in items],
        [make_paragraph(value, styles["cell"]) for _, value in items],
    ]
    table = Table(rows, colWidths=col_widths)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BACKGROUND),
        ("BOX", (0, 0), (-1, -1), 0.7, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(table)


def _add_callout(story: list, styles: dict, text: str, pad: int = 8) -> None:
    """Append a light-blue bordered notice or disclaimer box."""
    box = Table([[text if isinstance(text, Paragraph) else make_paragraph(text, styles["small"])]],
                colWidths=[USABLE_WIDTH])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.7, BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    story.append(box)


def _make_data_table(
    rows: list, col_widths: list[float], pad_v: int = 6, highlight_diag: bool = False,
) -> Table:
    """Build a styled navy-header table with alternating row backgrounds."""
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, BACKGROUND]),
        ("GRID", (0, 0), (-1, -1), 0.4, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
    ]
    if highlight_diag:
        for i in range(1, len(rows)):
            cmds.append(("BACKGROUND", (i, i), (i, i), LIGHT_BLUE))
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle(cmds))
    return table


def _add_chart(
    story: list, styles: dict, chart_path: str | None,
    heading: str, caption: str, max_height: float,
) -> None:
    """Embed a chart image proportionally if the file exists."""
    if not chart_path:
        return
    chart_file = Path(chart_path)
    if not chart_file.is_absolute():
        chart_file = BASE_DIR / chart_file
    if not chart_file.is_file():
        return

    chart = Image(str(chart_file), width=6.5 * inch, height=max_height, kind="proportional")
    chart.hAlign = "CENTER"
    story.append(KeepTogether([
        Paragraph(heading, styles["section"]),
        Paragraph(caption, styles["small"]),
        Spacer(1, 8),
        chart,
        Spacer(1, 14),
    ]))


def _add_footer_sections(story: list, styles: dict, methodology: str) -> None:
    """Append Risk & Methodology, educational disclaimer, and timestamp."""
    disclaimer = Table([[Paragraph(DISCLAIMER_TEXT, styles["body"])]], colWidths=[USABLE_WIDTH])
    disclaimer.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.8, BLUE),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")
    story.extend([
        Paragraph("Risk &amp; Methodology", styles["section"]),
        Paragraph(methodology, styles["body"]),
        Spacer(1, 12),
        KeepTogether([Paragraph("Disclaimer", styles["section"]), disclaimer]),
        Spacer(1, 12),
        Paragraph(f"Report generated on: {timestamp}", styles["small"]),
    ])


def _snapshot_card(styles: dict, label: str, key: str, value) -> list:
    """Build one KPI card cell with sign-based color coding."""
    display = format_metric(key, value)
    if display == "N/A":
        color = GREY
    else:
        try:
            num = float(value)
            color = RED if num < 0 else GREEN if num > 0 else NAVY
        except (ValueError, TypeError):
            color = NAVY
    val_style = ParagraphStyle(
        f"CardVal_{key}", parent=styles["normal"],
        fontName="Helvetica-Bold", fontSize=15, textColor=color,
    )
    return [Paragraph(label.upper(), styles["card_label"]), Spacer(1, 5), Paragraph(display, val_style)]


def _resolve_tickers(tickers: list, comparison_metrics: dict) -> list[str]:
    """Deduplicate and match requested tickers to keys in comparison_metrics."""
    key_map = {str(k).upper(): str(k) for k in comparison_metrics}
    resolved: list[str] = []
    for raw in (tickers or list(comparison_metrics)):
        candidate = str(raw).strip()
        if not candidate:
            continue
        matched = candidate if candidate in comparison_metrics else key_map.get(candidate.upper())
        if matched and matched not in resolved:
            resolved.append(matched)
    return resolved or [str(k) for k in comparison_metrics]


# ---------------------------------------------------------------------------
# Public report generators
# ---------------------------------------------------------------------------

def generate_pdf_report(
    ticker: str,
    period: str,
    metrics: dict,
    chart_path: str | None = None,
) -> str:
    """Generate a PDF report for a single stock's historical analysis."""
    if not isinstance(metrics, dict):
        raise ValueError("Metrics must be provided as a dictionary.")

    output_path = REPORTS_DIR / f"{safe_filename(ticker)}_{safe_filename(period)}_report.pdf"
    doc = _make_doc(output_path, f"{ticker} Historical Stock Analysis", "Historical Stock Market Analysis")
    styles = _build_styles()
    story: list = []

    _add_header(story, styles, f"{ticker} Stock Analysis", "Historical performance and financial metrics")
    date_range = f"{metrics.get('start_date', 'N/A')} to {metrics.get('end_date', 'N/A')}"
    _add_overview_box(
        story, styles,
        [("STOCK", ticker), ("ANALYSIS PERIOD", period), ("DATA RANGE", date_range)],
        [USABLE_WIDTH * 0.25, USABLE_WIDTH * 0.25, USABLE_WIDTH * 0.50],
    )
    story.append(Spacer(1, 18))

    # 2x2 KPI snapshot cards
    story.append(Paragraph("Performance Snapshot", styles["section"]))
    snapshot_items = [
        ("Total Return", "total_return_pct"),
        ("Annualized Volatility", "annualized_volatility_pct"),
        ("Maximum Drawdown", "max_drawdown_pct"),
        ("Sharpe Ratio", "sharpe_ratio"),
    ]
    cards = [_snapshot_card(styles, lbl, key, metrics.get(key)) for lbl, key in snapshot_items]
    card_table = Table(
        [[cards[0], cards[1]], [cards[2], cards[3]]],
        colWidths=[USABLE_WIDTH / 2, USABLE_WIDTH / 2], rowHeights=[62, 62],
    )
    card_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("BOX", (0, 0), (-1, -1), 0.7, LIGHT_GREY),
        ("INNERGRID", (0, 0), (-1, -1), 0.7, LIGHT_GREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([card_table, Spacer(1, 16)])

    # Detailed financial metrics table
    story.append(Paragraph("Detailed Financial Metrics", styles["section"]))
    rows = [[Paragraph("METRIC", styles["header"]), Paragraph("VALUE", styles["header"])]]
    for key, label in METRIC_LABELS:
        if key in {"start_date", "end_date"}:
            continue
        rows.append([
            Paragraph(label, styles["cell"]),
            make_paragraph(format_metric(key, metrics.get(key)), styles["cell"]),
        ])
    story.extend([_make_data_table(rows, [USABLE_WIDTH / 2, USABLE_WIDTH / 2], pad_v=7), Spacer(1, 18)])

    _add_chart(
        story, styles, chart_path,
        "Historical Price Chart",
        "Historical stock price visualization provided by the analysis tools.",
        max_height=4.0 * inch,
    )
    _add_footer_sections(
        story, styles,
        "The financial metrics in this report are based on historical stock data and calculations "
        "returned by the analysis system. Volatility measures historical variability, maximum "
        "drawdown measures the largest peak-to-trough decline, and the Sharpe ratio reflects "
        "historical risk-adjusted performance under the risk-free-rate assumption used by the tool.",
    )
    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return str(output_path)


def generate_comparison_pdf_report(
    tickers: list,
    period: str,
    comparison_metrics: dict,
    correlation: dict,
    chart_path: str | None = None,
) -> str:
    """Generate a PDF report comparing multiple stocks.

    Expects `comparison_metrics` as returned by MCP `compare_stocks`:
    `{ticker: {metric_name: value, ...}, ...}`.
    """
    if not isinstance(comparison_metrics, dict) or not comparison_metrics:
        raise ValueError("Comparison metrics must be a non-empty dictionary.")
    correlation = {} if correlation is None else correlation
    if not isinstance(correlation, dict):
        raise ValueError("Correlation data must be a dictionary.")

    resolved = _resolve_tickers(tickers, comparison_metrics)
    if len(resolved) < 2:
        raise ValueError("At least two tickers are required for a comparison report.")

    period_label = str(period).strip() if period else "N/A"
    ticker_part = "_".join(safe_filename(t)[:24] for t in resolved)[:120] or "stocks"
    output_path = REPORTS_DIR / f"{ticker_part}_{safe_filename(period_label)[:20]}_comparison.pdf"

    doc = _make_doc(output_path, f"Stock Comparison: {', '.join(resolved)}", "Historical Stock Comparison Analysis")
    styles = _build_styles(table_font=7.5 if len(resolved) > 4 else 8.2)
    story: list = []

    _add_header(story, styles, "Stock Comparison Report", f"Historical side-by-side analysis of {', '.join(resolved)}")

    # Check date alignment across tickers
    date_ranges = {
        t: (str(d.get("start_date", "N/A")), str(d.get("end_date", "N/A")))
        for t in resolved if isinstance((d := comparison_metrics.get(t, {})), dict)
    }
    unique_ranges = set(date_ranges.values())
    if len(unique_ranges) == 1:
        start, end = next(iter(unique_ranges))
        range_text = f"{start} to {end}"
    else:
        range_text = "Differs across tickers (see note below)"

    _add_overview_box(
        story, styles,
        [("STOCKS COMPARED", ", ".join(resolved)), ("PERIOD", period_label), ("DATA RANGE", range_text)],
        [USABLE_WIDTH * 0.40, USABLE_WIDTH * 0.18, USABLE_WIDTH * 0.42],
    )
    if len(unique_ranges) > 1:
        details = "; ".join(f"{t}: {s} to {e}" for t, (s, e) in date_ranges.items())
        story.append(Spacer(1, 10))
        _add_callout(
            story, styles,
            f"DATE RANGE NOTE: Compared tickers do not share identical start/end dates. "
            f"Interpret relative performance and correlations accordingly ({details}).",
            pad=7,
        )
    story.append(Spacer(1, 14))

    # Metrics comparison table (known order + any extra keys from server.py)
    label_map = dict(METRIC_LABELS)
    extra_keys = [
        k for t in resolved if isinstance(comparison_metrics.get(t), dict)
        for k in comparison_metrics[t] if k not in label_map
    ]
    ordered_keys = [k for k, _ in METRIC_LABELS] + list(dict.fromkeys(extra_keys))

    metric_rows = [[make_paragraph("METRIC", styles["header"]), *[make_paragraph(t, styles["header"]) for t in resolved]]]
    for key in ordered_keys:
        label = label_map.get(key, key.replace("_", " ").title())
        if key in PRICE_KEYS:
            label += "*"
        row = [make_paragraph(label, styles["label"])]
        for t in resolved:
            data = comparison_metrics.get(t, {})
            val = data.get(key) if isinstance(data, dict) else None
            row.append(make_paragraph(format_metric(key, val, price_prefix=""), styles["cell"]))
        metric_rows.append(row)

    label_w = min(155.0, USABLE_WIDTH * 0.32)
    ticker_w = (USABLE_WIDTH - label_w) / len(resolved)
    story.extend([
        Paragraph("Financial Metrics Comparison", styles["section"]),
        _make_data_table(metric_rows, [label_w] + [ticker_w] * len(resolved)),
        Spacer(1, 4),
        Paragraph(
            "*Prices are displayed in each ticker's respective trading currency "
            "(currency metadata is not returned by compare_stocks).",
            styles["small"],
        ),
        Spacer(1, 12),
    ])

    # Daily return correlation matrix (kept together with caption)
    corr_rows = [[make_paragraph("TICKER", styles["header"]), *[make_paragraph(t, styles["header"]) for t in resolved]]]
    for t in resolved:
        t_corr = correlation.get(t, {})
        corr_rows.append([
            make_paragraph(t, styles["label"]),
            *[make_paragraph(_format_correlation(t_corr.get(other) if isinstance(t_corr, dict) else None), styles["cell"])
              for other in resolved],
        ])
    corr_label_w = min(130.0, USABLE_WIDTH * 0.28)
    corr_w = (USABLE_WIDTH - corr_label_w) / len(resolved)
    story.append(KeepTogether([
        Paragraph("Daily Return Correlation Matrix", styles["section"]),
        _make_data_table(corr_rows, [corr_label_w] + [corr_w] * len(resolved), pad_v=5, highlight_diag=True),
        Spacer(1, 4),
        Paragraph(
            "Correlation ranges from -1.000 (opposite daily moves) to +1.000 "
            "(identical direction). Computed pairwise across overlapping trading dates.",
            styles["small"],
        ),
        Spacer(1, 14),
    ]))

    _add_chart(
        story, styles, chart_path,
        "Relative Performance Chart",
        "Indexed closing prices normalized to 100 at the start of each ticker's retrieved history.",
        max_height=3.6 * inch,
    )
    _add_footer_sections(
        story, styles,
        "All figures in this report come directly from the MCP compare_stocks tool using "
        "historical market data. Annualized return and volatility assume 252 trading days "
        "per year. Correlation is calculated from daily percentage returns over overlapping "
        "dates. Maximum drawdown captures the largest historical peak-to-trough decline "
        "during each ticker's period.",
    )
    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    return str(output_path)
