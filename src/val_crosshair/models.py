"""Data model for resolved Valorant crosshair profile settings."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


COLOR_PRESETS: dict[int, str] = {
    0: "FFFFFF",
    1: "00FF00",
    2: "7FFF00",
    3: "DFFF00",
    4: "FFFF00",
    5: "00FFFF",
    6: "FF00FF",
    7: "FF0000",
}

COLOR_NAMES: dict[int, str] = {
    0: "white",
    1: "green",
    2: "yellow green",
    3: "green yellow",
    4: "yellow",
    5: "cyan",
    6: "pink",
    7: "red",
    8: "custom",
}


@dataclass
class LineSettings:
    """Inner (`0*`) or outer (`1*`) line group."""

    show: bool
    length: float
    vertical_length: float
    independent_lengths: bool
    thickness: float
    offset: float
    opacity: float
    movement_error: bool
    firing_error: bool
    movement_error_multiplier: float
    firing_error_multiplier: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def inner_defaults() -> LineSettings:
    return LineSettings(
        show=True,
        length=6,
        vertical_length=6,
        independent_lengths=False,
        thickness=2,
        offset=3,
        opacity=0.8,
        movement_error=False,
        firing_error=True,
        movement_error_multiplier=1.0,
        firing_error_multiplier=1.0,
    )


def outer_defaults() -> LineSettings:
    return LineSettings(
        show=True,
        length=2,
        vertical_length=2,
        independent_lengths=False,
        thickness=2,
        offset=10,
        opacity=0.35,
        movement_error=True,
        firing_error=True,
        movement_error_multiplier=1.0,
        firing_error_multiplier=1.0,
    )


@dataclass
class ReticleSettings:
    """Primary (`P`) or ADS (`A`) reticle."""

    color: int = 0
    custom_color: str = "FFFFFFFF"
    outlines: bool = True
    outline_opacity: float = 0.5
    outline_thickness: float = 1
    center_dot: bool = False
    center_dot_opacity: float = 1.0
    center_dot_thickness: float = 2
    fade: bool = True
    override_firing_error_offset: bool = False
    show_spectator_crosshair: bool = True
    inner: LineSettings = field(default_factory=inner_defaults)
    outer: LineSettings = field(default_factory=outer_defaults)

    def resolved_hex(self) -> str:
        if self.color == 8:
            return self.custom_color[:6]
        return COLOR_PRESETS.get(self.color, "FFFFFF")

    def resolved_rgba(self) -> tuple[int, int, int, int]:
        hex_color = self.custom_color if self.color == 8 else self.resolved_hex() + "FF"
        if len(hex_color) == 6:
            hex_color += "FF"
        return (
            int(hex_color[0:2], 16),
            int(hex_color[2:4], 16),
            int(hex_color[4:6], 16),
            int(hex_color[6:8], 16),
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["color_name"] = COLOR_NAMES.get(self.color, "unknown")
        data["resolved_hex"] = self.resolved_hex()
        return data


@dataclass
class SniperSettings:
    """Sniper scope (`S`) center dot."""

    color: int = 7
    custom_color: str = "FF0000FF"
    center_dot: bool = True
    opacity: float = 0.75
    thickness: float = 1

    def resolved_hex(self) -> str:
        if self.color == 8:
            return self.custom_color[:6]
        return COLOR_PRESETS.get(self.color, "FF0000")

    def resolved_rgba(self) -> tuple[int, int, int, int]:
        hex_color = self.custom_color if self.color == 8 else self.resolved_hex() + "FF"
        if len(hex_color) == 6:
            hex_color += "FF"
        return (
            int(hex_color[0:2], 16),
            int(hex_color[2:4], 16),
            int(hex_color[4:6], 16),
            int(hex_color[6:8], 16),
        )

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["color_name"] = COLOR_NAMES.get(self.color, "unknown")
        data["resolved_hex"] = self.resolved_hex()
        return data


@dataclass
class CrosshairProfile:
    """Fully resolved crosshair profile."""

    version: int = 0
    advanced_options: bool = False
    override_all_primary: bool = False
    use_primary_for_ads: bool = True
    primary: ReticleSettings = field(default_factory=ReticleSettings)
    ads: ReticleSettings = field(default_factory=ReticleSettings)
    sniper: SniperSettings = field(default_factory=SniperSettings)
    raw_code: str = ""

    def resolved_ads(self) -> ReticleSettings:
        if self.use_primary_for_ads:
            return self.primary
        return self.ads

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "general": {
                "advanced_options": self.advanced_options,
                "override_all_primary": self.override_all_primary,
                "use_primary_for_ads": self.use_primary_for_ads,
            },
            "primary": self.primary.to_dict(),
            "ads": self.resolved_ads().to_dict(),
            "sniper": self.sniper.to_dict(),
        }
