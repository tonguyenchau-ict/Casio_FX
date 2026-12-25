# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import unicodedata
from ..i18n import get_language, tr, tr_lang
from .catalog import SCHOOL_SPECS, get_school_entry

STO_REGISTERS = ("A", "B", "C", "D")

_OPTN_SNIPPET_SPECS = (
    ("1", "optn.snip.sqrt", "sqrt()", r"\sqrt{}"),
    ("2", "optn.snip.frac", "()/", r"\frac{}{}"),
    ("3", "optn.snip.pow", "^", "^{}"),
    ("4", "optn.snip.pi", "pi", r"\pi"),
    ("5", "optn.snip.ans", "Ans", "Ans"),
    ("6", "optn.snip.deriv", "diff(, x)", r"\frac{d}{dx} "),
    ("7", "optn.snip.def_int", "integrate(, (x, 0, 1))", r"\int_{0}^{1}  dx"),
    ("8", "optn.snip.lim", "limit(, x, 0)", r"\lim_{x \to 0} "),
)


def get_optn_snippets(lang=None):
    target_lang = lang or get_language()
    return tuple(
        (code, tr_lang(target_lang, key), lin_s, tex_s)
        for code, key, lin_s, tex_s in _OPTN_SNIPPET_SPECS
    )


class _DynamicOptnSnippets(Sequence):
    def __getitem__(self, index):
        return get_optn_snippets()[index]

    def __len__(self):
        return len(_OPTN_SNIPPET_SPECS)

    def __iter__(self):
        return iter(get_optn_snippets())


OPTN_SNIPPETS = _DynamicOptnSnippets()


@dataclass(frozen=True)
class JumpTarget:
    kind: str
    key: str
    label: str
    code: str = ""
    category: str = ""
    params: dict = field(default_factory=dict)


@dataclass(frozen=True)
class RouterStep:
    status: str
    message: str
    target: JumpTarget = None
    register: str = ""


def normalize_search_text(text):
    if not text:
        return ""
    s_txt = str(text).replace("đ", "d").replace("Đ", "D").lower()
    norm = unicodedata.normalize("NFD", s_txt)
    return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")


def _leaf(kind, key, label, code, category, **params):
    return JumpTarget(
        kind=kind,
        key=key,
        label=label,
        code=code,
        category=category,
        params=dict(params),
    )


def _build_school_subbranches(lang=None):
    target_lang = lang or get_language()
    by_cat = {}
    for s_key in SCHOOL_SPECS:
        cat_name, title, _ = get_school_entry(s_key, lang=target_lang)
        by_cat.setdefault(cat_name, []).append((s_key, title))

    sub = {}
    cat_keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9"]
    item_keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "A", "B", "C"]
    for c_idx, (cat_name, items) in enumerate(by_cat.items()):
        if c_idx >= len(cat_keys):
            break
        ck = cat_keys[c_idx]
        children = {}
        full_cat = tr_lang(target_lang, "menu.cat.school_prefix", group=cat_name)
        for i_idx, (s_key, title) in enumerate(items):
            if i_idx >= len(item_keys):
                break
            ik = item_keys[i_idx]
            code = f"7-{ck}-{ik}"
            children[ik] = _leaf("school", s_key, title, code, full_cat)
        if children:
            sub[ck] = (cat_name, children)
    return sub


def _build_ineq_degree_branch(deg, cat_ineq, target_lang):
    return (
        tr_lang(target_lang, "menu.branch.ineq_deg", deg=deg),
        {
            "1": _leaf(
                "legacy",
                "InequalityDialog",
                tr_lang(target_lang, "menu.item.ineq_gt", deg=deg),
                f"A-{deg}-1",
                cat_ineq,
                degree=deg,
                sign=">",
            ),
            "2": _leaf(
                "legacy",
                "InequalityDialog",
                tr_lang(target_lang, "menu.item.ineq_lt", deg=deg),
                f"A-{deg}-2",
                cat_ineq,
                degree=deg,
                sign="<",
            ),
            "3": _leaf(
                "legacy",
                "InequalityDialog",
                tr_lang(target_lang, "menu.item.ineq_ge", deg=deg),
                f"A-{deg}-3",
                cat_ineq,
                degree=deg,
                sign=">=",
            ),
            "4": _leaf(
                "legacy",
                "InequalityDialog",
                tr_lang(target_lang, "menu.item.ineq_le", deg=deg),
                f"A-{deg}-4",
                cat_ineq,
                degree=deg,
                sign="<=",
            ),
        },
    )


def get_menu_tree(lang=None):
    target_lang = lang or get_language()
    t = lambda key, **kw: tr_lang(target_lang, key, **kw)

    cat_basic = t("menu.cat.basic")
    cat_num = t("menu.cat.num")
    cat_calc = t("menu.cat.calc")
    cat_vec = t("menu.cat.vec")
    cat_eq = t("menu.cat.eq")
    cat_ineq = t("menu.cat.ineq")
    cat_mem = t("menu.cat.mem")

    return {
        "0": _leaf("latex", "LatexDialog", t("menu.item.latex"), "0", cat_basic),
        "1": _leaf("legacy", "ExpressionDialog", t("menu.item.expr"), "1", cat_basic),
        "2": _leaf("legacy", "ComplexNumberDialog", t("menu.item.complex"), "2", cat_basic),
        "3": (
            t("menu.branch.num_comb"),
            {
                "1": _leaf("legacy", "PrimeFactorDialog", t("menu.item.prime"), "3-1", cat_num),
                "6": _leaf("legacy", "CombinatoricsDialog", t("menu.item.comb"), "3-6", cat_num),
            },
        ),
        "4": (
            t("menu.branch.calc_trig"),
            {
                "1": _leaf("legacy", "DerivativeDialog", t("menu.item.deriv"), "4-1", cat_calc),
                "2": _leaf("legacy", "IntegralDialog", t("menu.item.integral"), "4-2", cat_calc),
                "6": _leaf("legacy", "TrigonometryDialog", t("menu.item.trig"), "4-6", cat_calc),
            },
        ),
        "5": (
            t("menu.branch.vec"),
            {
                "1": _leaf("legacy", "Vector3DDialog", t("menu.item.vec3d"), "5-1", cat_vec),
            },
        ),
        "6": (
            t("menu.branch.stat_reg"),
            {
                "2": _leaf("legacy", "RegressionDialog", t("menu.item.reg"), "6-2", cat_vec),
            },
        ),
        "7": (
            t("menu.branch.school"),
            _build_school_subbranches(lang=target_lang),
        ),
        "8": _leaf("legacy", "TableModeDialog", t("menu.item.table"), "8", cat_calc),
        "9": (
            t("menu.branch.eq_sys"),
            {
                "1": (
                    t("menu.branch.lin_sys"),
                    {
                        "2": _leaf("legacy", "LinearSystem2Dialog", t("menu.item.lin2"), "9-1-2", cat_eq),
                        "3": _leaf("legacy", "LinearSystem3Dialog", t("menu.item.lin3"), "9-1-3", cat_eq),
                        "4": _leaf("legacy", "LinearSystem4Dialog", t("menu.item.lin4"), "9-1-4", cat_eq),
                    },
                ),
                "2": (
                    t("menu.branch.poly_eq"),
                    {
                        "2": _leaf("legacy", "QuadraticEquationDialog", t("menu.item.quad"), "9-2-2", cat_eq),
                        "3": _leaf("legacy", "CubicEquationDialog", t("menu.item.cubic"), "9-2-3", cat_eq),
                        "4": _leaf("legacy", "QuarticEquationDialog", t("menu.item.quartic"), "9-2-4", cat_eq),
                    },
                ),
                "3": _leaf("legacy", "SolveArbitraryDialog", t("menu.item.solve"), "9-3", cat_eq),
            },
        ),
        "A": (
            t("menu.branch.ineq"),
            {
                "0": _leaf("legacy", "InequalityDialog", t("menu.item.ineq_custom"), "A-0", cat_ineq),
                "2": _build_ineq_degree_branch(2, cat_ineq, target_lang),
                "3": _build_ineq_degree_branch(3, cat_ineq, target_lang),
                "4": _build_ineq_degree_branch(4, cat_ineq, target_lang),
            },
        ),
        "H": _leaf("legacy", "HistoryDialog", t("menu.item.history"), "H", cat_mem),
    }


class _DynamicMenuTree(Mapping):
    def __getitem__(self, key):
        return get_menu_tree()[key]

    def __iter__(self):
        return iter(get_menu_tree())

    def __len__(self):
        return len(get_menu_tree())

    def __contains__(self, key):
        return key in get_menu_tree()


MENU_TREE = _DynamicMenuTree()


def iter_menu_catalog(lang=None):
    items = []
    seen_keys = set()

    def walk(subtree):
        for _, val in subtree.items():
            if isinstance(val, JumpTarget):
                dedup_id = (val.kind, val.key, tuple(sorted(val.params.items())))
                if val.key == "InequalityDialog" and val.params:
                    continue
                if dedup_id not in seen_keys:
                    seen_keys.add(dedup_id)
                    items.append(val)
            else:
                _, children = val
                walk(children)

    walk(get_menu_tree(lang=lang))
    return tuple(items)


_KEY_TO_CODE = {}
for _item in iter_menu_catalog(lang="en"):
    if _item.key not in _KEY_TO_CODE:
        _KEY_TO_CODE[_item.key] = _item.code


def get_code_for_key(ident_key):
    return _KEY_TO_CODE.get(ident_key, "")


def _format_children_help(branch_title, children):
    parts = []
    for k, val in children.items():
        lbl = val.label if isinstance(val, JumpTarget) else val[0]
        parts.append(f"{k}: {lbl}")
    joined = "; ".join(parts)
    if branch_title:
        return tr("router.subcommands_with_branch", branch=branch_title, items=joined)
    return tr("router.commands_only", items=joined)


class CasioCommandRouter:
    def __init__(self):
        self.mode = None
        self.path = []

    @property
    def active(self):
        return self.mode is not None

    def reset(self):
        self.mode = None
        self.path = []

    def start_menu(self):
        self.mode = "menu"
        self.path = []
        return RouterStep("menu_root", tr("layer.activated"))

    def start_sto(self):
        self.mode = "sto"
        self.path = []
        return RouterStep("sto_wait", tr("router.sto_start"))

    def cancel(self):
        self.reset()
        return RouterStep("cancelled", tr("layer.exited"))

    def _current_node(self):
        node = get_menu_tree()
        title = tr("router.menu_title")
        for k in self.path:
            entry = node[k]
            title, node = entry
        return title, node

    def help_message(self, extra_root_hint=""):
        if not self.active:
            return ""
        if self.mode == "sto":
            return tr("router.sto_help")
        title, node = self._current_node()
        base = _format_children_help(title if self.path else tr("router.catalog_title"), node)
        if not self.path and extra_root_hint:
            return f"{base} {extra_root_hint}"
        return base

    def backspace(self):
        if not self.active:
            return RouterStep("idle", "")
        if self.mode == "sto" or not self.path:
            self.reset()
            return RouterStep("cancelled", tr("layer.exited"))
        self.path.pop()
        if not self.path:
            return RouterStep("menu_root", tr("layer.activated"))
        title, _ = self._current_node()
        return RouterStep("branch", f"{title}.")

    def feed_key(self, raw_char):
        if not self.active:
            return RouterStep("idle", "")
        ch = (raw_char or "").strip().upper()
        if ch == "-":
            return RouterStep("noop", "")

        if self.mode == "sto":
            if ch in STO_REGISTERS or ch == "M":
                self.reset()
                return RouterStep("sto_commit", tr("router.sto_commit", reg=ch), register=ch)
            self.reset()
            return RouterStep("invalid", tr("router.sto_invalid"))

        _, node = self._current_node()
        if ch not in node:
            self.reset()
            return RouterStep("invalid", tr("layer.invalid_key"))

        entry = node[ch]
        if isinstance(entry, JumpTarget):
            self.reset()
            return RouterStep("leaf", tr("router.open_leaf", label=entry.label), target=entry)

        branch_title, _ = entry
        self.path.append(ch)
        return RouterStep("branch", f"{branch_title}.")
