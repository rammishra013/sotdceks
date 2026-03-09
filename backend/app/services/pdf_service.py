"""
PDF Report Builder — Vibra360AI Bearing Condition Assessment.

Layout
------
Page 1+  : Report header (title + basic info) → Observations → Analysis → Recommendations
Annexure : Parameter table → Assessment summary → Fault frequencies → ALL plots
"""

from __future__ import annotations

import io
import os
import tempfile
from typing import Any

from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Static assets
# ---------------------------------------------------------------------------
_HERE     = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(_HERE, "..", "static", "logo.png")

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
PRIMARY  = HexColor("#1B3A6B")   # Deep navy
ACCENT   = HexColor("#2E86AB")   # Corporate teal
GREEN    = HexColor("#10B981")   # Accent green
TEXT     = HexColor("#2D3748")   # Body text
MUTED    = HexColor("#64748B")   # Muted text
LIGHT_BG = HexColor("#F7F9FC")   # Alternate row / light panel
BORDER   = HexColor("#CBD5E1")   # Table borders
WHITE    = white

# Risk palette
_RISK_BG = {1: HexColor("#D1FAE5"), 2: HexColor("#FEF9C3"),
             3: HexColor("#FFEDD5"), 4: HexColor("#FEE2E2")}
_RISK_FG = {1: HexColor("#065F46"), 2: HexColor("#92400E"),
             3: HexColor("#9A3412"), 4: HexColor("#991B1B")}

RISK_LABELS = {1: "Low", 2: "Moderate", 3: "High", 4: "Critical"}

def _rbg(s: int) -> HexColor: return _RISK_BG.get(s, _RISK_BG[1])
def _rfg(s: int) -> HexColor: return _RISK_FG.get(s, _RISK_FG[1])

# ---------------------------------------------------------------------------
# Page geometry
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = A4
L_MAR = R_MAR = 50
T_MAR = 78    # header height
B_MAR = 52    # footer height
CW = PAGE_W - L_MAR - R_MAR   # usable content width ≈ 495 pt

# ---------------------------------------------------------------------------
# Plot metadata
# ---------------------------------------------------------------------------
PLOT_CAPTIONS = {
    "waveform_comparison":        "Time Waveform Comparison — Baseline vs. Current",
    "waveform_overlay":           "Time Waveform Overlay — Baseline vs. Current",
    "baseline_envelope_spectrum": "Baseline Envelope Spectrum",
    "eval_envelope_spectrum":     "Current Envelope Spectrum",
    "baseline_fft":               "Baseline FFT Spectrum",
    "current_fft":                "Current FFT Spectrum with Fault Frequency Annotations",
    "harmonic":                   "Harmonic Energy Comparison (BPFO, BPFI, BSF, FTF)",
    "harmonic_progression":       "Harmonic Fault Progression — % Increase from Baseline",
    "sideband":                   "Sideband Energy Comparison",
    "sideband_progression":       "Sideband Fault Progression — % Increase from Baseline",
    "baseline_kurtogram":         "Kurtogram Heatmap — Baseline Measurement",
    "current_kurtogram":          "Kurtogram Heatmap — Current Measurement",
    "time_domain":                "Time-Domain Features Comparison — Baseline vs. Current",
}

# Desired display order of plots in annexure
PLOT_ORDER = [
    "waveform_comparison",
    "waveform_overlay",
    "baseline_envelope_spectrum",
    "eval_envelope_spectrum",
    "baseline_fft",
    "current_fft",
    "time_domain",
    "harmonic",
    "harmonic_progression",
    "sideband",
    "sideband_progression",
    "baseline_kurtogram",
    "current_kurtogram",
]

# ---------------------------------------------------------------------------
# Header / Footer canvas callbacks
# ---------------------------------------------------------------------------
def _draw_header(canvas: Any, _doc: Any) -> None:
    canvas.saveState()

    # Gradient top bar: navy → teal
    steps, bar_y, bar_h = 60, PAGE_H - 20, 6
    sw = PAGE_W / steps
    r1, g1, b1 = PRIMARY.red, PRIMARY.green, PRIMARY.blue
    r2, g2, b2 = ACCENT.red,  ACCENT.green,  ACCENT.blue
    for i in range(steps):
        t = i / (steps - 1)
        canvas.setFillColorRGB(r1+(r2-r1)*t, g1+(g2-g1)*t, b1+(b2-b1)*t)
        canvas.rect(i*sw, bar_y, sw+0.5, bar_h, fill=1, stroke=0)

    # Logo (left)
    logo_y = PAGE_H - 58
    if os.path.exists(LOGO_PATH):
        try:
            canvas.drawImage(LOGO_PATH, L_MAR, logo_y,
                             height=28, preserveAspectRatio=True,
                             anchor="sw", mask="auto")
        except Exception:
            canvas.setFont("Helvetica-Bold", 10)
            canvas.setFillColor(PRIMARY)
            canvas.drawString(L_MAR, logo_y + 8, "OpEx360AI")
    else:
        canvas.setFont("Helvetica-Bold", 10)
        canvas.setFillColor(PRIMARY)
        canvas.drawString(L_MAR, logo_y + 8, "OpEx360AI")

    # Right labels
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(PRIMARY)
    canvas.drawRightString(PAGE_W - R_MAR, PAGE_H - 38, "Bearing Condition Assessment Report")
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(PAGE_W - R_MAR, PAGE_H - 50, "NEXORA  |  Intelligent Condition Monitoring")

    # Thin separator
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(L_MAR, PAGE_H - 63, PAGE_W - R_MAR, PAGE_H - 63)

    canvas.restoreState()


def _draw_footer(canvas: Any, doc: Any) -> None:
    canvas.saveState()

    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(L_MAR, 42, PAGE_W - R_MAR, 42)

    canvas.setFillColor(PRIMARY)
    canvas.rect(0, 26, PAGE_W, 4, fill=1, stroke=0)

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(L_MAR, 47, "Confidential — For Internal Use Only")

    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(TEXT)
    canvas.drawCentredString(PAGE_W / 2, 47, f"Page {doc.page}")

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(PAGE_W - R_MAR, 47, "Powered by NEXORA  |  OpEx360AI")

    canvas.restoreState()


def _both(canvas: Any, doc: Any) -> None:
    _draw_header(canvas, doc)
    _draw_footer(canvas, doc)


# ---------------------------------------------------------------------------
# PDFReportBuilder
# ---------------------------------------------------------------------------
class PDFReportBuilder:
    """Builds the Vibra360AI bearing-condition PDF and returns raw bytes."""

    def __init__(self) -> None:
        self.styles = getSampleStyleSheet()
        self._reg()

    # ── styles ────────────────────────────────────────────────────────────────
    def _reg(self) -> None:
        S = self.styles

        def add(name, **kw):
            S.add(ParagraphStyle(name, **kw))

        add("RptTitle",
            fontSize=16, fontName="Helvetica-Bold", textColor=PRIMARY,
            alignment=TA_CENTER, leading=20, spaceAfter=2)
        add("RptSub",
            fontSize=9, fontName="Helvetica", textColor=MUTED,
            alignment=TA_CENTER, leading=12, spaceAfter=0)
        add("SecHdr",       # dark bar section title
            fontSize=9, fontName="Helvetica-Bold", textColor=WHITE, leading=12)
        add("SecHdrAccent", # teal bar section title
            fontSize=9, fontName="Helvetica-Bold", textColor=WHITE, leading=12)
        add("AINum",
            fontSize=16, fontName="Helvetica-Bold", textColor=ACCENT, leading=20)
        add("AITitle",
            fontSize=10, fontName="Helvetica-Bold", textColor=PRIMARY, leading=14)
        add("AISub",
            fontSize=7.5, fontName="Helvetica-Oblique", textColor=MUTED, leading=10, spaceAfter=3)
        add("AIBullet",
            fontSize=8.5, fontName="Helvetica", textColor=TEXT, leading=13,
            leftIndent=12, spaceBefore=1, spaceAfter=1, alignment=TA_LEFT)
        add("FigCap",
            fontSize=7.5, fontName="Helvetica-Oblique", textColor=MUTED,
            alignment=TA_CENTER, spaceBefore=3, spaceAfter=8)
        add("TblHdrL",
            fontSize=8, fontName="Helvetica-Bold", textColor=WHITE, leading=11)
        add("TblHdrC",
            fontSize=8, fontName="Helvetica-Bold", textColor=WHITE,
            alignment=TA_CENTER, leading=11)
        add("TblCell",
            fontSize=8, fontName="Helvetica", textColor=TEXT, leading=11)
        add("TblCellC",
            fontSize=8, fontName="Helvetica", textColor=TEXT,
            alignment=TA_CENTER, leading=11)
        add("TblCellB",
            fontSize=8, fontName="Helvetica-Bold", textColor=TEXT, leading=11)
        add("AnnexTitle",
            fontSize=22, fontName="Helvetica-Bold", textColor=PRIMARY,
            alignment=TA_CENTER, leading=26, spaceAfter=4)
        add("AnnexSub",
            fontSize=9, fontName="Helvetica", textColor=MUTED,
            alignment=TA_CENTER, leading=12, spaceAfter=0)
        add("SmallNote",
            fontSize=7, fontName="Helvetica-Oblique", textColor=MUTED,
            alignment=TA_CENTER, leading=10)

    # ── helpers ───────────────────────────────────────────────────────────────
    def _bar(self, title: str, color: HexColor = None) -> Table:
        """Full-width coloured section-header bar."""
        bg = color or PRIMARY
        t = Table([[Paragraph(title, self.styles["SecHdr"])]],
                  colWidths=[CW], rowHeights=[18])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), bg),
            ("LEFTPADDING",   (0, 0), (-1, -1), 8),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ]))
        return t

    def _hr(self, color: HexColor = None, thick: float = 0.5) -> HRFlowable:
        return HRFlowable(width=CW, thickness=thick, color=color or BORDER,
                          spaceBefore=0, spaceAfter=0)

    # ── public ────────────────────────────────────────────────────────────────
    def build(
        self,
        equipment_info: dict[str, str],
        parameters: list[dict[str, Any]],
        overall_score: float,
        condition_stage: int,
        condition_label: str,
        recommendation: str,
        fault_freqs_hz: dict[str, float] | None = None,
        plot_images: dict[str, bytes] | None = None,
        observations_text: str = "",
        analysis_text: str = "",
        recommendations_text: str = "",
        analyst_name: str = "",
        analysis_datetime: str = "",
    ) -> bytes:
        story: list[Any] = []

        # ── Section 1: Title + info + Obs/Ana/Rec ─────────────────────────
        self._report_header(story, equipment_info, overall_score, condition_stage, condition_label, analysis_datetime)
        self._ai_sections(story, observations_text, analysis_text, recommendations_text, analyst_name)

        # ── Section 2: Annexure ───────────────────────────────────────────
        story.append(PageBreak())
        self._annexure_header(story)
        self._parameter_table(story, parameters)
        self._summary_block(story, overall_score, condition_stage, condition_label, recommendation)
        if fault_freqs_hz:
            self._fault_freqs(story, fault_freqs_hz)
        if plot_images:
            self._all_plots(story, plot_images)

        # ── Render ────────────────────────────────────────────────────────
        tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
        path = tmp.name
        tmp.close()
        try:
            doc = SimpleDocTemplate(path, pagesize=A4,
                                    leftMargin=L_MAR, rightMargin=R_MAR,
                                    topMargin=T_MAR,  bottomMargin=B_MAR)
            doc.build(story, onFirstPage=_both, onLaterPages=_both)
            with open(path, "rb") as fh:
                return fh.read()
        finally:
            import os as _os
            try: _os.unlink(path)
            except OSError: pass

    # ── Report header (title + info strip + condition badge) ──────────────────
    def _report_header(
        self, story: list,
        info: dict[str, str],
        overall_score: float,
        condition_stage: int,
        condition_label: str,
        analysis_datetime: str = "",
    ) -> None:
        # Main title
        story.append(Paragraph("Bearing Condition Assessment", self.styles["RptTitle"]))
        story.append(Paragraph("NEXORA  —  AI-Powered Predictive Maintenance", self.styles["RptSub"]))
        story.append(Spacer(1, 6))
        story.append(self._hr(PRIMARY, 1.5))
        story.append(Spacer(1, 6))

        # Info strip: two-column table (label | value | label | value)
        ls = ParagraphStyle("_il", fontSize=8, fontName="Helvetica-Bold",
                            textColor=WHITE, leading=11)
        vs = ParagraphStyle("_iv", fontSize=8, fontName="Helvetica",
                            textColor=TEXT, leading=11)

        info_rows = [
            [Paragraph("Location",         ls), Paragraph(info.get("location", "—"),         vs),
             Paragraph("Machine",          ls), Paragraph(info.get("name", "—"),              vs)],
            [Paragraph("Bearing Position", ls), Paragraph(info.get("bearing_position", "—"), vs),
             Paragraph("Assessment Date",  ls), Paragraph(info.get("assessment_date", "—"),  vs)],
            [Paragraph("Baseline Date",    ls), Paragraph(info.get("baseline_date", "—"),    vs),
             Paragraph("Analysis Date &amp; Time", ls), Paragraph(analysis_datetime or "—",  vs)],
        ]

        c1 = CW * 0.18   # label col
        c2 = CW * 0.32   # value col
        info_tbl = Table(info_rows, colWidths=[c1, c2, c1, c2])
        info_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), PRIMARY),
            ("BACKGROUND", (2, 0), (2, -1), PRIMARY),
            ("BACKGROUND", (1, 0), (1, -1), LIGHT_BG),
            ("BACKGROUND", (3, 0), (3, -1), LIGHT_BG),
            ("GRID",       (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING",    (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING",   (0, 0), (-1, -1), 7),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 7),
        ]))
        story.append(info_tbl)
        story.append(Spacer(1, 6))

        # Condition badge
        cond_fg = _rfg(condition_stage)
        cond_bg = _rbg(condition_stage)
        badge_s = ParagraphStyle("_badge", fontSize=8.5, fontName="Helvetica-Bold",
                                 textColor=cond_fg, alignment=TA_CENTER, leading=12)
        badge = Table(
            [[Paragraph(
                f"Overall Condition: {condition_label.upper()}  \u2502  "
                f"Stage {condition_stage}  \u2502  Health Score: {overall_score:.1f} / 100",
                badge_s,
            )]],
            colWidths=[CW], rowHeights=[20],
        )
        badge.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), cond_bg),
            ("BOX",           (0, 0), (-1, -1), 0.8, cond_fg),
            ("TOPPADDING",    (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(badge)
        story.append(Spacer(1, 10))

    # ── Observations / Analysis / Recommendations ─────────────────────────────
    def _ai_sections(
        self, story: list,
        obs: str, ana: str, rec: str,
        analyst_name: str = "",
    ) -> None:
        defs = [
            ("01", "OBSERVATIONS",    "Measured parameters & baseline comparison",                obs),
            ("02", "ANALYSIS",        "Fault identification & failure mechanism interpretation",   ana),
            ("03", "RECOMMENDATIONS", "Actionable maintenance strategy",                          rec),
        ]

        for num, title, subtitle, body in defs:
            # Number + title inline
            hdr = Table(
                [[Paragraph(num, self.styles["AINum"]),
                  Table([[Paragraph(title,    self.styles["AITitle"])],
                         [Paragraph(subtitle, self.styles["AISub"])]],
                        colWidths=[CW - 0.5*inch])]],
                colWidths=[0.5*inch, CW - 0.5*inch],
            )
            hdr.setStyle(TableStyle([
                ("VALIGN",       (0,0), (-1,-1), "TOP"),
                ("LEFTPADDING",  (0,0), (-1,-1), 0),
                ("RIGHTPADDING", (0,0), (-1,-1), 0),
                ("TOPPADDING",   (0,0), (-1,-1), 0),
                ("BOTTOMPADDING",(0,0), (-1,-1), 0),
            ]))

            divider = self._hr(ACCENT, 1)

            bullets: list[Any] = []
            if body and body.strip():
                for line in body.strip().split("\n"):
                    cleaned = line.strip().lstrip("-*\u2022\u00b7 ")
                    if cleaned:
                        bullets.append(Paragraph(
                            f'<font color="#2E86AB">\u25b8</font>\u2002{cleaned}',
                            self.styles["AIBullet"],
                        ))
            else:
                bullets.append(Paragraph(
                    '<font color="#94A3B8"><i>No data available.</i></font>',
                    self.styles["AIBullet"],
                ))

            block = KeepTogether(
                [hdr, Spacer(1, 2), divider, Spacer(1, 4)]
                + bullets
                + [Spacer(1, 8)]
            )
            story.append(block)

        # Analyst name after recommendations
        if analyst_name:
            analyst_s = ParagraphStyle("_an", fontSize=8, fontName="Helvetica-Bold",
                                       textColor=ACCENT, leading=11)
            story.append(Paragraph(f"Analysed By: {analyst_name}", analyst_s))
            story.append(Spacer(1, 6))

    # ── Annexure divider ──────────────────────────────────────────────────────
    def _annexure_header(self, story: list) -> None:
        story.append(self._hr(PRIMARY, 2))
        story.append(Spacer(1, 8))
        story.append(Paragraph("ANNEXURE", self.styles["AnnexTitle"]))
        story.append(Paragraph(
            "Parameter Assessment  |  Assessment Summary  |  Vibration Analysis Plots",
            self.styles["AnnexSub"],
        ))
        story.append(Spacer(1, 8))
        story.append(self._hr(PRIMARY, 2))
        story.append(Spacer(1, 10))

    # ── Parameter assessment table ────────────────────────────────────────────
    def _parameter_table(self, story: list, parameters: list[dict[str, Any]]) -> None:
        story.append(self._bar("PARAMETER ASSESSMENT"))
        story.append(Spacer(1, 4))

        hl = self.styles["TblHdrL"]
        hc = self.styles["TblHdrC"]
        cc = self.styles["TblCellC"]
        cl = self.styles["TblCell"]

        hdr = [
            Paragraph("Parameter",    hl),
            Paragraph("Baseline",     hc),
            Paragraph("Current",      hc),
            Paragraph("Variance",     hc),
            Paragraph("Stage",        hc),
            Paragraph("Risk",         hc),
        ]
        rows: list[list[Any]] = [hdr]
        risk_cells: list[tuple[int, int]] = []   # (row_idx, severity)

        col_w = [CW * f for f in [0.34, 0.12, 0.12, 0.13, 0.13, 0.16]]

        for i, p in enumerate(parameters):
            r_idx  = i + 1   # +1 for header
            sev    = p.get("severity_level", 1)
            bline  = p.get("baseline_value")
            cur    = p.get("eval_value")
            var    = p.get("variance_pct", 0.0)
            pid    = p.get("id", r_idx)
            pname  = p.get("name", "")

            if isinstance(bline, (int, float)):
                b_s = f"{bline:.3f}"
            elif bline is not None:
                b_s = str(bline)
            else:
                b_s = "—"
            if isinstance(cur, (int, float)):
                c_s = f"{cur:.3f}"
            elif cur is not None:
                c_s = str(cur)
            else:
                c_s = "—"
            arrow = ""
            if var > 0:
                arrow = "▲"
            elif var < 0:
                arrow = "▼"
            v_s   = f"{arrow} {abs(var):.1f}%" if var != 0 else "—"

            risk_cells.append((r_idx, sev))
            rows.append([
                Paragraph(f"<b>{pid}.</b> {pname}", cl),
                Paragraph(b_s,             cc),
                Paragraph(c_s,             cc),
                Paragraph(v_s,             cc),
                Paragraph(f"Stage {sev}",  cc),
                Paragraph(RISK_LABELS.get(sev, "—"), cc),
            ])

        tbl = Table(rows, colWidths=col_w)
        ts = TableStyle([
            ("BACKGROUND",     (0,0), (-1,0),  PRIMARY),
            ("GRID",           (0,0), (-1,-1), 0.4, BORDER),
            ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING",     (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",  (0,0), (-1,-1), 4),
            ("LEFTPADDING",    (0,0), (-1,-1), 5),
            ("RIGHTPADDING",   (0,0), (-1,-1), 5),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_BG]),
        ])
        for (ri, sev) in risk_cells:
            ts.add("BACKGROUND", (5, ri), (5, ri), _rbg(sev))
            ts.add("TEXTCOLOR",  (5, ri), (5, ri), _rfg(sev))
        tbl.setStyle(ts)
        story.append(tbl)
        story.append(Spacer(1, 8))

    # ── Assessment summary + recommendation ───────────────────────────────────
    def _summary_block(
        self, story: list,
        overall_score: float, stage: int, label: str, recommendation: str,
    ) -> None:
        story.append(self._bar("ASSESSMENT SUMMARY"))
        story.append(Spacer(1, 4))

        lbl_s = ParagraphStyle("_sl", fontSize=8, fontName="Helvetica-Bold",
                               textColor=WHITE, leading=11)
        val_s = ParagraphStyle("_sv", fontSize=8, fontName="Helvetica",
                               textColor=TEXT, leading=11)
        val_c = ParagraphStyle("_sc", fontSize=8, fontName="Helvetica-Bold",
                               textColor=_rfg(stage), leading=11)

        c1, c2 = CW * 0.30, CW * 0.70
        rows = [
            [Paragraph("Overall Health Score", lbl_s),
             Paragraph(f"{overall_score:.2f} / 100", val_s)],
            [Paragraph("Condition Stage",       lbl_s),
             Paragraph(f"Stage {stage} — {label}", val_c)],
            [Paragraph("Risk Level",            lbl_s),
             Paragraph(RISK_LABELS.get(stage, "—"), val_s)],
        ]
        sum_tbl = Table(rows, colWidths=[c1, c2])
        sum_tbl.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (0,-1), PRIMARY),
            ("BACKGROUND",    (1,0), (1,-1), LIGHT_BG),
            ("BACKGROUND",    (1,1), (1,1),  _rbg(stage)),
            ("GRID",          (0,0), (-1,-1), 0.4, BORDER),
            ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING",    (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ("LEFTPADDING",   (0,0), (-1,-1), 8),
            ("RIGHTPADDING",  (0,0), (-1,-1), 8),
        ]))
        story.append(sum_tbl)
        story.append(Spacer(1, 4))

        # Recommendation
        rec_lbl = ParagraphStyle("_rl", fontSize=8, fontName="Helvetica-Bold",
                                 textColor=WHITE, leading=11)
        rec_val = ParagraphStyle("_rv", fontSize=8, fontName="Helvetica",
                                 textColor=TEXT, leading=13, alignment=TA_JUSTIFY)
        rec_tbl = Table(
            [[Paragraph("Recommendation", rec_lbl),
              Paragraph(recommendation, rec_val)]],
            colWidths=[c1, c2],
        )
        rec_tbl.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (0,0), GREEN),
            ("BACKGROUND",    (1,0), (1,0), HexColor("#F0FDF4")),
            ("BOX",           (0,0), (-1,-1), 0.8, GREEN),
            ("VALIGN",        (0,0), (-1,-1), "TOP"),
            ("TOPPADDING",    (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
            ("LEFTPADDING",   (0,0), (-1,-1), 8),
            ("RIGHTPADDING",  (0,0), (-1,-1), 8),
        ]))
        story.append(rec_tbl)
        story.append(Spacer(1, 8))

    # ── Fault frequencies ─────────────────────────────────────────────────────
    def _fault_freqs(self, story: list, freqs: dict[str, float]) -> None:
        story.append(self._bar("BEARING FAULT FREQUENCIES"))
        story.append(Spacer(1, 4))

        DESCS = {
            "BPFO": "Ball Pass Frequency — Outer Race",
            "BPFI": "Ball Pass Frequency — Inner Race",
            "BSF":  "Ball Spin Frequency",
            "FTF":  "Fundamental Train Frequency",
        }
        hc = self.styles["TblHdrC"]
        cc = self.styles["TblCellC"]
        cb = self.styles["TblCellB"]

        rows: list[list[Any]] = [[
            Paragraph("Code",           hc),
            Paragraph("Description",    hc),
            Paragraph("Frequency (Hz)", hc),
        ]]
        for key in ["BPFO", "BPFI", "BSF", "FTF"]:
            v = freqs.get(key)
            if v is not None:
                rows.append([
                    Paragraph(f"<b>{key}</b>", cb),
                    Paragraph(DESCS.get(key, key), cc),
                    Paragraph(f"{v:.2f}", cc),
                ])

        cw = [CW * f for f in [0.15, 0.60, 0.25]]
        tbl = Table(rows, colWidths=cw)
        tbl.setStyle(TableStyle([
            ("BACKGROUND",     (0,0), (-1,0),  PRIMARY),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_BG]),
            ("GRID",           (0,0), (-1,-1), 0.4, BORDER),
            ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING",     (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",  (0,0), (-1,-1), 4),
            ("LEFTPADDING",    (0,0), (-1,-1), 6),
            ("RIGHTPADDING",   (0,0), (-1,-1), 6),
            ("ALIGN",          (1,0), (1,-1),  "LEFT"),
            ("ALIGN",          (0,0), (0,-1),  "CENTER"),
            ("ALIGN",          (2,0), (2,-1),  "CENTER"),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 8))

    # ── All plots in annexure ─────────────────────────────────────────────────
    def _all_plots(self, story: list, plot_images: dict[str, bytes]) -> None:
        story.append(self._bar("VIBRATION ANALYSIS PLOTS", ACCENT))
        story.append(Spacer(1, 6))

        # Render in preferred order, then any extras not in the order list
        ordered_keys = [k for k in PLOT_ORDER if k in plot_images and plot_images[k]]
        extra_keys   = [k for k in plot_images if k not in PLOT_ORDER and plot_images[k]]
        all_keys = ordered_keys + extra_keys

        for fig_num, key in enumerate(all_keys, start=1):
            png = plot_images[key]
            img = Image(io.BytesIO(png), width=CW, height=3.4 * inch)
            img.hAlign = "CENTER"

            caption = PLOT_CAPTIONS.get(key, key.replace("_", " ").title())
            cap = Paragraph(
                f"<b>Figure {fig_num}:</b> {caption}",
                self.styles["FigCap"],
            )
            story.append(KeepTogether([img, cap]))
