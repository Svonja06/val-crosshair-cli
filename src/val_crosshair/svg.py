"""Pure-stdlib SVG preview of a resolved Valorant crosshair."""

from __future__ import annotations

from xml.sax.saxutils import escape

from val_crosshair.models import CrosshairProfile, ReticleSettings

BACKGROUNDS = {
    "dark": "#0f1923",
    "light": "#ece8e1",
    "grid": "#0f1923",
}


def _rgba(rgb: tuple[int, int, int, int], opacity: float) -> str:
    r, g, b, a = rgb
    alpha = max(0.0, min(1.0, (a / 255.0) * opacity))
    return f"rgba({r},{g},{b},{alpha:.3f})"


def _rect(x: float, y: float, w: float, h: float, fill: str) -> str:
    if w <= 0 or h <= 0:
        return ""
    return (
        f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
        f'fill="{escape(fill)}" />'
    )


def _draw_reticle_svg(reticle: ReticleSettings, cx: float, cy: float, scale: float) -> list[str]:
    parts: list[str] = []
    color = reticle.resolved_rgba()
    outline_color = _rgba((0, 0, 0, 255), reticle.outline_opacity)

    def add_arm(
        dx: int, dy: int, offset: float, length: float, thickness: float, opacity: float
    ) -> None:
        if length <= 0 or thickness <= 0:
            return
        arm_fill = _rgba(color, opacity)
        length_px = length * scale
        thick_px = thickness * scale
        offset_px = offset * scale
        outline = reticle.outline_thickness * scale if reticle.outlines else 0.0
        if dx != 0:
            x = cx + (offset_px if dx > 0 else -offset_px - length_px)
            y = cy - thick_px / 2
            if outline:
                parts.append(
                    _rect(
                        x - outline,
                        y - outline,
                        length_px + 2 * outline,
                        thick_px + 2 * outline,
                        outline_color,
                    )
                )
            parts.append(_rect(x, y, length_px, thick_px, arm_fill))
        else:
            x = cx - thick_px / 2
            y = cy + (offset_px if dy > 0 else -offset_px - length_px)
            if outline:
                parts.append(
                    _rect(
                        x - outline,
                        y - outline,
                        thick_px + 2 * outline,
                        length_px + 2 * outline,
                        outline_color,
                    )
                )
            parts.append(_rect(x, y, thick_px, length_px, arm_fill))

    if reticle.outer.show:
        vlen = (
            reticle.outer.vertical_length
            if reticle.outer.independent_lengths
            else reticle.outer.length
        )
        add_arm(
            -1,
            0,
            reticle.outer.offset,
            reticle.outer.length,
            reticle.outer.thickness,
            reticle.outer.opacity,
        )
        add_arm(
            1,
            0,
            reticle.outer.offset,
            reticle.outer.length,
            reticle.outer.thickness,
            reticle.outer.opacity,
        )
        add_arm(0, -1, reticle.outer.offset, vlen, reticle.outer.thickness, reticle.outer.opacity)
        add_arm(0, 1, reticle.outer.offset, vlen, reticle.outer.thickness, reticle.outer.opacity)

    if reticle.inner.show:
        vlen = (
            reticle.inner.vertical_length
            if reticle.inner.independent_lengths
            else reticle.inner.length
        )
        add_arm(
            -1,
            0,
            reticle.inner.offset,
            reticle.inner.length,
            reticle.inner.thickness,
            reticle.inner.opacity,
        )
        add_arm(
            1,
            0,
            reticle.inner.offset,
            reticle.inner.length,
            reticle.inner.thickness,
            reticle.inner.opacity,
        )
        add_arm(0, -1, reticle.inner.offset, vlen, reticle.inner.thickness, reticle.inner.opacity)
        add_arm(0, 1, reticle.inner.offset, vlen, reticle.inner.thickness, reticle.inner.opacity)

    if reticle.center_dot:
        size = reticle.center_dot_thickness * scale
        outline = reticle.outline_thickness * scale if reticle.outlines else 0.0
        x = cx - size / 2
        y = cy - size / 2
        if outline:
            parts.append(
                _rect(
                    x - outline,
                    y - outline,
                    size + 2 * outline,
                    size + 2 * outline,
                    outline_color,
                )
            )
        parts.append(_rect(x, y, size, size, _rgba(color, reticle.center_dot_opacity)))

    return [part for part in parts if part]


def render_svg(
    profile: CrosshairProfile,
    *,
    background: str = "dark",
    size: int = 256,
    section: str = "primary",
) -> str:
    if background not in BACKGROUNDS:
        raise ValueError(f"unknown background '{background}' (expected dark, light, or grid)")

    bg = BACKGROUNDS[background]
    cx = cy = size / 2
    scale = size / 64
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 {size} {size}" role="img" aria-label="Valorant crosshair preview">',
        f'<rect width="{size}" height="{size}" fill="{bg}" />',
    ]
    if background == "grid":
        step = size / 16
        grid_color = "#1f2c38"
        for i in range(17):
            pos = i * step
            parts.append(
                f'<line x1="{pos:.2f}" y1="0" x2="{pos:.2f}" y2="{size}" '
                f'stroke="{grid_color}" stroke-width="1" />'
            )
            parts.append(
                f'<line x1="0" y1="{pos:.2f}" x2="{size}" y2="{pos:.2f}" '
                f'stroke="{grid_color}" stroke-width="1" />'
            )

    if section == "sniper":
        sniper = profile.sniper
        if sniper.center_dot:
            dot = sniper.thickness * scale
            color = _rgba(sniper.resolved_rgba(), sniper.opacity)
            parts.append(_rect(cx - dot / 2, cy - dot / 2, dot, dot, color))
    else:
        reticle = profile.resolved_ads() if section == "ads" else profile.primary
        parts.extend(_draw_reticle_svg(reticle, cx, cy, scale))

    parts.append("</svg>")
    return "\n".join(parts) + "\n"
