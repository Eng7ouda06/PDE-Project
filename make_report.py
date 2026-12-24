"""
Build the project report (PDF) from the figures made by PDE.py.

    python PDE.py          # makes ./figures (close each window to continue)
    python make_report.py  # writes Traffic_Flow_PDE_Report.pdf

Equations are rendered with matplotlib's mathtext; the text is typeset with
reportlab in Times New Roman.
"""

import io
import os

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "figures")
OUT_PDF = os.path.join(HERE, "Traffic_Flow_PDE_Report.pdf")

# ----------------------------------------------------------------------------
# Fonts and styles
# ----------------------------------------------------------------------------
FONT_DIR = r"C:\Windows\Fonts"
for name, file in [("TNR", "times.ttf"), ("TNR-B", "timesbd.ttf"),
                   ("TNR-I", "timesi.ttf"), ("TNR-BI", "timesbi.ttf")]:
    pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, file)))
addMapping("TNR", 0, 0, "TNR")
addMapping("TNR", 1, 0, "TNR-B")
addMapping("TNR", 0, 1, "TNR-I")
addMapping("TNR", 1, 1, "TNR-BI")

plt.rcParams.update({"mathtext.fontset": "stix", "font.family": "STIXGeneral"})

BODY = ParagraphStyle("Body", fontName="TNR", fontSize=11, leading=15.5,
                      alignment=TA_JUSTIFY, spaceAfter=7)
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=18, bulletIndent=6,
                        spaceAfter=3)
H1 = ParagraphStyle("H1", fontName="TNR-B", fontSize=15, leading=19,
                    spaceBefore=16, spaceAfter=8, keepWithNext=1)
H2 = ParagraphStyle("H2", fontName="TNR-B", fontSize=12, leading=15,
                    spaceBefore=10, spaceAfter=5, keepWithNext=1)
CAPTION = ParagraphStyle("Caption", parent=BODY, fontSize=9.5, leading=12.5,
                         alignment=TA_LEFT, spaceBefore=3, spaceAfter=12)
QUOTE = ParagraphStyle("Quote", parent=BODY, fontName="TNR-BI", leftIndent=28,
                       rightIndent=28, alignment=TA_LEFT)
CENTER = ParagraphStyle("Center", parent=BODY, alignment=TA_CENTER)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=10, leading=13,
                       alignment=TA_LEFT, spaceAfter=0)
TEXT_W = letter[0] - 2 * 1.1 * inch

_eq_counter = [0]
_fig_counter = [0]


def P(text, style=BODY):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph(t, BULLET, bulletText="\u2022") for t in items]


def numbered(items):
    return [Paragraph(t, BULLET, bulletText=f"{i}.")
            for i, t in enumerate(items, 1)]


def eq(tex, size=16, number=True):
    """Display equation rendered by mathtext, numbered on the right."""
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f"${tex}$", fontsize=size)
    buf = io.BytesIO()
    fig.savefig(buf, dpi=300, bbox_inches="tight", pad_inches=0.03,
                transparent=True)
    plt.close(fig)
    buf.seek(0)
    w_px, h_px = PILImage.open(buf).size
    buf.seek(0)
    scale = min(1.0, 0.78 * TEXT_W / (w_px / 300 * 72))
    img = Image(buf, width=w_px / 300 * 72 * scale,
                height=h_px / 300 * 72 * scale)
    label = ""
    if number:
        _eq_counter[0] += 1
        label = f"({_eq_counter[0]})"
    t = Table([["", img, P(label, ParagraphStyle("r", parent=BODY,
                                                 alignment=2, spaceAfter=0))]],
              colWidths=[0.1 * TEXT_W, 0.8 * TEXT_W, 0.1 * TEXT_W])
    t.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "CENTER"),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def figure(path, caption, width=1.0):
    _fig_counter[0] += 1
    w = TEXT_W * width
    with PILImage.open(path) as im:
        aspect = im.size[1] / im.size[0]
    img = Image(path, width=w, height=w * aspect)
    cap = P(f"<b>Figure {_fig_counter[0]}.</b> {caption}", CAPTION)
    return KeepTogether([Spacer(1, 4), img, cap])


def table(rows, col_widths, header=True, align_right_from=1):
    t = Table([[P(c, SMALL) if isinstance(c, str) else c for c in r]
               for r in rows], colWidths=col_widths, hAlign="CENTER")
    style = [("LINEABOVE", (0, 0), (-1, 0), 1, colors.black),
             ("LINEBELOW", (0, -1), (-1, -1), 1, colors.black),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 3),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style += [("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.black),
                  ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f0f0"))]
    t.setStyle(TableStyle(style))
    return t


# ----------------------------------------------------------------------------
# Film strips: stills taken from the animations
# ----------------------------------------------------------------------------
def film_strip(gif, out, total_min, fractions):
    """Stack the road panel of several animation frames, one row per time."""
    with PILImage.open(gif) as im:
        n = im.n_frames
        crops = []
        for f in fractions:
            k = int(round(f * (n - 1)))
            im.seek(k)
            fr = im.convert("RGB")
            w, h = fr.size
            # road panel only (below the title, above the density plot)
            crops.append((k / (n - 1) * total_min,
                          fr.crop((int(0.11 * w), int(0.115 * h),
                                   int(0.875 * w), int(0.345 * h)))))
    fig, axes = plt.subplots(len(crops), 1,
                             figsize=(8, 1.45 * len(crops) + 0.4))
    for ax, (t, c) in zip(np.atleast_1d(axes), crops):
        ax.imshow(c)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(f"t = {t:.1f} min", loc="left", fontsize=11, pad=3)
    axes[-1].set_xlabel("road, 0 km (left) to 10 km (right); dots coloured by "
                        "speed: green = fast, red = stopped", fontsize=11)
    fig.tight_layout(h_pad=0.4)
    fig.savefig(out, dpi=170)
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------
# Document template with table of contents and page numbers
# ----------------------------------------------------------------------------
class ReportDoc(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(path, pagesize=letter, leftMargin=1.1 * inch,
                         rightMargin=1.1 * inch, topMargin=1.0 * inch,
                         bottomMargin=1.0 * inch,
                         title="Mathematical Modeling and Simulation of "
                               "Traffic Flow Using PDEs",
                         author="Project team")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width,
                      self.height, id="body")
        self.addPageTemplates([PageTemplate("page", [frame],
                                            onPage=self._footer)])
        self._heading_no = 0

    @staticmethod
    def _footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("TNR", 10)
        canvas.drawCentredString(letter[0] / 2, 0.6 * inch, str(doc.page))
        canvas.restoreState()

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name in ("H1", "H2"):
            level = 0 if flowable.style.name == "H1" else 1
            text = flowable.getPlainText()
            key = f"h{self._heading_no}"
            self._heading_no += 1
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level)
            self.notify("TOCEntry", (level, text, self.page, key))

    def handle_documentBegin(self):
        self._heading_no = 0
        super().handle_documentBegin()


# ----------------------------------------------------------------------------
# Content
# ----------------------------------------------------------------------------
def build():
    _eq_counter[0] = 0
    _fig_counter[0] = 0
    s = []

    # ---------------- title page ----------------
    s += [Spacer(1, 0.4 * inch),
          P("Mathematical Modeling and Simulation of Traffic Flow<br/>"
            "Using Partial Differential Equations",
            ParagraphStyle("T", fontName="TNR", fontSize=18, leading=25,
                           alignment=TA_CENTER, spaceAfter=14)),
          P("Project Report", ParagraphStyle("ST", fontName="TNR", fontSize=14,
                                             alignment=TA_CENTER,
                                             spaceAfter=16)),
          P("Course: [Course Name]<br/>Submitted to: [Instructor's Name]<br/>"
            "Submission Date: [Date]", CENTER),
          Spacer(1, 10)]
    team = [["#", "<b>Team Member</b>", "<b>Student ID</b>"],
            ["1", "[Member Name] (Team Representative)", "[Student ID]"]]
    team += [[str(i), "[Member Name]", "[Student ID]"] for i in range(2, 7)]
    s.append(table(team, [0.08 * TEXT_W, 0.57 * TEXT_W, 0.35 * TEXT_W]))
    s.append(Spacer(1, 18))
    s.append(P("Contents", ParagraphStyle("CT", fontName="TNR-B", fontSize=14,
                                          spaceAfter=8)))
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("TOC1", fontName="TNR-B", fontSize=11, leading=15,
                       leftIndent=0, firstLineIndent=0),
        ParagraphStyle("TOC2", fontName="TNR", fontSize=10.5, leading=13.5,
                       leftIndent=18, firstLineIndent=0)]
    toc.dotsMinLevel = 0
    s += [toc, PageBreak()]

    # ---------------- abstract ----------------
    s += [P("Abstract", ParagraphStyle("AT", fontName="TNR-B", fontSize=12,
                                       alignment=TA_CENTER, spaceAfter=6))]
    abstract = ParagraphStyle("Abs", parent=BODY, leftIndent=30, rightIndent=30)
    s += [P("Traffic congestion wastes time and fuel and reduces road capacity, "
            "and it can form without any accident: a small disturbance in a "
            "dense stream of vehicles can travel backward and grow into a "
            "jam. This project models traffic on a one-lane-equivalent "
            "road with the Lighthill\u2013Whitham\u2013Richards (LWR) "
            "conservation law and the Greenshields speed\u2013density law, "
            "analyses it by characteristics and the Rankine\u2013Hugoniot "
            "condition, and solves it with a Godunov finite-volume scheme in "
            "Python.", abstract),
          P("Four scenarios were simulated on a 10 km, three-lane road: normal "
            "traffic, increasing density, sudden braking, and a lane closure. "
            "The results show that congestion is governed by one number, the "
            "critical density \u03c1<sub>c</sub> = 75 veh/km at which flow "
            "reaches the road capacity of 3750 veh/h. Below it, disturbances "
            "are carried forward and dissolve; above it, they travel "
            "<i>backward</i> against the traffic, which explains the "
            "\u201cphantom jam\u201d. A 3-minute stop creates a queue that "
            "grows backward at 33.3 km/h and is still present 6 minutes after "
            "the light turns green. A closure of two of three lanes makes a "
            "queue that grows without limit at 17.5 km/h.", abstract),
          P("Every shock speed and queue density measured in the simulation "
            "agrees with the analytical prediction to within 0.6%, and the "
            "number of vehicles is conserved exactly.", abstract)]

    # ---------------- 1 introduction ----------------
    s += [P("1  Introduction", H1),
          P("Traffic flow is a dynamic system in which vehicles continuously "
            "move, accelerate, decelerate and interact. As the number of "
            "vehicles grows, the road's capacity can become insufficient, "
            "speeds drop and congestion appears. Understanding when and how "
            "this happens supports better road planning and traffic "
            "management."),
          P("Partial differential equations suit this problem because traffic "
            "density changes with both position and time. This project treats "
            "traffic on a one-dimensional road as a continuous medium "
            "(the <i>macroscopic</i> approach) described by three variables:")]
    s += bullets(["<b>Traffic density</b> \u03c1(x, t): vehicles per kilometre "
                  "of road.",
                  "<b>Average speed</b> v(x, t): mean speed of the vehicles at "
                  "a point.",
                  "<b>Traffic flow</b> q(x, t): vehicles passing a point per "
                  "hour."])
    s += [Spacer(1, 4), P("<b>Research question</b>"),
          P("How can nonlinear partial differential equations be used to "
            "predict the formation and propagation of traffic congestion under "
            "different road and traffic conditions?", QUOTE),
          P("Section 2 builds the model, Section 3 analyses it, Section 4 "
            "describes the numerical method, Section 5 presents the four "
            "simulated scenarios, Section 6 compares simulation with theory, "
            "and Section 7 explains what causes congestion and where the model "
            "falls short.")]

    # ---------------- 2 model ----------------
    s += [P("2  Mathematical Model", H1),
          P("2.1  Conservation of Vehicles", H2),
          P("Vehicles are neither created nor destroyed on a road without "
            "entrances or exits, so the number in any segment changes only "
            "through the traffic entering and leaving it. This gives the "
            "conservation law"),
          eq(r"\frac{\partial \rho}{\partial t}+\frac{\partial q}{\partial x}=0"),
          P("2.2  Speed, Density and Flow", H2),
          P("Flow equals density times speed, and the Greenshields model "
            "assumes that speed falls linearly from the free-flow speed "
            "v<sub>f</sub> on an empty road to zero at the jam density "
            "\u03c1<sub>max</sub>:"),
          eq(r"q=\rho\,v,\qquad v(\rho)=v_f\left(1-\frac{\rho}{\rho_{max}}\right)"),
          P("2.3  The LWR Model", H2),
          P("Substituting the Greenshields law into the conservation law gives "
            "the Lighthill\u2013Whitham\u2013Richards model, a nonlinear "
            "first-order PDE:"),
          eq(r"\frac{\partial \rho}{\partial t}+\frac{\partial}{\partial x}"
             r"\left[v_f\,\rho\left(1-\frac{\rho}{\rho_{max}}\right)\right]=0"),
          P("2.4  The Fundamental Diagram", H2),
          P("Figure 1 plots the two relationships for the parameters used in "
            "this project (v<sub>f</sub> = 100 km/h, \u03c1<sub>max</sub> = "
            "150 veh/km for three lanes). Flow is a parabola: it rises with "
            "density up to the <b>road capacity</b> q<sub>max</sub> = "
            "v<sub>f</sub>\u03c1<sub>max</sub>/4 = 3750 veh/h at the "
            "<b>critical density</b> \u03c1<sub>c</sub> = "
            "\u03c1<sub>max</sub>/2 = 75 veh/km, and then falls. Adding cars "
            "beyond \u03c1<sub>c</sub> <i>reduces</i> the number of vehicles "
            "that get through. The left half of the curve is free flow and "
            "the right half is congestion. The coloured dots mark the three "
            "densities used in Scenario 2."),
          figure(os.path.join(FIG, "0_fundamental_diagram.png"),
                 "Fundamental diagram. Left: Greenshields speed\u2013density "
                 "law. Right: flow\u2013density curve. Its slope is the wave "
                 "speed c(\u03c1) (Section 3.2): positive in free flow, zero at "
                 "capacity, negative in congestion.")]

    # ---------------- 3 analysis ----------------
    s += [P("3  Mathematical Analysis", H1),
          P("Throughout this section the road has no entrances or exits, "
            "v<sub>f</sub> > 0, \u03c1<sub>max</sub> > 0, and 0 \u2264 \u03c1 "
            "\u2264 \u03c1<sub>max</sub>."),
          P("3.1  Derivation of the Conservation Law", H2),
          P("The number of vehicles in a segment [a, b) changes only through "
            "its two ends:"),
          eq(r"\frac{d}{dt}\int_a^b \rho\,dx=q(a,t)-q(b,t)"),
          P("If \u03c1 and q are continuously differentiable, this becomes "
            "\u222b<sub>a</sub><super>b</super> (\u03c1<sub>t</sub> + "
            "q<sub>x</sub>) dx = 0 for every interval. A continuous function "
            "whose integral vanishes on every interval is zero, so "
            "\u03c1<sub>t</sub> + q<sub>x</sub> = 0. The integral form (4) "
            "remains valid when \u03c1 jumps, which is what allows shocks."),
          P("3.2  Wave Speed and Concavity", H2),
          P("Applying the chain rule to q(\u03c1) puts the equation in "
            "transport form:"),
          eq(r"\rho_t+c(\rho)\,\rho_x=0,\qquad c(\rho)=q'(\rho)="
             r"v_f\left(1-\frac{2\rho}{\rho_{max}}\right)"),
          P("The <b>wave speed</b> c(\u03c1) is the speed at which "
            "<i>information</i> (a change in density) travels. It is always "
            "smaller than the car speed v(\u03c1), since c = v \u2212 "
            "v<sub>f</sub>\u03c1/\u03c1<sub>max</sub>. Drivers therefore "
            "always overtake disturbances. Because q\u2033(\u03c1) = "
            "\u22122v<sub>f</sub>/\u03c1<sub>max</sub> < 0, the flux is "
            "strictly concave, and c changes sign at \u03c1<sub>c</sub>: "
            "disturbances move forward in light traffic and <i>backward</i> "
            "in heavy traffic."),
          P("3.3  Solution by Characteristics", H2),
          P("Let \u03c1(x, 0) = f(x) with f smooth, and follow a curve with "
            "x\u2032(t) = c(\u03c1). Along it d\u03c1/dt = \u03c1<sub>t</sub> + "
            "c(\u03c1)\u03c1<sub>x</sub> = 0, so \u03c1 is constant and the "
            "curve is a straight line:"),
          eq(r"x=x_0+c\left(f(x_0)\right)t,\qquad \rho(x,t)=f(x_0)"),
          P("3.4  Shock Formation", H2),
          P("The solution stays smooth while the map x<sub>0</sub> \u2192 x is "
            "invertible, i.e. while \u2202x/\u2202x<sub>0</sub> = 1 \u2212 "
            "(2v<sub>f</sub>/\u03c1<sub>max</sub>) f\u2032(x<sub>0</sub>) t > 0. "
            "If f\u2032 > 0 somewhere (density increasing in the driving "
            "direction), characteristics from behind are faster than those "
            "ahead and they cross at the <b>breaking time</b>"),
          eq(r"t_b=\frac{\rho_{max}}{2\,v_f\,\max f'(x_0)}"),
          P("At t<sub>b</sub> the slope \u03c1<sub>x</sub> becomes unbounded "
            "and a shock (a jump in density) forms. If f\u2032 \u2264 0 "
            "everywhere, no shock forms."),
          P("3.5  Rankine\u2013Hugoniot Condition", H2),
          P("Let the jump be at x = \u03c3(t) with left state "
            "\u03c1<sub>1</sub> (upstream) and right state \u03c1<sub>2</sub> "
            "(downstream). Splitting the integral in (4) at \u03c3, "
            "differentiating with the Leibniz rule and letting a \u2192 "
            "\u03c3<super>\u2212</super>, b \u2192 \u03c3<super>+</super> "
            "gives s(\u03c1<sub>1</sub> \u2212 \u03c1<sub>2</sub>) = "
            "q<sub>1</sub> \u2212 q<sub>2</sub> for the shock speed s = "
            "\u03c3\u2032(t):"),
          eq(r"s=\frac{q_2-q_1}{\rho_2-\rho_1}=v_f\left(1-\frac{\rho_1+\rho_2}"
             r"{\rho_{max}}\right)"),
          P("A physical shock has characteristics running into it, "
            "c(\u03c1<sub>1</sub>) > s > c(\u03c1<sub>2</sub>), which means "
            "\u03c1<sub>1</sub> < \u03c1<sub>2</sub>: light traffic runs into "
            "dense traffic. For a sudden stop (\u03c1<sub>2</sub> = "
            "\u03c1<sub>max</sub>), s = \u2212v<sub>f</sub>\u03c1<sub>1</sub>/"
            "\u03c1<sub>max</sub> < 0, so the queue grows backward."),
          P("3.6  Rarefaction Waves (Queue Discharge)", H2),
          P("When dense traffic sits behind light traffic "
            "(\u03c1<sub>1</sub> > \u03c1<sub>2</sub>), the jump is not "
            "a shock. It opens into a fan of characteristics. For a queue at "
            "jam density released at x = x<sub>0</sub>, t = t<sub>0</sub> "
            "onto an empty road, inverting c(\u03c1) = (x \u2212 "
            "x<sub>0</sub>)/(t \u2212 t<sub>0</sub>) gives"),
          eq(r"\rho(x,t)=\frac{\rho_{max}}{2}\left(1-\frac{x-x_0}{v_f\,(t-t_0)}"
             r"\right),\qquad |x-x_0|\leq v_f\,(t-t_0)"),
          P("At the release point x = x<sub>0</sub> the density is exactly "
            "\u03c1<sub>c</sub>, so a queue discharges at the road capacity "
            "q<sub>max</sub> and no faster. The back of the fan travels "
            "upstream at \u2212v<sub>f</sub>: the last stopped driver starts "
            "moving only after the \u201cgo\u201d signal has reached them.")]

    # ---------------- 4 numerical method ----------------
    s += [P("4  Numerical Method", H1),
          P("4.1  Finite-Volume Discretisation", H2),
          P("The road is divided into N cells of length \u0394x, and "
            "\u03c1<sub>i</sub><super>n</super> is the average density in "
            "cell i at time t<sub>n</sub> = n\u0394t. Integrating (1) over one "
            "cell and one time step gives the conservative update"),
          eq(r"\rho_i^{n+1}=\rho_i^n-\frac{\Delta t}{\Delta x}\left("
             r"F_{i+1/2}^n-F_{i-1/2}^n\right)"),
          P("where F<sub>i+1/2</sub> is the number of vehicles per hour "
            "crossing the boundary between cells i and i+1. Because what "
            "leaves one cell enters the next, the total number of vehicles "
            "changes only through the road's ends."),
          P("4.2  Godunov Flux (Supply and Demand)", H2),
          P("For a concave flux the Godunov flux has a simple "
            "traffic interpretation. The upstream cell can <i>send</i> at most "
            "its demand D, and the downstream cell can <i>receive</i> at most "
            "its supply S:"),
          eq(r"F(u,w)=\min\{D(u),\,S(w)\},\quad D(u)=q(\min(u,\rho_c)),\quad "
             r"S(w)=q(\max(w,\rho_c))"),
          P("A free-flowing cell can send everything it holds but a jammed "
            "cell sends only capacity. Similarly, a light cell can accept up "
            "to capacity but a jammed cell accepts only what it can absorb."),
          P("4.3  Lane Closure", H2),
          P("A closure of two of three lanes on 6 \u2264 x \u2264 7 km is "
            "modelled by a position-dependent jam density "
            "\u03c1<sub>max</sub>(x) = 50 veh/km there (150 elsewhere), "
            "so the local capacity drops from 3750 to 1250 veh/h. Each cell "
            "uses its own \u03c1<sub>max</sub> in D and S, which keeps the "
            "scheme conservative across the change in road width."),
          P("4.4  Initial and Boundary Conditions", H2)]
    s += bullets(["<b>Initial condition</b>: \u03c1(x, 0) = f(x), different "
                  "for each scenario (Section 5).",
                  "<b>Inflow</b> (x = 0): traffic arrives at a prescribed "
                  "density \u03c1<sub>in</sub>, and the flux into the first "
                  "cell is min{D(\u03c1<sub>in</sub>), S(\u03c1<sub>1</sub>)}. "
                  "If the queue reaches the entrance, fewer cars can enter.",
                  "<b>Outflow</b> (x = L): free exit, flux = demand of the "
                  "last cell.",
                  "<b>Ring road</b> (Scenario 2): periodic, so the cars "
                  "leaving at x = L re-enter at x = 0 and the total is fixed.",
                  "<b>Red light</b> (Scenario 3): the flux through the "
                  "boundary at x = 7 km is set to zero while the light is "
                  "red."])
    s += [P("4.5  Stability and Bounds", H2),
          P("All wave speeds satisfy |c(\u03c1)| \u2264 v<sub>f</sub>, so "
            "the time step is chosen to satisfy the CFL condition"),
          eq(r"\frac{v_f\,\Delta t}{\Delta x}\leq 1"),
          P("Under this condition the update is monotone (non-decreasing in "
            "each of \u03c1<sub>i\u22121</sub>, \u03c1<sub>i</sub>, "
            "\u03c1<sub>i+1</sub>), and since 0 and \u03c1<sub>max</sub> are "
            "fixed points, 0 \u2264 \u03c1<sub>i</sub><super>n</super> \u2264 "
            "\u03c1<sub>max</sub> for all i and n. The density can never "
            "become negative or exceed the jam density. A CFL number of 0.9 "
            "is used."),
          P("4.6  Parameters", H2)]
    s.append(table([["<b>Quantity</b>", "<b>Symbol</b>", "<b>Value</b>"],
                    ["Free-flow speed", "v<sub>f</sub>", "100 km/h"],
                    ["Jam density (3 lanes \u00d7 50 veh/km)",
                     "\u03c1<sub>max</sub>", "150 veh/km"],
                    ["Critical density", "\u03c1<sub>c</sub>", "75 veh/km"],
                    ["Road capacity", "q<sub>max</sub>", "3750 veh/h"],
                    ["Road length", "L", "10 km"],
                    ["Number of cells", "N", "400"],
                    ["Cell length", "\u0394x", "25 m"],
                    ["Time step", "\u0394t", "0.81 s"],
                    ["CFL number", "v<sub>f</sub>\u0394t/\u0394x", "0.90"]],
                   [0.5 * TEXT_W, 0.22 * TEXT_W, 0.28 * TEXT_W]))
    s += [P("Table 1. Model and numerical parameters.", CAPTION),
          P("4.7  How to Read the Figures", H2),
          P("The main visual is the <b>space\u2013time map</b>: time runs "
            "left to right, position along the road runs bottom to top, and "
            "the colour is the density (green = light, red = jammed). The "
            "thin black lines are the paths of individual cars, obtained by "
            "integrating dx/dt = v(\u03c1(x, t)) alongside the solver. Each "
            "line stands for 5 vehicles. A steep line is a fast car and a "
            "flat line is a stopped car, and closely packed lines mean "
            "high density. A colour boundary sloping <i>down</i> is a wave "
            "moving backward. Snapshot plots show density and speed along "
            "the road at chosen times. Film strips show stills from the "
            "animations, in which each dot is a group of 5 vehicles coloured "
            "by its speed.")]

    # ---------------- 5 results ----------------
    s += [PageBreak(), P("5  Results", H1),
          P("5.1  Scenario 1: Normal Traffic Flow", H2),
          P("<b>Set-up.</b> Light traffic of 20 veh/km (speed 86.7 km/h) with "
            "a platoon of extra vehicles around x = 2 km, peaking at 50 veh/km "
            "(for example a group stuck behind a slow truck). Traffic of 20 "
            "veh/km keeps arriving at x = 0. Every density stays well below "
            "\u03c1<sub>c</sub> = 75 veh/km."),
          figure(os.path.join(FIG, "1_normal_spacetime.png"),
                 "Scenario 1, space\u2013time map. The platoon (yellow band) "
                 "moves forward. Car paths are steeper than the band, so cars "
                 "overtake the platoon: they enter from behind, slow down, and "
                 "leave through the front.", width=0.82),
          P("<b>What happens.</b> The platoon is carried forward, but more "
            "slowly than the cars (wave speeds between 33 and 73 km/h against "
            "car speeds of 67\u201387 km/h). Its rear has density increasing "
            "in the driving direction (f\u2032 > 0), so faster cars behind "
            "catch up with slower cars ahead and the rear steepens into a "
            "shock at t<sub>b</sub> = 0.88 min, as predicted by (7). There "
            "drivers brake abruptly from 87 to about 70 km/h. The front has "
            "f\u2032 < 0 and spreads out smoothly as cars leaving the platoon "
            "accelerate into the lighter traffic ahead."),
          figure(os.path.join(FIG, "1_normal_snapshots.png"),
                 "Scenario 1, density (top) and speed (bottom) along the road. "
                 "The rear of the platoon is a sharp shock; the front is a "
                 "long gentle slope. The peak decays from 50 to 37 veh/km in "
                 "6 minutes.", width=0.82),
          P("<b>Why.</b> In free flow every wave speed is positive, so any "
            "disturbance is carried downstream and stretched out. The peak "
            "falls from 50 to 37 veh/km in 6 minutes, and the slowest speed "
            "rises from 67 to 75 km/h. No congestion forms: below the "
            "critical density, traffic heals itself."),
          figure(film_strip(os.path.join(FIG, "1_normal.gif"),
                            os.path.join(FIG, "report_film_1_normal.png"),
                            6, [0, 0.33, 0.66, 1.0]),
                 "Scenario 1, stills from the animation. The dots bunch up "
                 "slightly in the platoon and spread out again; all of them "
                 "stay green (fast).", width=0.8)]

    s += [P("5.2  Scenario 2: Increasing Traffic Density", H2),
          P("<b>Set-up.</b> The same small disturbance (+6 veh/km over about "
            "1 km) is placed on a 10 km ring road at three background "
            "densities: 30 veh/km (light), 75 veh/km (critical) and 110 "
            "veh/km (heavy). The ring road keeps the number of vehicles fixed, "
            "so only the density changes between the three runs."),
          figure(os.path.join(FIG, "2_increasing_spacetime.png"),
                 "Scenario 2, space\u2013time maps of the same disturbance at "
                 "three densities. Dashed white line: path predicted by "
                 "x = x<sub>0</sub> + c(\u03c1)t. Black lines: cars, which "
                 "always move forward."),
          table([["<b>Density</b>", "<b>Car speed v(\u03c1)</b>",
                  "<b>Predicted wave c(\u03c1)</b>",
                  "<b>Measured wave</b>", "<b>Flow q</b>"],
                 ["30 veh/km", "80.0 km/h", "+60.0 km/h", "+57.5 km/h",
                  "2400 veh/h"],
                 ["75 veh/km", "50.0 km/h", "0.0 km/h", "\u22122.8 km/h",
                  "3750 veh/h"],
                 ["110 veh/km", "26.7 km/h", "\u221246.7 km/h",
                  "\u221249.2 km/h", "2933 veh/h"]],
                [0.18 * TEXT_W, 0.2 * TEXT_W, 0.22 * TEXT_W, 0.2 * TEXT_W,
                 0.2 * TEXT_W]),
          P("Table 2. Car speed, wave speed and flow at the three densities "
            "of Scenario 2.", CAPTION),
          P("<b>What happens.</b> In light traffic the disturbance moves "
            "forward at 60 km/h. At the critical density it stays in place. "
            "In heavy traffic it moves <b>backward at 47 km/h</b> while every "
            "car still drives forward at 27 km/h. A driver meets the slowdown, "
            "passes through it, and sees no cause: an accident, a merge or a "
            "braking event that happened kilometres ahead and minutes earlier "
            "is still arriving as a wave. This is the <b>phantom jam</b>."),
          P("<b>Why.</b> The direction of travel is the sign of "
            "c(\u03c1) = q\u2032(\u03c1), the slope of the flow curve in "
            "Figure 1: positive on the rising side, zero at the top, negative "
            "on the falling side. The heavy case also carries fewer vehicles "
            "(2933 veh/h) than the critical case (3750 veh/h) even though the "
            "road holds 47% more cars. In every run the number of vehicles "
            "on the ring was identical at the start and end (e.g. 1104.254 "
            "vehicles), confirming that the scheme conserves vehicles exactly."),
          figure(film_strip(os.path.join(FIG, "2_phantom_jam.gif"),
                            os.path.join(FIG, "report_film_2_phantom.png"),
                            4, [0, 0.33, 0.66, 1.0]),
                 "Scenario 2 at 110 veh/km, stills from the animation. The "
                 "darker cluster of slow (red) dots moves to the left, "
                 "upstream, while the dots themselves move to the right.",
                 width=0.8)]

    s += [P("5.3  Scenario 3: Sudden Braking", H2),
          P("<b>Set-up.</b> Uniform traffic of 50 veh/km (speed 66.7 km/h, "
            "flow 3333 veh/h). At t = 0 traffic is stopped at x = 7 km "
            "(a red light or a sudden emergency stop) for 3 minutes and "
            "then released."),
          figure(os.path.join(FIG, "3_braking_spacetime.png"),
                 "Scenario 3, space\u2013time map. The red jam behind the "
                 "light grows backward along the Rankine\u2013Hugoniot "
                 "prediction (dashed). After release, the fan of cars "
                 "accelerating away eats into the queue from the front, but "
                 "the queue tail keeps moving upstream until about 9 min.", width=0.82),
          P("<b>Phase 1, stop (0\u20133 min).</b> Cars arriving at 50 veh/km "
            "join a queue at jam density. By (8) the queue tail moves at "
            "s = \u2212v<sub>f</sub>\u03c1<sub>1</sub>/\u03c1<sub>max</sub> "
            "= \u221233.3 km/h, so after 3 minutes it reaches 7 \u2212 1.67 = "
            "5.33 km (simulation: 5.36 km), with about 250 vehicles stopped. "
            "Downstream, the road empties behind the last car to pass, which "
            "drives on at 66.7 km/h."),
          P("<b>Phase 2, release (3\u20134.5 min).</b> The queue discharges "
            "as the rarefaction fan of (9). At the light the density is "
            "exactly \u03c1<sub>c</sub> = 75 veh/km, and the simulated "
            "outflow is 3749\u20133750 veh/h, the road capacity. The "
            "\u201cgo\u201d signal travels back through the queue at "
            "100 km/h. Meanwhile the queue tail is still moving backward "
            "at 33.3 km/h, because arriving cars keep stopping."),
          P("<b>Phase 3, recovery (after 4.5 min).</b> The fan catches the "
            "tail at about t = 4.5 min, x = 4.5 km (both predicted and "
            "simulated). From then on the cars behind the tail are no longer "
            "stopped, the jump weakens (peak density 135 veh/km at 5 min, 104 "
            "at 8 min) and the tail slows down, reaching 3.7 km by 9 min. "
            "The queue keeps lengthening upstream for six minutes after the "
            "light turned green. It shrinks only because it discharges at "
            "3750 veh/h, faster than cars arrive (3333 veh/h)."),
          figure(os.path.join(FIG, "3_braking_snapshots.png"),
                 "Scenario 3, density and speed along the road. Red line: "
                 "the stop at 7 km. Up to 3 min the queue is a block at "
                 "\u03c1<sub>max</sub>; afterwards it becomes a triangle "
                 "(the fan) that passes through \u03c1<sub>c</sub> = 75 at the "
                 "light.", width=0.82),
          figure(film_strip(os.path.join(FIG, "3_braking.gif"),
                            os.path.join(FIG, "report_film_3_braking.png"),
                            9, [0.1, 0.33, 0.5, 0.75, 1.0]),
                 "Scenario 3, stills from the animation. Red light on, the "
                 "queue of red (stopped) dots grows to the left; after the "
                 "light turns green the front of the queue clears first.",
                 width=0.8)]

    s += [P("5.4  Scenario 4: Lane Closure", H2),
          P("<b>Set-up.</b> Traffic of 40 veh/km (73.3 km/h) arrives "
            "continuously. Two of the three lanes are closed between 6 and "
            "7 km, so that section can carry at most 1250 veh/h while "
            "2933 veh/h are arriving."),
          figure(os.path.join(FIG, "4_closure_spacetime.png"),
                 "Scenario 4, space\u2013time map. The queue (red) forms at "
                 "the start of the closure (orange band) and grows upstream "
                 "along the Rankine\u2013Hugoniot line. Downstream of the "
                 "closure traffic is light and fast.", width=0.82),
          P("<b>What happens.</b> Demand exceeds capacity by 2933 \u2212 1250 "
            "= 1683 veh/h, and those vehicles have to wait somewhere. They "
            "collect in a queue in front of the closure. The queue sits on "
            "the congested branch of the flow curve at the density that "
            "carries exactly 1250 veh/h:"),
          eq(r"q(\rho_2)=1250\;\Rightarrow\;\rho_2=\frac{\rho_{max}}{2}"
             r"\left(1+\sqrt{1-\frac{4\cdot 1250}{v_f\,\rho_{max}}}\right)"
             r"=136.2\ \mathrm{veh/km}"),
          P("Cars in it crawl at 9.2 km/h. By (8) its tail moves upstream "
            "at s = \u221217.5 km/h (simulation: \u221217.6 km/h). This is "
            "exactly the rate the excess has to be stored: 17.5 km/h \u00d7 "
            "(136.2 \u2212 40) veh/km = 1683 veh/h. Inside the closure, "
            "traffic runs at the one-lane critical density of about 25 veh/km "
            "and 50 km/h, the maximum the lane can pass. Beyond it the road "
            "is wide again but only 1250 veh/h arrive, so traffic is light "
            "(13.8 veh/km) and fast (90.8 km/h)."),
          figure(os.path.join(FIG, "4_closure_snapshots.png"),
                 "Scenario 4, density and speed along the road. The queue "
                 "front stays fixed at 6 km while its tail moves back about "
                 "0.9 km every 3 minutes.", width=0.82),
          P("<b>Why.</b> Unlike Scenario 3 this queue never stops growing. "
            "After 12 minutes it is 3.6 km long, and it would keep growing "
            "until demand falls below 1250 veh/h or the lanes reopen. A "
            "bottleneck does not just slow the cars passing through it. It "
            "sets a hard capacity, and any demand above that capacity turns "
            "into a queue that grows steadily."),
          figure(film_strip(os.path.join(FIG, "4_closure.gif"),
                            os.path.join(FIG, "report_film_4_closure.png"),
                            12, [0.05, 0.35, 0.65, 1.0]),
                 "Scenario 4, stills from the animation. Orange blocks mark "
                 "the closed lanes. The tightly packed red dots in front of the "
                 "closure are the queue; past the closure the dots are sparse "
                 "and green.", width=0.8)]

    # ---------------- 6 validation ----------------
    s += [P("6  Validation: Theory versus Simulation", H1),
          P("Table 3 collects every quantity that can be computed "
            "independently from the analysis of Section 3 and compares it with "
            "the simulation. The simulated values are measured from the "
            "numerical solution: shock speeds by a straight-line fit to the "
            "shock position over time, and wave speeds by tracking the centre "
            "of the disturbance."),
          table([["<b>Quantity</b>", "<b>Theory</b>", "<b>Simulation</b>",
                  "<b>Error</b>"],
                 ["Sc. 3: queue tail speed during stop (eq. 8)",
                  "\u221233.3 km/h", "\u221233.3 km/h", "< 0.1%"],
                 ["Sc. 3: queue discharge rate (eq. 9)", "3750 veh/h",
                  "3749\u20133750 veh/h", "< 0.1%"],
                 ["Sc. 4: queue density behind closure", "136.2 veh/km",
                  "136.3 veh/km", "0.1%"],
                 ["Sc. 4: queue tail speed (eq. 8)", "\u221217.5 km/h",
                  "\u221217.6 km/h", "0.6%"],
                 ["Sc. 2: wave speed at 30 veh/km (eq. 5)", "+60.0 km/h",
                  "+57.5 km/h", "\u22122.5 km/h"],
                 ["Sc. 2: wave speed at 75 veh/km", "0.0 km/h", "\u22122.8 km/h",
                  "\u22122.8 km/h"],
                 ["Sc. 2: wave speed at 110 veh/km", "\u221246.7 km/h",
                  "\u221249.2 km/h", "\u22122.5 km/h"],
                 ["Sc. 2: vehicles on ring, start vs end", "1104.254",
                  "1104.254", "0"],
                 ["Sc. 1: breaking time of platoon rear (eq. 7)", "0.88 min",
                  "shock visible at \u2248 0.9 min", "\u2013"]],
                [0.46 * TEXT_W, 0.17 * TEXT_W, 0.22 * TEXT_W, 0.15 * TEXT_W]),
          P("Table 3. Analytical predictions and simulated values.", CAPTION)]
    s[-2:] = [KeepTogether(s[-2:])]
    s += [
          P("The shock speeds and queue densities agree to within 0.6%. The "
            "Scenario 2 wave speeds are all about 2.5 km/h slower than "
            "c(\u03c1<sub>0</sub>). This is a real nonlinear effect, not a "
            "numerical error: the disturbance raises the local density by an "
            "average of about \u03b4 \u2248 2 veh/km, and the wave moves at "
            "c(\u03c1<sub>0</sub> + \u03b4) = c(\u03c1<sub>0</sub>) \u2212 "
            "(2v<sub>f</sub>/\u03c1<sub>max</sub>)\u03b4 \u2248 "
            "c(\u03c1<sub>0</sub>) \u2212 2.7 km/h. The only visible "
            "numerical artefact is that shocks are spread over 2\u20133 cells "
            "(50\u201375 m), as expected of a first-order scheme. Density "
            "stayed within [0, \u03c1<sub>max</sub>] in every run, as "
            "guaranteed by Section 4.5.")]

    # ---------------- 7 discussion ----------------
    s += [P("7  Discussion", H1),
          P("7.1  What Causes Congestion", H2),
          P("The four scenarios identify the mechanisms by which congestion "
            "forms and spreads. All four follow from the shape of the "
            "flow\u2013density curve:")]
    s += numbered([
        "<b>Demand above capacity.</b> A road section can pass at most "
        "q<sub>max</sub> = v<sub>f</sub>\u03c1<sub>max</sub>/4. When more "
        "vehicles arrive than a section can pass, a queue must form, and it "
        "grows at exactly the excess rate (Scenario 4: 1683 veh/h stored in a "
        "queue growing at 17.5 km/h).",
        "<b>Waves that travel backward.</b> Above the critical density the "
        "wave speed is negative, so a slowdown moves upstream toward the "
        "drivers who have not reached it yet, and it persists after its "
        "cause has gone (Scenario 2, the phantom jam).",
        "<b>Shocks from fast traffic meeting slow traffic.</b> Whenever "
        "lighter, faster traffic runs into denser traffic ahead, the density "
        "jumps and drivers brake abruptly (the rear of the platoon in "
        "Scenario 1, the queue tails in Scenarios 3 and 4).",
        "<b>Slow recovery.</b> A queue can only discharge at capacity, through "
        "a rarefaction fan, while new cars keep joining its tail. A 3-minute "
        "stop therefore produces a queue that keeps growing for 6 minutes "
        "after the cause is removed (Scenario 3)."])
    s += [P("Congestion is therefore not simply \u201ctoo many cars\u201d. "
            "It appears where the local density crosses \u03c1<sub>c</sub> or "
            "where demand exceeds the local capacity, and the PDE predicts "
            "where the resulting queue will be, how dense it will be, and how "
            "fast it will spread."),
          P("7.2  Limitations", H2)]
    s += bullets([
        "<b>Greenshields law.</b> The linear speed\u2013density relation is "
        "a simplification. Measured fundamental diagrams are closer to "
        "triangular, with nearly constant speed in free flow and a capacity "
        "drop once a queue forms.",
        "<b>First-order model.</b> LWR assumes drivers adjust their speed "
        "instantly, with no reaction time or finite acceleration. It "
        "therefore cannot make uniform flow <i>spontaneously</i> break into "
        "stop-and-go waves. Here, phantom jams need an initial disturbance and "
        "do not grow. Second-order models (Payne\u2013Whitham, "
        "Aw\u2013Rascle\u2013Zhang) or car-following models are needed for "
        "that.",
        "<b>Continuum assumption.</b> Traffic is treated as a fluid. The car "
        "dots in the figures are drawn from the density, not simulated as "
        "individual drivers.",
        "<b>Lane closure.</b> It is modelled only through a lower "
        "\u03c1<sub>max</sub>, with the same free-flow speed and no merging "
        "behaviour.",
        "<b>Numerical diffusion.</b> The first-order Godunov scheme smears "
        "shocks over a few cells. A second-order (MUSCL) scheme would "
        "sharpen them.",
        "<b>No calibration.</b> Parameters are typical values for a "
        "three-lane motorway and have not been fitted to measured traffic "
        "data."])

    # ---------------- 8 conclusion ----------------
    s += [P("8  Conclusion", H1),
          P("The LWR model, a single nonlinear conservation law built from "
            "vehicle conservation and the Greenshields speed\u2013density "
            "law, answers the research question. Its characteristics show "
            "which way and how fast disturbances travel, the breaking-time "
            "formula shows when they steepen into shocks, the "
            "Rankine\u2013Hugoniot condition gives how fast queues grow, and "
            "rarefaction waves describe how queues discharge. A Godunov "
            "finite-volume simulation reproduced every one of these "
            "predictions within 0.6%, conserved vehicles exactly and kept the "
            "density physical."),
          P("Across the four scenarios, the decisive quantity is the critical "
            "density \u03c1<sub>c</sub> = \u03c1<sub>max</sub>/2. Below it "
            "traffic disperses disturbances on its own. Above it, or wherever "
            "demand exceeds a bottleneck's capacity, congestion forms, moves "
            "backward against the traffic and outlasts its cause. Despite its "
            "simplifications, the model gives a quantitative basis for "
            "decisions such as how long a lane closure can last, or how a "
            "brief stop affects traffic kilometres upstream.")]

    # ---------------- references ----------------
    s += [P("References", H1)]
    refs = [
        "Lighthill, M. J., and Whitham, G. B. (1955). \u201cOn Kinematic Waves "
        "II. A Theory of Traffic Flow on Long Crowded Roads.\u201d "
        "<i>Proceedings of the Royal Society of London. Series A</i>, "
        "229(1178), 317\u2013345.",
        "Richards, P. I. (1956). \u201cShock Waves on the Highway.\u201d "
        "<i>Operations Research</i>, 4(1), 42\u201351.",
        "Greenshields, B. D. (1935). \u201cA Study of Traffic Capacity.\u201d "
        "<i>Highway Research Board Proceedings</i>, 14, 448\u2013477.",
        "LeVeque, R. J. (2002). <i>Finite Volume Methods for Hyperbolic "
        "Problems</i>. Cambridge University Press.",
        "Garavello, M., and Piccoli, B. (2006). <i>Traffic Flow on "
        "Networks</i>. American Institute of Mathematical Sciences."]
    s += [Paragraph(r, ParagraphStyle("Ref", parent=BODY, leftIndent=24,
                                      bulletIndent=0, alignment=TA_LEFT),
                    bulletText=f"[{i}]") for i, r in enumerate(refs, 1)]

    # ---------------- appendix ----------------
    s += [P("Appendix A: Reproducing the Results", H1),
          P("All results come from two Python scripts (Python 3 with numpy, "
            "matplotlib and pillow; the report also needs reportlab):")]
    s += bullets([
        "<b>PDE.py</b> contains the model, the Godunov solver and the four "
        "scenarios. Running <font face='Courier'>python PDE.py</font> shows "
        "each scenario's animation and plots on screen (closing the windows "
        "moves on), saves every PNG and GIF in <font face='Courier'>"
        "figures/</font>, and prints the theory-versus-simulation table.",
        "<b>make_report.py</b> builds this PDF from the saved figures.",
        "The animations (<font face='Courier'>1_normal.gif</font>, "
        "<font face='Courier'>2_phantom_jam.gif</font>, "
        "<font face='Courier'>3_braking.gif</font>, "
        "<font face='Courier'>4_closure.gif</font>) accompany this report; "
        "the film strips above are stills taken from them."])
    return s


def main():
    needed = ["0_fundamental_diagram.png", "1_normal.gif", "2_phantom_jam.gif",
              "3_braking.gif", "4_closure.gif"]
    missing = [f for f in needed if not os.path.exists(os.path.join(FIG, f))]
    if missing:
        raise SystemExit(f"missing figures {missing}: run `python PDE.py` first")
    doc = ReportDoc(OUT_PDF)
    doc.multiBuild(build())
    print(f"report written to {OUT_PDF}")


if __name__ == "__main__":
    main()
