"""Machine-readable confidence: what is known, how it is known, and what is not.

Every attribute of every building carries its own claim, because they differ: a facade's position
may be corroborated while the same building's height is only inferred from a floor count.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class Level(str, Enum):
    CORROBORATED = "corroborated"    # two or more independent sources agree within uncertainty
    OBSERVED = "observed"            # one direct source: film, photograph, or 1905 survey
    INFERRED = "inferred"            # derived by rule or model from partial evidence
    HYPOTHETICAL = "hypothetical"    # plausible filler for display only
    UNKNOWN = "unknown"              # no meaningful estimate


@dataclass
class Claim:
    attribute: str
    value: float | str | None
    level: Level
    sources: list[str] = field(default_factory=list)
    sigma: float | None = None
    unit: str = "m"
    note: str = ""

    def __post_init__(self):
        self.level = Level(self.level)
        need = {Level.CORROBORATED: 2, Level.OBSERVED: 1, Level.INFERRED: 1}.get(self.level, 0)
        if len(set(self.sources)) < need:
            raise ValueError(f"{self.attribute}: '{self.level.value}' needs {need} distinct source(s)")
        if self.level is Level.UNKNOWN and self.value is not None:
            raise ValueError(f"{self.attribute}: an unknown claim cannot carry a value")

    def to_dict(self) -> dict:
        return {k: (v.value if isinstance(v, Level) else v) for k, v in asdict(self).items() if v not in (None, "")}


def combine(attribute: str, measurements: list[tuple[float, float, str]], unit: str = "m",
            z_max: float = 2.0) -> Claim:
    """Merge independent (value, sigma, source) measurements into one claim.

    Agreement within z_max combined sigmas gives a corroborated, inverse-variance mean. A conflict
    is not averaged away: the more precise value is kept as 'observed' and the conflict is noted.
    """
    if not measurements:
        return Claim(attribute, None, Level.UNKNOWN, unit=unit)
    ms = sorted(measurements, key=lambda m: m[1])
    if len({m[2] for m in ms}) < 2:
        v, s, src = ms[0]
        return Claim(attribute, round(v, 2), Level.OBSERVED, [src], round(s, 2), unit)
    (v0, s0, src0), rest = ms[0], ms[1:]
    bad = [m for m in rest if abs(m[0] - v0) > z_max * (m[1] ** 2 + s0**2) ** 0.5]
    if bad:
        note = "CONFLICT: " + "; ".join(f"{m[2]} gives {m[0]:.1f}±{m[1]:.1f}" for m in bad)
        return Claim(attribute, round(v0, 2), Level.OBSERVED, [src0], round(s0, 2), unit, note)
    w = [1 / m[1] ** 2 for m in ms]
    v = sum(wi * m[0] for wi, m in zip(w, ms)) / sum(w)
    return Claim(attribute, round(v, 2), Level.CORROBORATED, [m[2] for m in ms],
                 round(sum(w) ** -0.5, 2), unit)
