# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from html import escape
import re
import sympy as s
from ..i18n import get_language, tr
from .formatter import VietnameseFormatter

_LOCKED_LABELS = frozenset({
    "Phân tích",
    "ƯCLN",
    "BCNN",
    "Ước chung lớn nhất",
    "Mẫu chung",
    "Factorization",
    "Prime factorization",
    "GCD",
    "LCM",
    "Greatest common divisor",
    "Least common multiple",
    "Common denominator",
})

_PRIMARY_RESULT_LABELS = frozenset({"Kết quả", "Result"})

_REPORT_CSS = """\
:root {
  color-scheme: light dark;
  --bg: #ffffff;
  --fg: #1b1f23;
  --muted: #57606a;
  --border: #d0d7de;
  --surface: #f6f8fa;
  --accent: #0969da;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0d1117;
    --fg: #e6edf3;
    --muted: #8b949e;
    --border: #30363d;
    --surface: #161b22;
    --accent: #58a6ff;
  }
}
body {
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
  line-height: 1.6;
  color: var(--fg);
  background: var(--bg);
  margin: 0;
  padding: 1.5rem 1rem;
}
main {
  max-width: 860px;
  margin: 0 auto;
}
header {
  border-bottom: 2px solid var(--accent);
  padding-bottom: 0.75rem;
  margin-bottom: 1.5rem;
}
h1 {
  font-size: 1.5rem;
  margin: 0 0 0.35rem 0;
}
.report-context {
  margin: 0;
  color: var(--muted);
  font-size: 0.95rem;
}
section {
  margin: 1.25rem 0;
  padding: 1rem 1.15rem;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
}
h2 {
  font-size: 1.12rem;
  margin: 0 0 0.75rem 0;
  color: var(--accent);
}
ul.math-list {
  list-style: none;
  margin: 0;
  padding: 0;
}
ul.math-list li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.45rem;
  padding: 0.45rem 0;
  border-bottom: 1px solid var(--border);
}
ul.math-list li:last-child {
  border-bottom: none;
}
ul.math-list math {
  display: inline-block;
  font-size: 1.12rem;
}
details {
  margin-top: 0.6rem;
}
summary {
  cursor: pointer;
  font-weight: 600;
}
pre {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0.75rem;
  overflow-x: auto;
  white-space: pre-wrap;
  margin: 0.5rem 0 0 0;
}
@media print {
  body { background: #fff; color: #000; padding: 0; }
  section { break-inside: avoid; background: #fff; }
}
"""


def _is_primary_result_label(label):
    return label in _PRIMARY_RESULT_LABELS or label == tr("result.default_row_label")


def get_decimal_places():
    try:
        import config

        val = int(config.conf["casio_fx"]["decimalPlaces"])
        return max(2, min(15, val))
    except Exception:
        return 8


def _get_angle_unit_label():
    try:
        import config

        unit = str(config.conf["casio_fx"]["angleUnit"]).lower()
        return tr("pad.angle_deg") if unit == "deg" else tr("pad.angle_rad")
    except Exception:
        return tr("pad.angle_deg")


def tex_text(text):
    chars = {
        "\\": r"\backslash ",
        "{": r"\{",
        "}": r"\}",
        "_": r"\_",
        "%": r"\%",
        "&": r"\&",
        "#": r"\#",
        "$": r"\$",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
    }
    return r"\text{" + "".join(chars.get(c, c) for c in str(text)) + "}"


def _clean_problem_label(label):
    """Strip input examples/hints from field labels displayed in the report."""
    text = str(label or "").strip()
    text = re.split(
        r"\s*,?\s*\(?\s*(?:ví\s+dụ\b|vd\.?\b|ngăn\s+bằng\b|cách\s+nhau\s+bằng\b|phân\s+cách\s+bằng\b|dùng\b|e\.g\.?\b|for\s+example\b|separated\s+by\b|use\b)",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return text.strip(" \t\r\n,;:-(") or tr("result.default_data_label")


def sources_html(sources):
    """Render each problem input field as a labeled item with standalone MathML."""
    items = []
    for label, field in sources:
        markup = getattr(field, "xml", "")
        if not markup:
            continue
        clean_lbl = escape(_clean_problem_label(label))
        items.append(f"<li><strong>{clean_lbl}: </strong>{markup}</li>")
    if not items:
        return ""
    return '<ul class="math-list">' + "".join(items) + "</ul>"


def render_report_html(
    title,
    problem_html,
    result_html,
    context_items=(),
    meta_html="",
    meta_heading=None,
    latex_code="",
    spoken_text="",
    extra_details=(),
):
    """Generate a clean HTML5/MathML document suitable for NVDA Browse Mode and external browsers."""
    lang = escape(get_language(), quote=True)
    safe_title = escape(str(title or tr("result.default_title")))
    context_text = " · ".join(str(item) for item in context_items if item)
    context_block = (
        f'<p class="report-context">{escape(context_text)}</p>'
        if context_text
        else ""
    )

    sections = []
    sec_num = 1

    problem_body = problem_html.strip() if problem_html else ""
    if not problem_body:
        problem_body = f"<p>{escape(tr('result.no_problem_data'))}</p>"
    sec_prob_title = escape(tr("result.sec_problem", num=sec_num))
    sections.append(f"<section><h2>{sec_prob_title}</h2>{problem_body}</section>")
    sec_num += 1

    sec_res_title = escape(tr("result.sec_result", num=sec_num))
    sections.append(f"<section><h2>{sec_res_title}</h2>{result_html}</section>")
    sec_num += 1

    if meta_html and meta_html.strip():
        resolved_meta_heading = tr("result.meta_heading") if meta_heading is None else str(meta_heading)
        safe_meta_heading = escape(resolved_meta_heading)
        sections.append(
            f"<section><h2>{sec_num}. {safe_meta_heading}</h2>{meta_html}</section>"
        )
        sec_num += 1

    detail_blocks = []
    if latex_code and str(latex_code).strip():
        detail_blocks.append(
            f"<details><summary>{escape(tr('result.latex_summary'))}</summary>"
            f"<pre><code>{escape(str(latex_code))}</code></pre></details>"
        )
    if spoken_text and str(spoken_text).strip():
        detail_blocks.append(
            f"<details><summary>{escape(tr('result.spoken_summary'))}</summary>"
            f"<pre>{escape(str(spoken_text))}</pre></details>"
        )
    for summary_label, code_body in extra_details:
        if code_body and str(code_body).strip():
            detail_blocks.append(
                f"<details><summary>{escape(str(summary_label))}</summary>"
                f"<pre><code>{escape(str(code_body))}</code></pre></details>"
            )
    if detail_blocks:
        sec_markup_title = escape(tr("result.sec_markup", num=sec_num))
        sections.append(
            f"<section><h2>{sec_markup_title}</h2>"
            + "".join(detail_blocks)
            + "</section>"
        )

    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; style-src \'unsafe-inline\'">'
        f"<title>{safe_title}</title>"
        f"<style>{_REPORT_CSS}</style>"
        f'</head><body><main lang="{lang}">'
        f"<header><h1>{safe_title}</h1>{context_block}</header>"
        + "".join(sections)
        + "</main></body></html>"
    )


def _is_unsimplified_integer_factorization(val):
    if not isinstance(val, (s.Mul, s.Pow)):
        return False
    atoms = val.atoms()
    if not atoms or not all(isinstance(a, s.Integer) for a in atoms):
        return False
    simplified = s.simplify(val)
    return isinstance(simplified, s.Integer) and val != simplified


class AnswerView:
    def __init__(self, raw, speech, rows, title, sources=(), meta=()):
        self.sources = tuple(sources)
        self.meta = tuple((str(k), v if isinstance(v, str) else s.sympify(v)) for k, v in meta)
        self.title = str(title)
        parsed_rows = []
        for label, val in rows:
            lbl = str(label)
            if isinstance(val, (str, s.Basic)):
                parsed = val
            else:
                try:
                    parsed = s.sympify(val)
                except Exception:
                    parsed = str(val)
            parsed_rows.append((lbl, parsed))
        self.rows = tuple(parsed_rows)
        if not raw and self.rows:
            raw = self._build_raw(self.rows)
        self.original = (str(raw), str(speech))
        self.decimal = False

    @staticmethod
    def _build_raw(rows):
        if len(rows) == 1 and _is_primary_result_label(rows[0][0]):
            return str(rows[0][1])
        return "\n".join(f"{k}: {v}" for k, v in rows)

    @staticmethod
    def convertible(val, label=""):
        if label in _LOCKED_LABELS:
            return False
        if not isinstance(val, s.Expr):
            return False
        if not val.is_number or val.is_finite is not True:
            return False
        if isinstance(val, (s.Integer, s.Float)):
            return False
        if _is_unsimplified_integer_factorization(val):
            return False
        if val.has(s.I):
            re_part, im_part = val.as_real_imag()
            re_conv = not isinstance(re_part, (s.Integer, s.Float))
            im_conv = not isinstance(im_part, (s.Integer, s.Float))
            return re_conv or im_conv
        return True

    def can_toggle(self):
        return any(self.convertible(v, k) for k, v in self.rows)

    def values(self):
        digits = get_decimal_places()
        return [
            (k, v.evalf(digits) if self.decimal and self.convertible(v, k) else v)
            for k, v in self.rows
        ]

    def toggle(self):
        if self.can_toggle():
            self.decimal = not self.decimal
        return self.text()

    def text(self):
        if not self.decimal:
            return self.original
        fmt = VietnameseFormatter().format_expression
        vals = self.values()
        if len(vals) == 1 and _is_primary_result_label(vals[0][0]):
            return str(vals[0][1]), fmt(vals[0][1])
        raw_lines = [f"{k}: {v}" for k, v in vals]
        speech_lines = [
            f"{k}: " + (v if isinstance(v, str) else fmt(v))
            for k, v in vals
        ]
        return "\n".join(raw_lines), "\n".join(speech_lines)

    def problem_summary(self, max_len=85):
        parts = []
        for label, field in self.sources:
            raw_val = (getattr(field, "original", "") or getattr(field, "tex", "") or "").strip()
            if not raw_val:
                continue
            clean_lbl = _clean_problem_label(label)
            if len(self.sources) == 1:
                parts.append(raw_val)
            else:
                parts.append(f"{clean_lbl}: {raw_val}")
        summary = "; ".join(parts)
        if len(summary) > max_len:
            summary = summary[: max_len - 1].rstrip() + "…"
        return summary

    def primary_scalar(self, row_index=None):
        vals = self.values()
        if not vals:
            return None
        candidates = []
        if row_index is not None and 0 <= row_index < len(vals):
            candidates.append(vals[row_index])
        candidates.extend(vals)
        for _, val in candidates:
            if isinstance(val, s.Expr) and val.is_number and val.is_finite is True:
                if _is_unsimplified_integer_factorization(val):
                    return s.simplify(val)
                return val
        return None

    def primary_integer(self, row_index=None):
        val = self.primary_scalar(row_index=row_index)
        if val is None:
            return None
        if isinstance(val, s.Integer):
            return int(val)
        simplified = s.simplify(val)
        if isinstance(simplified, s.Integer):
            return int(simplified)
        return None

    def meta_speech(self):
        if not self.meta:
            return ""
        fmt = VietnameseFormatter().format_expression
        return "\n".join(
            f"{k}: " + (v if isinstance(v, str) else fmt(v))
            for k, v in self.meta
        )

    def copy_full_text(self):
        _, current_display = self.text()
        lines = [self.title]
        for k, f in self.sources:
            val_txt = (getattr(f, "original", "") or getattr(f, "tex", "") or "").strip()
            if val_txt:
                lines.append(f"{_clean_problem_label(k)}: {val_txt}")
        lines.append(tr("result.copy_result_heading"))
        lines.append(current_display)
        meta_txt = self.meta_speech()
        if meta_txt:
            lines.append(tr("result.copy_meta_heading"))
            lines.append(meta_txt)
        tex_code = self.tex()
        if tex_code:
            lines.append(tr("result.copy_latex_heading"))
            lines.append(tex_code)
        return "\n".join(lines)

    def tex(self):
        vals = self.values()
        lines = []
        for k, v in vals:
            rendered = tex_text(v) if isinstance(v, str) else s.latex(v)
            if len(vals) == 1 and _is_primary_result_label(k):
                lines.append(rendered)
            else:
                lines.append(tex_text(k + ": ") + rendered)
        return "\n".join(lines)

    @staticmethod
    def _value_to_element(val):
        from .latex_math import el, expression_element

        if isinstance(val, str):
            return el("mtext", text=val)
        try:
            return expression_element(val)
        except Exception:
            return el("mtext", text=str(val))

    @classmethod
    def _value_to_mathml(cls, val):
        from .latex_math import wrap

        return wrap(cls._value_to_element(val))

    def _render_pair_item(self, label, val):
        safe_label = escape(str(label))
        if isinstance(val, str):
            return f"<li><strong>{safe_label}: </strong>{escape(val)}</li>"
        try:
            ml = self._value_to_mathml(val)
            return f"<li><strong>{safe_label}: </strong>{ml}</li>"
        except Exception:
            return f"<li><strong>{safe_label}: </strong>{escape(str(val))}</li>"

    def mathml(self):
        from .latex_math import el, wrap

        vals = self.values()
        if len(vals) == 1 and _is_primary_result_label(vals[0][0]):
            return wrap(self._value_to_element(vals[0][1]))
        if not vals:
            return wrap(el("mtext", text=self.text()[1]))
        table_rows = [
            el("mtr", el("mtd", el("mtext", text=k)), el("mtd", self._value_to_element(v)))
            for k, v in vals
        ]
        return wrap(el("mtable", *table_rows))

    def html(self):
        vals = self.values()
        _, spoken_full = self.text()

        if not vals:
            result_html = f"<p>{escape(spoken_full)}</p>"
        else:
            result_items = [self._render_pair_item(k, v) for k, v in vals]
            result_html = '<ul class="math-list">' + "".join(result_items) + "</ul>"

        meta_html = ""
        if self.meta:
            meta_items = [self._render_pair_item(k, v) for k, v in self.meta]
            meta_html = '<ul class="math-list">' + "".join(meta_items) + "</ul>"

        spoken_blocks = []
        if spoken_full:
            spoken_blocks.append(spoken_full)
        meta_spoken = self.meta_speech()
        if meta_spoken:
            spoken_blocks.append(tr("result.copy_meta_heading") + "\n" + meta_spoken)

        digits = get_decimal_places()
        mode_note = (
            tr("result.mode_decimal", digits=digits)
            if self.decimal
            else tr("result.mode_exact")
        )
        context_items = (
            tr("result.context_angle", unit=_get_angle_unit_label()),
            mode_note,
        )

        return render_report_html(
            title=self.title,
            problem_html=sources_html(self.sources),
            result_html=result_html,
            context_items=context_items,
            meta_html=meta_html,
            meta_heading=tr("result.meta_heading"),
            latex_code=self.tex(),
            spoken_text="\n\n".join(spoken_blocks),
        )
