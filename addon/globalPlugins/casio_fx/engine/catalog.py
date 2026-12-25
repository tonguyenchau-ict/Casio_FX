# Copyright (C) 2026 To Nguyen Chau from NDC Team
# This file is covered by the GNU General Public License v2.0 or later.
# See the file COPYING.txt for more details.
"""Menu metadata and canonical school-math specifications; verified against the calculation registry."""

from collections.abc import Mapping
from ..i18n import SUPPORTED_CODES, get_language, tr_lang

MODE_KEYS = (
    "latex.mode_eval",
    "latex.mode_simplify",
    "latex.mode_solve_real",
)


def get_modes(lang=None):
    target_lang = lang or get_language()
    return tuple(tr_lang(target_lang, k) for k in MODE_KEYS)


MODES = (
    "Tính giá trị",
    "Rút gọn",
    "Giải phương trình theo x (số thực)",
)

SCHOOL_GROUP_KEYS = {
    "arith": "catalog.group.arith",
    "algebra": "catalog.group.algebra",
    "geom": "catalog.group.geom",
    "prob": "catalog.group.prob",
    "calc": "catalog.group.calc",
}

UNIT_CODES = (
    "mm",
    "mm2",
    "mm3",
    "cm",
    "cm2",
    "cm3",
    "dm",
    "dm2",
    "dm3",
    "m",
    "m2",
    "m3",
    "km",
    "km2",
    "km3",
    "mg",
    "g",
    "kg",
    "ton",
    "s",
    "min",
    "h",
    "day",
    "ml",
    "l",
    "ha",
)

_UNIT_LABEL_KEYS = {
    "ton": "catalog.unit.ton",
    "s": "catalog.unit.s",
    "min": "catalog.unit.min",
    "h": "catalog.unit.h",
    "day": "catalog.unit.day",
}

_UNIT_CHOICES_SPEC = tuple((u, _UNIT_LABEL_KEYS.get(u)) for u in UNIT_CODES)


def get_unit_label(unit_code, lang=None):
    key = _UNIT_LABEL_KEYS.get(unit_code)
    if not key:
        return unit_code
    return tr_lang(lang or get_language(), key)


def resolve_unit_code(raw_unit):
    raw = str(raw_unit or "").strip()
    if raw in UNIT_CODES:
        return raw
    low = raw.lower()
    extra_aliases = {
        "tấn": "ton",
        "tons": "ton",
        "tonne": "ton",
        "giây": "s",
        "sec": "s",
        "second": "s",
        "seconds": "s",
        "phút": "min",
        "minute": "min",
        "minutes": "min",
        "giờ": "h",
        "hr": "h",
        "hour": "h",
        "hours": "h",
        "ngày": "day",
        "days": "day",
    }
    if low in extra_aliases:
        return extra_aliases[low]
    for code, key in _UNIT_LABEL_KEYS.items():
        for lang in SUPPORTED_CODES:
            if raw == tr_lang(lang, key):
                return code
    return None


SCHOOL_SPECS = {
    "division": (
        "arith",
        "catalog.task.division.title",
        ("catalog.task.division.f0", "catalog.task.division.f1"),
    ),
    "fraction": (
        "arith",
        "catalog.task.fraction.title",
        ("catalog.task.fraction.f0", "catalog.task.fraction.f1"),
    ),
    "gcd_lcm": (
        "arith",
        "catalog.task.gcd_lcm.title",
        ("catalog.task.gcd_lcm.f0", "catalog.task.gcd_lcm.f1"),
    ),
    "common": (
        "arith",
        "catalog.task.common.title",
        ("catalog.task.common.f0", "catalog.task.common.f1"),
    ),
    "percent": (
        "arith",
        "catalog.task.percent.title",
        (
            "catalog.task.percent.f0",
            "catalog.task.percent.f1",
            (
                "catalog.task.percent.f2",
                (
                    ("pct_of", "catalog.task.percent.c_of"),
                    ("pct_ratio", "catalog.task.percent.c_ratio"),
                ),
            ),
        ),
    ),
    "units": (
        "arith",
        "catalog.task.units.title",
        (
            "catalog.task.units.f0",
            ("catalog.task.units.f1", _UNIT_CHOICES_SPEC),
            ("catalog.task.units.f2", _UNIT_CHOICES_SPEC),
        ),
    ),
    "polynomial": (
        "algebra",
        "catalog.task.polynomial.title",
        (
            "catalog.task.polynomial.f0",
            (
                "catalog.task.polynomial.f1",
                (
                    ("expand", "catalog.task.polynomial.c_expand"),
                    ("factor", "catalog.task.polynomial.c_factor"),
                ),
            ),
        ),
    ),
    "rational": (
        "algebra",
        "catalog.task.rational.title",
        ("catalog.task.rational.f0", "catalog.task.rational.f1"),
    ),
    "sequence": (
        "algebra",
        "catalog.task.sequence.title",
        (
            "catalog.task.sequence.f0",
            "catalog.task.sequence.f1",
            "catalog.task.sequence.f2",
            (
                "catalog.task.sequence.f3",
                (
                    ("arith", "catalog.task.sequence.c_arith"),
                    ("geom", "catalog.task.sequence.c_geom"),
                ),
            ),
        ),
    ),
    "interest": (
        "algebra",
        "catalog.task.interest.title",
        (
            "catalog.task.interest.f0",
            "catalog.task.interest.f1",
            "catalog.task.interest.f2",
        ),
    ),
    "triangle": (
        "geom",
        "catalog.task.triangle.title",
        ("catalog.task.triangle.f0", "catalog.task.triangle.f1"),
    ),
    "box": (
        "geom",
        "catalog.task.box.title",
        (
            "catalog.task.box.f0",
            "catalog.task.box.f1",
            "catalog.task.box.f2",
        ),
    ),
    "midpoint": (
        "geom",
        "catalog.task.midpoint.title",
        ("catalog.task.midpoint.f0", "catalog.task.midpoint.f1"),
    ),
    "probability": (
        "prob",
        "catalog.task.probability.title",
        ("catalog.task.probability.f0", "catalog.task.probability.f1"),
    ),
    "bayes": (
        "prob",
        "catalog.task.bayes.title",
        (
            "catalog.task.bayes.f0",
            "catalog.task.bayes.f1",
            "catalog.task.bayes.f2",
        ),
    ),
    "statistics": (
        "prob",
        "catalog.task.statistics.title",
        ("catalog.task.statistics.f0",),
    ),
    "frequency": (
        "prob",
        "catalog.task.frequency.title",
        ("catalog.task.frequency.f0", "catalog.task.frequency.f1"),
    ),
    "calculus": (
        "calc",
        "catalog.task.calculus.title",
        (
            "catalog.task.calculus.f0",
            (
                "catalog.task.calculus.f1",
                (
                    ("diff", "catalog.task.calculus.c_diff"),
                    ("int", "catalog.task.calculus.c_int"),
                ),
            ),
        ),
    ),
    "limits": (
        "calc",
        "catalog.task.limits.title",
        (
            "catalog.task.limits.f0",
            "catalog.task.limits.f1",
            (
                "catalog.task.limits.f2",
                (
                    ("two_sided", "catalog.task.limits.c_two"),
                    ("left", "catalog.task.limits.c_left"),
                    ("right", "catalog.task.limits.c_right"),
                ),
            ),
        ),
    ),
    "variation": (
        "calc",
        "catalog.task.variation.title",
        ("catalog.task.variation.f0",),
    ),
    "grouped": (
        "prob",
        "catalog.task.grouped.title",
        ("catalog.task.grouped.f0", "catalog.task.grouped.f1"),
    ),
    "line": (
        "geom",
        "catalog.task.line.title",
        ("catalog.task.line.f0", "catalog.task.line.f1"),
    ),
    "plane": (
        "geom",
        "catalog.task.plane.title",
        ("catalog.task.plane.f0", "catalog.task.plane.f1"),
    ),
    "sphere": (
        "geom",
        "catalog.task.sphere.title",
        ("catalog.task.sphere.f0", "catalog.task.sphere.f1"),
    ),
    "exponential": (
        "algebra",
        "catalog.task.exponential.title",
        (
            "catalog.task.exponential.f0",
            "catalog.task.exponential.f1",
            (
                "catalog.task.exponential.f2",
                (
                    ("exp_eq", "catalog.task.exponential.c_exp"),
                    ("log_eq", "catalog.task.exponential.c_log"),
                ),
            ),
        ),
    ),
    "asymptotes": (
        "calc",
        "catalog.task.asymptotes.title",
        ("catalog.task.asymptotes.f0", "catalog.task.asymptotes.f1"),
    ),
}


def get_school_entry(key, lang=None):
    target_lang = lang or get_language()
    group_code, title_key, field_specs = SCHOOL_SPECS[key]
    group_label = tr_lang(target_lang, SCHOOL_GROUP_KEYS[group_code])
    title_label = tr_lang(target_lang, title_key)
    rendered_fields = []
    for spec in field_specs:
        if isinstance(spec, str):
            rendered_fields.append(tr_lang(target_lang, spec))
        else:
            f_label_key, choice_specs = spec
            f_label = tr_lang(target_lang, f_label_key)
            choices = tuple(
                tr_lang(target_lang, c_key) if c_key else c_code
                for c_code, c_key in choice_specs
            )
            rendered_fields.append((f_label, choices))
    return (group_label, title_label, tuple(rendered_fields))


def get_school_choice_codes(key, field_index):
    _, _, field_specs = SCHOOL_SPECS[key]
    spec = field_specs[field_index]
    if isinstance(spec, str):
        return ()
    return tuple(c_code for c_code, _ in spec[1])


def resolve_school_choice(key, field_index, raw_value):
    if key == "units":
        return resolve_unit_code(raw_value)
    raw = str(raw_value or "").strip()
    _, _, field_specs = SCHOOL_SPECS[key]
    spec = field_specs[field_index]
    if isinstance(spec, str):
        return raw
    for c_code, c_key in spec[1]:
        if raw == c_code:
            return c_code
        if c_key:
            for lang in SUPPORTED_CODES:
                if raw == tr_lang(lang, c_key):
                    return c_code
    return None


class _LocalizedSchoolCatalog(Mapping):
    def __getitem__(self, key):
        return get_school_entry(key)

    def __iter__(self):
        return iter(SCHOOL_SPECS)

    def __len__(self):
        return len(SCHOOL_SPECS)

    def __contains__(self, key):
        return key in SCHOOL_SPECS


SCHOOL = _LocalizedSchoolCatalog()
