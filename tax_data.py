"""2025 tax year data. Sources: CRA indexation factors for 2025, provincial budgets.

Federal first-bracket rate shown as 14.5%: the legislated mid-2025 rate cut
(15% Jan-Jun, 14% Jul-Dec) averages to 14.5% for the full tax year.
TODO: roll to 2026 once CRA posts the indexation factors (usually late Nov).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import inf

TAX_YEAR = 2025


@dataclass(frozen=True)
class Bracket:
    up_to: float
    rate: float


@dataclass(frozen=True)
class SurtaxTier:
    over: float
    rate: float


@dataclass(frozen=True)
class Province:
    name: str
    bpa: float
    brackets: tuple[Bracket, ...]
    surtax: tuple[SurtaxTier, ...] = field(default_factory=tuple)
    health_premium: bool = False
    abatement: float = 0.0


def _brackets(*pairs: tuple[float, float]) -> tuple[Bracket, ...]:
    return tuple(Bracket(up_to, rate) for up_to, rate in pairs)


@dataclass(frozen=True)
class Federal:
    brackets: tuple[Bracket, ...]
    # Basic personal amount: $16,129, reduced to $14,538 as net
    # income rises from $177,882 to $253,414.
    bpa_max: float
    bpa_min: float
    bpa_phase_start: float
    bpa_phase_end: float
    credit_rate: float


FEDERAL = Federal(
    brackets=_brackets(
        (57375, 0.145), (114750, 0.205), (177882, 0.26), (253414, 0.29), (inf, 0.33),
    ),
    bpa_max=16129,
    bpa_min=14538,
    bpa_phase_start=177882,
    bpa_phase_end=253414,
    credit_rate=0.145,
)

PROVINCES: dict[str, Province] = {
    "AB": Province("Alberta", 22323, _brackets(
        (60000, 0.08), (151234, 0.10), (181481, 0.12), (241974, 0.13),
        (362961, 0.14), (inf, 0.15))),
    "BC": Province("British Columbia", 12932, _brackets(
        (49279, 0.0506), (98560, 0.077), (113158, 0.105), (137407, 0.1229),
        (186306, 0.147), (259829, 0.168), (inf, 0.205))),
    "MB": Province("Manitoba", 15780, _brackets(
        (47564, 0.108), (101200, 0.1275), (inf, 0.174))),
    "NB": Province("New Brunswick", 13396, _brackets(
        (51306, 0.094), (102614, 0.14), (190060, 0.16), (inf, 0.195))),
    "NL": Province("Newfoundland and Labrador", 11067, _brackets(
        (44192, 0.087), (88382, 0.145), (157792, 0.158), (220910, 0.178),
        (282214, 0.198), (564429, 0.208), (1128858, 0.213), (inf, 0.218))),
    "NS": Province("Nova Scotia", 11744, _brackets(
        (30507, 0.0879), (61015, 0.1495), (95883, 0.1667), (154650, 0.175),
        (inf, 0.21))),
    "NT": Province("Northwest Territories", 17842, _brackets(
        (51964, 0.059), (103930, 0.086), (168967, 0.122), (inf, 0.1405))),
    "NU": Province("Nunavut", 19274, _brackets(
        (54707, 0.04), (109413, 0.07), (177881, 0.09), (inf, 0.115))),
    "ON": Province(
        "Ontario", 12747,
        _brackets((52886, 0.0505), (105775, 0.0915), (150000, 0.1116),
                  (220000, 0.1216), (inf, 0.1316)),
        surtax=(SurtaxTier(5710, 0.20), SurtaxTier(7307, 0.36)),
        health_premium=True,
    ),
    "PE": Province("Prince Edward Island", 14250, _brackets(
        (33328, 0.095), (64656, 0.1347), (105000, 0.166), (140000, 0.1762),
        (inf, 0.19))),
    "QC": Province(
        "Quebec", 18571,
        _brackets((53255, 0.14), (106495, 0.19), (129590, 0.24), (inf, 0.2575)),
        abatement=0.165,
    ),
    "SK": Province("Saskatchewan", 18991, _brackets(
        (53463, 0.105), (152750, 0.125), (inf, 0.145))),
    "YT": Province("Yukon", 16129, _brackets(
        (57375, 0.064), (114750, 0.09), (177882, 0.109), (500000, 0.128),
        (inf, 0.15))),
}


@dataclass(frozen=True)
class Payroll:
    cpp_ympe: float = 71300
    cpp_exemption: float = 3500
    cpp_rate: float = 0.0595
    cpp_qc_rate: float = 0.064
    cpp2_yampe: float = 81200
    cpp2_rate: float = 0.04
    ei_max_insurable: float = 65700
    ei_rate: float = 0.0164
    ei_qc_rate: float = 0.0131


PAYROLL = Payroll()
