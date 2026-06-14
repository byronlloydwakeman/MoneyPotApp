"""
Money Pots Dashboard — Streamlit UI
Run with:  streamlit run dashboard.py
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import plotly.graph_objects as go
import pdfplumber
import streamlit as st

# ─────────────────────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Money Pots",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────
# THEME / CUSTOM CSS
# ─────────────────────────────────────────────────────────────

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.block-container { padding-top: 1.5rem; padding-bottom: 2rem; }

[data-testid="metric-container"] {
    background: #1a1f2e; border: 1px solid #2a3044;
    border-radius: 12px; padding: 1rem 1.25rem;
}
[data-testid="metric-container"] label {
    color: #8892a4 !important; font-size: 0.78rem;
    letter-spacing: 0.05em; text-transform: uppercase;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-size: 1.6rem; font-weight: 600; color: #f0f4ff;
}
[data-testid="metric-container"] [data-testid="stMetricDelta"] { font-size: 0.82rem; }

.pot-card {
    background: #1a1f2e; border: 1px solid #2a3044;
    border-radius: 12px; padding: 1rem 1.25rem 0.85rem; margin-bottom: 0.6rem;
}
.pot-card-name  { font-size: 0.9rem; font-weight: 500; color: #c8d3e8; margin-bottom: 0.3rem; }
.pot-card-amount { font-size: 1.35rem; font-weight: 600; color: #f0f4ff; }
.pot-card-pct  { font-size: 0.78rem; color: #8892a4; margin-top: 0.1rem; }
.pot-badge-pct { display:inline-block; background:#252b3b; border-radius:4px;
                 padding:1px 6px; font-size:0.72rem; color:#8892a4; margin-left:6px; }
.pot-badge-abs { display:inline-block; background:#1e2a1e; border-radius:4px;
                 padding:1px 6px; font-size:0.72rem; color:#6abf6a; margin-left:6px; }
.pot-progress-track {
    background: #252b3b; border-radius: 4px; height: 6px;
    margin-top: 0.65rem; overflow: hidden;
}
.pot-progress-fill { height: 6px; border-radius: 4px; }

.free-card {
    background: linear-gradient(135deg, #0f2027 0%, #1a2f1a 100%);
    border: 1px solid #2a4a2a; border-radius: 14px;
    padding: 1.4rem 1.5rem; margin-top: 0.5rem;
}
.free-card-label  { font-size: 0.78rem; color: #6abf6a; text-transform: uppercase; letter-spacing: 0.06em; }
.free-card-amount { font-size: 2.4rem; font-weight: 600; color: #7ded7d; margin: 0.2rem 0 0; }
.free-card-sub    { font-size: 0.82rem; color: #4a8a4a; margin-top: 0.25rem; }
.free-card-warn   { background: linear-gradient(135deg, #2a1515 0%, #1a0f0f 100%);
                    border: 1px solid #5a2020; }
.free-card-warn .free-card-label  { color: #cf6a6a; }
.free-card-warn .free-card-amount { color: #ff7a7a; }
.free-card-warn .free-card-sub    { color: #8a3a3a; }

.section-header {
    font-size: 0.75rem; font-weight: 600; color: #556070;
    text-transform: uppercase; letter-spacing: 0.08em; margin: 1.5rem 0 0.6rem;
}
[data-testid="stSidebar"] { background: #0f1318; border-right: 1px solid #1e2535; }
.stTabs [data-baseweb="tab-list"] {
    gap: 0.25rem; background: #0f1318; border-radius: 8px; padding: 0.25rem;
}
.stTabs [data-baseweb="tab"]         { border-radius: 6px; color: #8892a4; padding: 0.4rem 1rem; font-size: 0.85rem; }
.stTabs [aria-selected="true"]       { background: #1a1f2e !important; color: #f0f4ff !important; }
hr { border-color: #1e2535; margin: 1rem 0; }
[data-testid="stDataFrame"] { border: 1px solid #2a3044; border-radius: 8px; overflow: hidden; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# COLOURS
# ─────────────────────────────────────────────────────────────

POT_COLOURS = {
    "Car":            "#5b8cff",
    "Adventures":     "#a78bfa",
    "Big Buys":       "#fb923c",
    "Emergency Fund": "#fbbf24",
    "Free":           "#7ded7d",
}

def pot_colour(name: str) -> str:
    return POT_COLOURS.get(name, "#8892a4")

# ─────────────────────────────────────────────────────────────
# DEFAULT POTS
# mode: "pct"  → allocation_pct used  (e.g. 15.0 means 15% of balance)
# mode: "abs"  → allocation_abs used  (e.g. 2000 means exactly £2,000)
# ─────────────────────────────────────────────────────────────

DEFAULT_BALANCE_POTS = [
    {"name": "Car",            "emoji": "🚗", "mode": "pct", "allocation_pct": 15.0, "allocation_abs": 500.0},
    {"name": "Adventures",     "emoji": "✈️", "mode": "pct", "allocation_pct": 10.0, "allocation_abs": 500.0},
    {"name": "Big Buys",       "emoji": "💵", "mode": "pct", "allocation_pct": 10.0, "allocation_abs": 500.0},
    {"name": "Emergency Fund", "emoji": "🛡️", "mode": "abs", "allocation_pct":  5.0, "allocation_abs": 2000.0},
]

EXPENSE_KEYWORDS = {
    "Car":        ["petrol","fuel","bp ","shell","esso","texaco","parking","halfords",
                   "kwik fit","mot ","car insurance","admiral","dvla","road tax","car wash"],
    "Travel":     ["trainline","national rail","gwr","avanti","lner","tfl","oyster",
                   "uber","ryanair","easyjet","british airways","booking.com","airbnb",
                   "premier inn","travelodge","megabus","national express"],
    "Food & Drink":["tesco","sainsbury","asda","morrisons","waitrose","aldi","lidl",
                    "co-op","mcdonald","kfc","burger king","subway","greggs","nando",
                    "pizza","domino","just eat","deliveroo","uber eats",
                    "costa","starbucks","caffe nero","pret","pub ","bar ","wetherspoon"],
    "Subscriptions":["netflix","spotify","apple.com","amazon prime","disney","sky ",
                     "adobe","microsoft","google one","icloud","gym","pure gym"],
    "Shopping":   ["amazon","ebay","asos","next ","h&m","zara","primark","argos",
                   "currys","john lewis","ikea","b&q","screwfix"],
    "Health":     ["pharmacy","boots ","superdrug","nhs ","dentist","specsavers","optician"],
    "Bills":      ["british gas","eon ","octopus energy","thames water","severn trent",
                   "bt ","sky broadband","virgin media","talktalk","council tax",
                   "vodafone","ee ","o2 ","three ","giffgaff","rent ","mortgage"],
}

# ─────────────────────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────────────────────

@dataclass
class Transaction:
    date: str
    description: str
    amount: float
    pot: str = "Uncategorised"

@dataclass
class StatementMonth:
    source_file: str
    period_label: str
    opening_balance: float
    closing_balance: float
    transactions: list = field(default_factory=list)

    @property
    def total_in(self):
        return sum(t.amount for t in self.transactions if t.amount > 0)

    @property
    def total_out(self):
        return abs(sum(t.amount for t in self.transactions if t.amount < 0))

# ─────────────────────────────────────────────────────────────
# ALLOCATION LOGIC
# ─────────────────────────────────────────────────────────────

def compute_allocations(balance: float, pots: list[dict]) -> tuple[dict[str, float], float]:
    """
    Returns ({pot_name: allocated_amount}, free_amount).

    Abs pots are satisfied first (capped at balance), then pct pots
    get their share of what's left. Free = remainder.
    """
    result: dict[str, float] = {}
    remaining = balance

    # Pass 1 — absolute pots
    for pot in pots:
        if pot["mode"] == "abs":
            amt = min(pot["allocation_abs"], remaining)
            result[pot["name"]] = round(amt, 2)
            remaining -= amt

    # Pass 2 — percentage pots (% of ORIGINAL balance, not remaining)
    for pot in pots:
        if pot["mode"] == "pct":
            amt = round(balance * pot["allocation_pct"] / 100, 2)
            # Don't exceed what's actually left
            amt = min(amt, remaining)
            result[pot["name"]] = amt
            remaining -= amt

    free = round(remaining, 2)
    return result, free

# ─────────────────────────────────────────────────────────────
# PDF PARSING
# ─────────────────────────────────────────────────────────────

_DATE_RE       = re.compile(r"^(\d{1,2}\s+\w{3}\s+\d{4})\s+(.+?)\s+([\d,]+\.\d{2})([DC])$")
_DATE_SHORT_RE = re.compile(r"^(\d{2}\s+\w{3})\s+(.+?)\s+([\d,]+\.\d{2})([DC])$")

def _parse_amount(raw, dr_cr):
    v = float(raw.replace(",", ""))
    return -v if dr_cr.upper() == "D" else v

def _period_label(lines):
    for line in lines[:25]:
        m = re.search(r"(January|February|March|April|May|June|July|August|"
                      r"September|October|November|December)\s+\d{4}", line)
        if m:
            return m.group(0)
    return "Unknown"

def _closing_balance(lines):
    for i, line in enumerate(lines):
        if "Account Summary" in line:
            for off in range(1, 10):
                if i + off >= len(lines): break
                chunk = lines[i + off]
                if "Closing" in chunk or chunk.lower().startswith("closing"):
                    m = re.search(r"[\d,]+\.\d{2}", chunk)
                    if m: return float(m.group().replace(",", ""))
    return None

def _opening_balance(lines):
    for i, line in enumerate(lines):
        if "Account Summary" in line:
            for off in range(1, 10):
                if i + off >= len(lines): break
                chunk = lines[i + off]
                if "Opening" in chunk or chunk.lower().startswith("opening"):
                    m = re.search(r"[\d,]+\.\d{2}", chunk)
                    if m: return float(m.group().replace(",", ""))
    return None

def parse_pdf(pdf_file) -> StatementMonth:
    transactions = []
    all_lines = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            all_lines.extend((page.extract_text() or "").split("\n"))

    period  = _period_label(all_lines)
    closing = _closing_balance(all_lines) or 0.0
    opening = _opening_balance(all_lines) or 0.0

    for line in all_lines:
        line = line.strip()
        m = _DATE_RE.match(line) or _DATE_SHORT_RE.match(line)
        if m:
            date_str, desc, amt_raw, dr_cr = m.groups()
            transactions.append(Transaction(date=date_str, description=desc.strip(),
                                            amount=_parse_amount(amt_raw, dr_cr)))

    if not transactions:
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                for table in (page.extract_tables() or []):
                    for row in table:
                        if not row or len(row) < 3: continue
                        cell0 = (row[0] or "").strip()
                        if not re.match(r"\d{1,2}\s+\w{3}", cell0): continue
                        try:
                            desc = (row[1] or "").strip()
                            for cell in reversed(row):
                                if cell and re.search(r"[\d,]+\.\d{2}", cell or ""):
                                    amt_raw = re.search(r"[\d,]+\.\d{2}", cell).group()
                                    dr_cr = "C" if "CR" in (cell or "").upper() else "D"
                                    transactions.append(Transaction(
                                        date=cell0, description=desc,
                                        amount=_parse_amount(amt_raw, dr_cr)))
                                    break
                        except Exception:
                            continue

    name = getattr(pdf_file, "name", str(pdf_file))
    return StatementMonth(source_file=Path(name).name, period_label=period,
                          opening_balance=opening, closing_balance=closing,
                          transactions=transactions)

def categorise(t: Transaction, keywords: dict) -> str:
    desc = t.description.lower()
    for pot_name, kws in keywords.items():
        if any(k.lower() in desc for k in kws):
            return pot_name
    return "Uncategorised"

# ─────────────────────────────────────────────────────────────
# SESSION STATE
# ─────────────────────────────────────────────────────────────

if "balance_pots" not in st.session_state:
    st.session_state.balance_pots = [dict(p) for p in DEFAULT_BALANCE_POTS]
if "statements" not in st.session_state:
    st.session_state.statements = []

# ─────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 💰 Money Pots")
    st.markdown("---")

    # ── Upload ────────────────────────────────────────────
    st.markdown('<p class="section-header">Bank Statements</p>', unsafe_allow_html=True)
    uploaded = st.file_uploader("Upload HSBC PDF statements", type="pdf",
                                accept_multiple_files=True, label_visibility="collapsed")
    if uploaded:
        with st.spinner("Reading statements…"):
            parsed = []
            for f in uploaded:
                try:
                    stmt = parse_pdf(f)
                    for t in stmt.transactions:
                        t.pot = categorise(t, EXPENSE_KEYWORDS) if t.amount < 0 else "Income"
                    parsed.append(stmt)
                except Exception as e:
                    st.warning(f"Couldn't read {f.name}: {e}")
            if parsed:
                st.session_state.statements = sorted(parsed, key=lambda s: s.period_label)
                st.success(f"Loaded {len(parsed)} statement(s)")

    st.markdown("---")

    # ── Pot controls ──────────────────────────────────────
    st.markdown('<p class="section-header">Balance Pot Allocations</p>', unsafe_allow_html=True)

    # Live balance for sidebar preview
    _preview_balance = (st.session_state.statements[-1].closing_balance
                        if st.session_state.statements else 0.0)

    for pot in st.session_state.balance_pots:
        st.markdown(
            f"<div style='margin:0.9rem 0 0.2rem;font-size:0.82rem;"
            f"color:#c8d3e8;font-weight:500;'>{pot['emoji']} {pot['name']}</div>",
            unsafe_allow_html=True,
        )

        # Mode toggle — radio rendered horizontally via columns
        c1, c2 = st.columns(2)
        with c1:
            mode_pct = st.button("% of balance", key=f"mode_pct_{pot['name']}",
                                 type="primary" if pot["mode"] == "pct" else "secondary",
                                 use_container_width=True)
        with c2:
            mode_abs = st.button("£ fixed amount", key=f"mode_abs_{pot['name']}",
                                 type="primary" if pot["mode"] == "abs" else "secondary",
                                 use_container_width=True)
        if mode_pct:
            pot["mode"] = "pct"
            st.rerun()
        if mode_abs:
            pot["mode"] = "abs"
            st.rerun()

        if pot["mode"] == "pct":
            val = st.slider("", min_value=0.0, max_value=50.0,
                            value=float(pot["allocation_pct"]), step=0.5,
                            key=f"slider_pct_{pot['name']}",
                            format="%.1f%%")
            pot["allocation_pct"] = val
            if _preview_balance > 0:
                preview_amt = _preview_balance * val / 100
                st.markdown(
                    f"<div style='font-size:0.75rem;color:#6abf6a;"
                    f"margin-top:-0.4rem;'>≈ £{preview_amt:,.0f}</div>",
                    unsafe_allow_html=True)
        else:
            val = st.number_input("", min_value=0.0, max_value=100000.0,
                                  value=float(pot["allocation_abs"]), step=50.0,
                                  format="%.2f", key=f"input_abs_{pot['name']}",
                                  label_visibility="collapsed")
            pot["allocation_abs"] = val
            if _preview_balance > 0:
                pct_equiv = (val / _preview_balance * 100) if _preview_balance else 0
                st.markdown(
                    f"<div style='font-size:0.75rem;color:#8892a4;"
                    f"margin-top:-0.4rem;'>≈ {pct_equiv:.1f}% of current balance</div>",
                    unsafe_allow_html=True)

    # Running total
    st.markdown("---")
    if _preview_balance > 0:
        pot_amounts_preview, free_preview = compute_allocations(
            _preview_balance, st.session_state.balance_pots)
        total_allocated = _preview_balance - free_preview
        total_pct_preview = total_allocated / _preview_balance * 100
        free_pct_preview  = free_preview   / _preview_balance * 100
        colour = "#7ded7d" if free_preview >= 0 else "#ff7a7a"
        st.markdown(
            f"<div style='padding:0.6rem 0.75rem;background:#1a1f2e;"
            f"border-radius:8px;border:1px solid #2a3044;'>"
            f"<span style='color:#8892a4;font-size:0.78rem;'>ALLOCATED</span><br>"
            f"<span style='font-size:1.05rem;font-weight:600;color:{colour};'>"
            f"£{total_allocated:,.0f} · {total_pct_preview:.1f}%</span><br>"
            f"<span style='font-size:0.82rem;color:{colour};'>"
            f"£{free_preview:,.0f} free ({free_pct_preview:.1f}%)</span></div>",
            unsafe_allow_html=True)
    else:
        st.markdown(
            "<div style='padding:0.6rem 0.75rem;background:#1a1f2e;"
            "border-radius:8px;border:1px solid #2a3044;"
            "color:#556070;font-size:0.82rem;'>"
            "Upload a statement to see live amounts</div>",
            unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
# MAIN CONTENT
# ─────────────────────────────────────────────────────────────

statements   = st.session_state.statements
balance_pots = st.session_state.balance_pots

if statements:
    latest  = statements[-1]
    balance = latest.closing_balance
    period  = latest.period_label
else:
    latest  = None
    balance = 0.0
    period  = "No statement loaded"

pot_amounts, free_amount = compute_allocations(balance, balance_pots)
total_allocated = balance - free_amount
free_pct  = (free_amount  / balance * 100) if balance else 0.0
alloc_pct = (total_allocated / balance * 100) if balance else 0.0

# ── Header ────────────────────────────────────────────────────
col_title, col_period = st.columns([3, 1])
with col_title:
    st.markdown("## 💰 Money Pots")
with col_period:
    st.markdown(f"<div style='text-align:right;padding-top:0.6rem;"
                f"color:#8892a4;font-size:0.82rem;'>As of {period}</div>",
                unsafe_allow_html=True)

m1, m2, m3, m4 = st.columns(4)
with m1:
    st.metric("Current Balance", f"£{balance:,.2f}")
with m2:
    st.metric("Free Money", f"£{free_amount:,.2f}", delta=f"{free_pct:.1f}% unallocated")
with m3:
    st.metric("Allocated", f"£{total_allocated:,.2f}", delta=f"{alloc_pct:.1f}% in pots")
with m4:
    st.metric("Income (month)", f"£{latest.total_in:,.2f}" if latest else "— upload above")

st.markdown("---")

# ── TABS ──────────────────────────────────────────────────────
tab_pots, tab_history = st.tabs([
    "🪣 Balance Pots", "📈 History"
])

# ═══════════════════════════════════════════════
# TAB 1 — BALANCE POTS
# ═══════════════════════════════════════════════
with tab_pots:
    col_cards, col_chart = st.columns([1, 1], gap="large")

    with col_cards:
        st.markdown('<p class="section-header">Your Pots</p>', unsafe_allow_html=True)
        for pot in balance_pots:
            amount = pot_amounts[pot["name"]]
            colour = pot_colour(pot["name"])
            pct_of_balance = (amount / balance * 100) if balance else 0.0

            # Mode badge
            if pot["mode"] == "abs":
                badge = f'<span class="pot-badge-abs">£ fixed</span>'
                sub   = f"£{pot['allocation_abs']:,.0f} target · {pct_of_balance:.1f}% of balance"
            else:
                badge = f'<span class="pot-badge-pct">{pot["allocation_pct"]:.1f}%</span>'
                sub   = f"{pot['allocation_pct']:.1f}% of balance"

            # Progress bar fill — for abs pots show how full vs target,
            # for pct pots show the raw percentage
            if pot["mode"] == "abs":
                fill = min(100, (amount / pot["allocation_abs"] * 100)) if pot["allocation_abs"] else 0
            else:
                fill = min(100, pot["allocation_pct"] * 2)  # scale: 50% → full bar

            st.markdown(
                f"""<div class="pot-card">
                  <div class="pot-card-name">{pot['emoji']} {pot['name']}{badge}</div>
                  <div class="pot-card-amount">£{amount:,.2f}</div>
                  <div class="pot-card-pct">{sub}</div>
                  <div class="pot-progress-track">
                    <div class="pot-progress-fill" style="width:{fill}%;background:{colour};"></div>
                  </div>
                </div>""",
                unsafe_allow_html=True,
            )

        # Free money card
        warn_class = "free-card-warn" if free_amount < 0 else ""
        st.markdown(
            f"""<div class="free-card {warn_class}">
              <div class="free-card-label">💰 Free Money</div>
              <div class="free-card-amount">£{free_amount:,.2f}</div>
              <div class="free-card-sub">{free_pct:.1f}% of balance — yours to spend</div>
            </div>""",
            unsafe_allow_html=True,
        )

    with col_chart:
        st.markdown('<p class="section-header">Allocation</p>', unsafe_allow_html=True)
        labels  = [p["name"] for p in balance_pots] + ["Free"]
        values  = [pot_amounts[p["name"]] for p in balance_pots] + [max(0, free_amount)]
        colours = [pot_colour(p["name"]) for p in balance_pots] + [pot_colour("Free")]

        fig = go.Figure(go.Pie(
            labels=labels, values=values, hole=0.62,
            marker=dict(colors=colours, line=dict(color="#0f1318", width=2)),
            textinfo="label+percent",
            textfont=dict(size=12, color="#c8d3e8"),
            hovertemplate="<b>%{label}</b><br>£%{value:,.2f}<br>%{percent}<extra></extra>",
        ))
        fig.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False, margin=dict(t=10, b=10, l=10, r=10), height=380,
            annotations=[dict(text=f"<b>£{balance:,.0f}</b>",
                              font=dict(size=22, color="#f0f4ff"), showarrow=False)],
        )
        st.plotly_chart(fig, use_container_width=True)

        # Stacked bar
        st.markdown('<p class="section-header">Balance split</p>', unsafe_allow_html=True)
        bar_fig = go.Figure()
        for pot in balance_pots:
            bar_fig.add_trace(go.Bar(
                name=pot["name"], x=[pot_amounts[pot["name"]]], y=["Balance"],
                orientation="h", marker_color=pot_colour(pot["name"]),
                hovertemplate=f"<b>{pot['name']}</b><br>£%{{x:,.2f}}<extra></extra>",
            ))
        bar_fig.add_trace(go.Bar(
            name="Free", x=[max(0, free_amount)], y=["Balance"],
            orientation="h", marker_color=pot_colour("Free"),
            hovertemplate="<b>Free</b><br>£%{x:,.2f}<extra></extra>",
        ))
        bar_fig.update_layout(
            barmode="stack", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            height=90, margin=dict(t=0, b=0, l=0, r=0), showlegend=False,
            xaxis=dict(showgrid=False, showticklabels=False, zeroline=False),
            yaxis=dict(showgrid=False, showticklabels=False, zeroline=False),
        )
        st.plotly_chart(bar_fig, use_container_width=True)

        # Pot legend showing mode
        st.markdown('<p class="section-header">Pot modes</p>', unsafe_allow_html=True)
        for pot in balance_pots:
            colour = pot_colour(pot["name"])
            if pot["mode"] == "abs":
                mode_label = f"£{pot['allocation_abs']:,.0f} fixed target"
            else:
                mode_label = f"{pot['allocation_pct']:.1f}% of balance"
            st.markdown(
                f"<div style='display:flex;align-items:center;gap:8px;margin-bottom:6px;"
                f"font-size:0.82rem;color:#c8d3e8;'>"
                f"<div style='width:10px;height:10px;border-radius:2px;"
                f"background:{colour};flex-shrink:0;'></div>"
                f"<span style='flex:1;'>{pot['emoji']} {pot['name']}</span>"
                f"<span style='color:#556070;'>{mode_label}</span></div>",
                unsafe_allow_html=True,
            )

# ═══════════════════════════════════════════════
# TAB 2 — HISTORY
# ═══════════════════════════════════════════════
with tab_history:
    if len(statements) < 2:
        st.info("Upload multiple statements to see trends over time.")
    else:
        import pandas as pd
        months  = [s.period_label  for s in statements]
        income  = [s.total_in      for s in statements]
        spent   = [s.total_out     for s in statements]
        closing = [s.closing_balance for s in statements]

        fig3 = go.Figure()
        fig3.add_trace(go.Scatter(x=months, y=income, name="Income",
                                  line=dict(color="#5b8cff", width=2),
                                  hovertemplate="£%{y:,.2f}<extra>Income</extra>"))
        fig3.add_trace(go.Scatter(x=months, y=spent, name="Spending",
                                  line=dict(color="#fb923c", width=2),
                                  hovertemplate="£%{y:,.2f}<extra>Spending</extra>"))
        fig3.add_trace(go.Scatter(x=months, y=closing, name="Balance",
                                  line=dict(color="#7ded7d", width=2.5, dash="dot"),
                                  hovertemplate="£%{y:,.2f}<extra>Balance</extra>"))
        fig3.update_layout(
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            height=380, margin=dict(t=10, b=10, l=0, r=0),
            legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#c8d3e8")),
            xaxis=dict(showgrid=False, color="#8892a4"),
            yaxis=dict(showgrid=True, gridcolor="#1e2535", tickprefix="£", color="#8892a4"),
            font=dict(color="#c8d3e8"), hovermode="x unified",
        )
        st.plotly_chart(fig3, use_container_width=True)

        rows = []
        for s in statements:
            surplus = s.total_in - s.total_out
            rows.append({
                "Period": s.period_label,
                "Income": f"£{s.total_in:,.2f}",
                "Spending": f"£{s.total_out:,.2f}",
                "Surplus": f"{'£' if surplus >= 0 else '-£'}{abs(surplus):,.2f}",
                "Closing Balance": f"£{s.closing_balance:,.2f}",
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────────────────────
st.markdown(
    "<hr><p style='text-align:center;color:#3a4555;font-size:0.75rem;'>"
    "Money Pots • reads HSBC PDF statements locally • no data leaves your machine</p>",
    unsafe_allow_html=True,
)