"""ANSI/Unicode and ASCII terminal previews of a resolved crosshair."""

from __future__ import annotations

from val_crosshair.models import CrosshairProfile, ReticleSettings

RESET = "\033[0m"
ANSI_COLORS = {
    "black": "\033[30m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
    "bright_black": "\033[90m",
    "bright_red": "\033[91m",
    "bright_green": "\033[92m",
    "bright_yellow": "\033[93m",
    "bright_blue": "\033[94m",
    "bright_magenta": "\033[95m",
    "bright_cyan": "\033[96m",
    "bright_white": "\033[97m",
}


def _nearest_ansi(rgb: tuple[int, int, int]) -> str:
    r, g, b = rgb
    palette = {
        "black": (0, 0, 0),
        "red": (205, 0, 0),
        "green": (0, 205, 0),
        "yellow": (205, 205, 0),
        "blue": (0, 0, 238),
        "magenta": (205, 0, 205),
        "cyan": (0, 205, 205),
        "white": (229, 229, 229),
        "bright_black": (127, 127, 127),
        "bright_red": (255, 0, 0),
        "bright_green": (0, 255, 0),
        "bright_yellow": (255, 255, 0),
        "bright_blue": (92, 92, 255),
        "bright_magenta": (255, 0, 255),
        "bright_cyan": (0, 255, 255),
        "bright_white": (255, 255, 255),
    }
    best_name = "white"
    best_dist = float("inf")
    for name, (pr, pg, pb) in palette.items():
        dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return ANSI_COLORS[best_name]


def _opacity_glyph(opacity: float, unicode: bool) -> str:
    if unicode:
        if opacity >= 0.85:
            return "█"
        if opacity >= 0.55:
            return "▓"
        if opacity >= 0.3:
            return "▒"
        return "░"
    if opacity >= 0.85:
        return "#"
    if opacity >= 0.55:
        return "+"
    if opacity >= 0.3:
        return "*"
    return "."


def _blank_canvas(size: int) -> list[list[str]]:
    return [[" " for _ in range(size)] for _ in range(size)]


def _paint(canvas: list[list[str]], x: int, y: int, glyph: str) -> None:
    size = len(canvas)
    if 0 <= x < size and 0 <= y < size:
        canvas[y][x] = glyph


def _draw_rect(
    canvas: list[list[str]],
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    glyph: str,
) -> None:
    left, right = sorted((x0, x1))
    top, bottom = sorted((y0, y1))
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            _paint(canvas, x, y, glyph)


def _draw_reticle(reticle: ReticleSettings, *, unicode: bool) -> list[list[str]]:
    size = 31
    canvas = _blank_canvas(size)
    cx = cy = size // 2
    outline_glyph = "░" if unicode else "."
    line_glyph = _opacity_glyph(reticle.inner.opacity, unicode)
    outer_glyph = _opacity_glyph(reticle.outer.opacity, unicode)
    dot_glyph = _opacity_glyph(reticle.center_dot_opacity, unicode)
    outline = max(1, int(round(reticle.outline_thickness))) if reticle.outlines else 0

    def draw_arm(
        dx: int,
        dy: int,
        offset: float,
        length: float,
        thickness: float,
        glyph: str,
    ) -> None:
        if length <= 0:
            return
        half_t = max(0, int(round(thickness)) // 2)
        start = int(round(offset))
        end = start + max(1, int(round(length))) - 1
        for dist in range(start, end + 1):
            x = cx + dx * dist
            y = cy + dy * dist
            if dx != 0:
                _draw_rect(
                    canvas,
                    x,
                    y - half_t - outline,
                    x,
                    y + half_t + outline,
                    outline_glyph if outline else glyph,
                )
                _draw_rect(canvas, x, y - half_t, x, y + half_t, glyph)
            else:
                _draw_rect(
                    canvas,
                    x - half_t - outline,
                    y,
                    x + half_t + outline,
                    y,
                    outline_glyph if outline else glyph,
                )
                _draw_rect(canvas, x - half_t, y, x + half_t, y, glyph)

    if reticle.outer.show:
        vlen = (
            reticle.outer.vertical_length
            if reticle.outer.independent_lengths
            else reticle.outer.length
        )
        draw_arm(
            -1, 0, reticle.outer.offset, reticle.outer.length, reticle.outer.thickness, outer_glyph
        )
        draw_arm(
            1, 0, reticle.outer.offset, reticle.outer.length, reticle.outer.thickness, outer_glyph
        )
        draw_arm(0, -1, reticle.outer.offset, vlen, reticle.outer.thickness, outer_glyph)
        draw_arm(0, 1, reticle.outer.offset, vlen, reticle.outer.thickness, outer_glyph)

    if reticle.inner.show:
        vlen = (
            reticle.inner.vertical_length
            if reticle.inner.independent_lengths
            else reticle.inner.length
        )
        draw_arm(
            -1, 0, reticle.inner.offset, reticle.inner.length, reticle.inner.thickness, line_glyph
        )
        draw_arm(
            1, 0, reticle.inner.offset, reticle.inner.length, reticle.inner.thickness, line_glyph
        )
        draw_arm(0, -1, reticle.inner.offset, vlen, reticle.inner.thickness, line_glyph)
        draw_arm(0, 1, reticle.inner.offset, vlen, reticle.inner.thickness, line_glyph)

    if reticle.center_dot:
        radius = max(0, int(round(reticle.center_dot_thickness)) // 2)
        if outline:
            _draw_rect(
                canvas,
                cx - radius - outline,
                cy - radius - outline,
                cx + radius + outline,
                cy + radius + outline,
                outline_glyph,
            )
        _draw_rect(canvas, cx - radius, cy - radius, cx + radius, cy + radius, dot_glyph)

    return canvas


def render_terminal(
    profile: CrosshairProfile, *, color: bool = True, section: str = "primary"
) -> str:
    if section == "sniper":
        return _render_sniper(profile, color=color)
    reticle = profile.resolved_ads() if section == "ads" else profile.primary
    unicode = color
    canvas = _draw_reticle(reticle, unicode=unicode)
    lines = ["".join(row).rstrip() for row in canvas]
    art = "\n".join(line if line else "" for line in lines)
    if not color:
        return art
    r, g, b, _a = reticle.resolved_rgba()
    tint = _nearest_ansi((r, g, b))
    colored_lines = []
    for line in lines:
        if line.strip():
            colored_lines.append(f"{tint}{line}{RESET}")
        else:
            colored_lines.append("")
    return "\n".join(colored_lines)


def _render_sniper(profile: CrosshairProfile, *, color: bool) -> str:
    sniper = profile.sniper
    size = 11
    canvas = _blank_canvas(size)
    cx = cy = size // 2
    if sniper.center_dot:
        radius = max(0, int(round(sniper.thickness)) // 2)
        glyph = _opacity_glyph(sniper.opacity, unicode=color)
        _draw_rect(canvas, cx - radius, cy - radius, cx + radius, cy + radius, glyph)
    lines = ["".join(row).rstrip() for row in canvas]
    art = "\n".join(lines)
    if not color:
        return art
    r, g, b, _a = sniper.resolved_rgba()
    tint = _nearest_ansi((r, g, b))
    return "\n".join(f"{tint}{line}{RESET}" if line.strip() else "" for line in lines)
