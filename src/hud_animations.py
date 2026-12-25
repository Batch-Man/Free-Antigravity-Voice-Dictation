#!/usr/bin/env python3
"""
30 Sophisticated Wispr Flow Waveform Animation Themes.
Renders 5 dynamic vertical bars with distinct mathematical wave mechanics
and multi-stop Cairo linear gradients, perfectly matching the main HUD theme.
"""

import math
import cairo

def _clamp(val, min_v, max_v):
    return max(min_v, min(max_v, val))

# 30 Waveform Definitions: (name, wave_calc_fn, color_stops)
WAVE_THEMES = [
    # 0. Wispr Flow Classic
    (
        "Wispr Flow",
        lambda i, t: 6.0 + 15.0 * abs(math.sin(t * 4.2 + i * 0.9) * math.cos(t * 1.8 + i * 0.4)),
        [(0.0, 0.05, 0.85, 1.0), (0.5, 0.55, 0.35, 0.98), (1.0, 0.95, 0.25, 0.65)]
    ),
    # 1. Hyper Surge
    (
        "Hyper Surge",
        lambda i, t: 5.0 + 16.0 * abs(math.sin(t * 6.5 + i * 1.1)),
        [(0.0, 0.10, 0.95, 0.90), (0.5, 0.20, 0.85, 0.45), (1.0, 0.15, 0.95, 0.70)]
    ),
    # 2. Solar Prominence
    (
        "Solar Prominence",
        lambda i, t: 6.0 + 14.5 * (0.5 + 0.5 * math.sin(t * 5.0 + abs(i - 2) * 1.2)),
        [(0.0, 1.0, 0.85, 0.15), (0.5, 1.0, 0.50, 0.10), (1.0, 0.95, 0.20, 0.20)]
    ),
    # 3. Bioluminescence
    (
        "Bioluminescence",
        lambda i, t: 5.5 + 15.0 * abs(math.sin(t * 3.2 + i * 0.65) * math.sin(t * 1.5)),
        [(0.0, 0.05, 0.75, 0.80), (0.6, 0.15, 0.95, 0.60), (1.0, 0.40, 0.98, 0.75)]
    ),
    # 4. Cosmic Resonance
    (
        "Cosmic Resonance",
        lambda i, t: 5.0 + 15.5 * abs(math.cos(t * 4.5 + abs(2 - i) * 1.4)),
        [(0.0, 0.65, 0.30, 0.98), (0.5, 0.90, 0.40, 0.75), (1.0, 0.98, 0.65, 0.85)]
    ),
    # 5. Cyber Equalizer
    (
        "Cyber Equalizer",
        lambda i, t: 4.5 + 16.5 * abs(math.sin(t * 7.5 + i * 1.4) ** 3),
        [(0.0, 0.30, 0.98, 0.20), (0.5, 0.15, 0.90, 0.65), (1.0, 0.10, 0.98, 0.95)]
    ),
    # 6. Laser Wave
    (
        "Laser Wave",
        lambda i, t: 5.0 + 16.0 * max(0.0, math.sin(t * 6.0 - i * 0.8)),
        [(0.0, 1.0, 0.20, 0.35), (0.5, 1.0, 0.55, 0.40), (1.0, 1.0, 0.90, 0.90)]
    ),
    # 7. Abyssal Tide
    (
        "Abyssal Tide",
        lambda i, t: 6.0 + 14.0 * (0.5 + 0.5 * math.sin(t * 2.8 + i * 0.75)),
        [(0.0, 0.10, 0.40, 0.95), (0.6, 0.15, 0.75, 0.90), (1.0, 0.30, 0.95, 0.85)]
    ),
    # 8. Plasma Glow
    (
        "Plasma Glow",
        lambda i, t: 5.5 + 15.0 * abs(math.sin(t * 5.2 + (i % 2) * 2.0 + i * 0.4)),
        [(0.0, 0.98, 0.15, 0.65), (0.5, 0.75, 0.25, 0.95), (1.0, 0.45, 0.30, 0.98)]
    ),
    # 9. Zen Rhythm
    (
        "Zen Rhythm",
        lambda i, t: 5.0 + 13.0 * (0.5 + 0.5 * math.sin(t * 2.5 + i * 0.5)),
        [(0.0, 0.40, 0.85, 0.55), (0.5, 0.65, 0.90, 0.45), (1.0, 0.95, 0.85, 0.35)]
    ),
    # 10. Tachyon Stream
    (
        "Tachyon Stream",
        lambda i, t: 5.0 + 15.5 * abs(math.sin(t * 8.0 - i * 1.2)),
        [(0.0, 0.95, 0.98, 1.0), (0.4, 0.35, 0.75, 1.0), (1.0, 0.10, 0.50, 0.95)]
    ),
    # 11. Supernova Core
    (
        "Supernova Core",
        lambda i, t: (18.0 if i == 2 else 6.0 + 10.0 * abs(math.sin(t * 5.5 + i * 0.9))),
        [(0.0, 1.0, 0.50, 0.10), (0.5, 1.0, 0.80, 0.20), (1.0, 1.0, 0.95, 0.50)]
    ),
    # 12. Vortex Ripple
    (
        "Vortex Ripple",
        lambda i, t: 5.0 + 15.0 * abs(math.sin(t * 4.8 + math.log(i + 1) * 2.2)),
        [(0.0, 0.30, 0.20, 0.95), (0.5, 0.20, 0.60, 0.98), (1.0, 0.15, 0.95, 0.90)]
    ),
    # 13. Sunset Horizon
    (
        "Sunset Horizon",
        lambda i, t: 5.5 + 14.5 * abs(math.sin(t * 3.8 + i * 0.85)),
        [(0.0, 0.85, 0.20, 0.55), (0.5, 0.98, 0.50, 0.25), (1.0, 1.0, 0.85, 0.30)]
    ),
    # 14. Echo Pulse
    (
        "Echo Pulse",
        lambda i, t: 5.0 + 15.0 * abs(math.sin(t * 5.0 + i * 0.8) * math.cos(t * 2.5 - i * 0.8)),
        [(0.0, 0.60, 0.45, 0.98), (0.5, 0.40, 0.70, 0.98), (1.0, 0.50, 0.90, 0.95)]
    ),
    # 15. Seismic Surge
    (
        "Seismic Surge",
        lambda i, t: 4.5 + 16.5 * (abs(math.sin(t * 6.0 + i * 1.3)) ** 2),
        [(0.0, 0.95, 0.15, 0.15), (0.5, 0.98, 0.50, 0.15), (1.0, 1.0, 0.75, 0.25)]
    ),
    # 16. Glacial Prism
    (
        "Glacial Prism",
        lambda i, t: 5.5 + 14.0 * abs(math.sin(t * 5.8 + i * 1.5) * math.cos(t * 3.0)),
        [(0.0, 0.75, 0.95, 1.0), (0.5, 0.45, 0.80, 0.98), (1.0, 0.20, 0.50, 0.90)]
    ),
    # 17. Spectral Rainbow
    (
        "Spectral Rainbow",
        lambda i, t: 5.0 + 15.0 * abs(math.sin(t * 4.5 + i * 0.9)),
        [(0.0, 0.95, 0.25, 0.35), (0.33, 0.30, 0.90, 0.40), (0.66, 0.20, 0.65, 1.0), (1.0, 0.85, 0.30, 0.95)]
    ),
    # 18. Magnetic Flux
    (
        "Magnetic Flux",
        lambda i, t: 5.5 + 14.5 * abs(math.sin(t * 5.0 + (1 if i % 2 == 0 else -1) * 1.5)),
        [(0.0, 0.75, 0.20, 0.95), (0.5, 0.30, 0.70, 0.95), (1.0, 0.25, 0.95, 0.65)]
    ),
    # 19. Nebula Drift
    (
        "Nebula Drift",
        lambda i, t: 6.0 + 14.0 * (0.5 + 0.5 * math.sin(t * 2.2 + i * 0.7)),
        [(0.0, 0.45, 0.15, 0.85), (0.5, 0.65, 0.25, 0.90), (1.0, 0.20, 0.80, 0.95)]
    ),
    # 20. Velocity Peak
    (
        "Velocity Peak",
        lambda i, t: 5.0 + (3.0 + i * 2.6) * abs(math.sin(t * 5.5 + i * 0.6)),
        [(0.0, 0.20, 0.92, 0.55), (0.5, 0.90, 0.85, 0.20), (1.0, 1.0, 0.45, 0.20)]
    ),
    # 21. Starlight Cascade
    (
        "Starlight Cascade",
        lambda i, t: 5.0 + 15.0 * abs(math.sin(t * (3.5 + i * 0.7) + i * 1.2)),
        [(0.0, 1.0, 1.0, 1.0), (0.4, 0.55, 0.80, 1.0), (1.0, 0.25, 0.45, 0.90)]
    ),
    # 22. Firefly Swarm
    (
        "Firefly Swarm",
        lambda i, t: 5.5 + 14.0 * abs(math.sin(t * 4.0 + i * 1.7) * math.cos(t * 7.0 + i)),
        [(0.0, 1.0, 0.75, 0.20), (0.6, 0.80, 0.92, 0.25), (1.0, 0.45, 0.95, 0.50)]
    ),
    # 23. Ocean Breaker
    (
        "Ocean Breaker",
        lambda i, t: 5.0 + 15.5 * max(0.0, math.sin(t * 4.2 - i * 0.75) * 1.3),
        [(0.0, 0.08, 0.35, 0.75), (0.5, 0.15, 0.65, 0.90), (1.0, 0.35, 0.95, 0.85)]
    ),
    # 24. Electric Arc
    (
        "Electric Arc",
        lambda i, t: 4.5 + 16.5 * abs(math.sin(t * 9.5 + i * 2.1)),
        [(0.0, 0.70, 0.30, 1.0), (0.5, 0.25, 0.85, 1.0), (1.0, 0.85, 0.95, 1.0)]
    ),
    # 25. Liquid Mercury
    (
        "Liquid Mercury",
        lambda i, t: 6.0 + 13.5 * (0.5 + 0.5 * math.cos(t * 3.0 + i * 0.85)),
        [(0.0, 0.90, 0.92, 0.96), (0.5, 0.65, 0.72, 0.82), (1.0, 0.35, 0.55, 0.75)]
    ),
    # 26. Pyramid Chakra
    (
        "Pyramid Chakra",
        lambda i, t: (5.0 + (2.5 - abs(i - 2)) * 5.0 * abs(math.sin(t * 4.5))),
        [(0.0, 0.95, 0.20, 0.30), (0.5, 1.0, 0.60, 0.15), (1.0, 1.0, 0.85, 0.25)]
    ),
    # 27. Matrix Stream
    (
        "Matrix Stream",
        lambda i, t: 5.0 + 15.5 * abs(math.sin(t * 6.0 - i * 1.1)),
        [(0.0, 0.20, 0.98, 0.45), (0.6, 0.10, 0.80, 0.30), (1.0, 0.05, 0.45, 0.15)]
    ),
    # 28. Velvet Jazz
    (
        "Velvet Jazz",
        lambda i, t: 5.5 + 14.0 * (0.5 + 0.5 * math.sin(t * 3.2 + i * 0.95) * math.cos(t * 1.6)),
        [(0.0, 0.25, 0.35, 0.90), (0.5, 0.65, 0.30, 0.75), (1.0, 0.95, 0.45, 0.55)]
    ),
    # 29. Sonic Impact
    (
        "Sonic Impact",
        lambda i, t: 5.0 + 16.0 * abs(math.sin(t * 6.5 + abs(i - 2) * 1.4)),
        [(0.0, 1.0, 0.70, 0.15), (0.5, 0.85, 0.25, 0.80), (1.0, 0.35, 0.85, 1.0)]
    ),
]

def get_theme_count():
    return len(WAVE_THEMES)

def draw_animated_waveform(cr, bars_start_x, mid_y, t, is_stale, theme_index=0, level=None):
    """
    Renders the 5 Wispr Flow vertical bars using the specified animation theme.
    When `level` (0.0..1.0 live mic amplitude) is provided and not stale, scales
    bar heights smoothly with vocal energy while keeping a subtle breathing floor.
    Maintains exact native geometry: bar_w = 3.5, gap = 3.5, bar_r = 1.75.
    """
    idx = theme_index % len(WAVE_THEMES)
    name, wave_fn, color_stops = WAVE_THEMES[idx]

    num_bars = 5
    bar_w = 3.5
    bar_spacing = 3.5
    bar_r = bar_w / 2.0
    amp_scale = None
    if level is not None and not is_stale:
        # Smooth vocal reactivity: gentle alive floor (0.38) in silence, full surge (1.0) on speech
        amp_scale = 0.38 + 0.62 * _clamp(float(level), 0.0, 1.0)

    for i in range(num_bars):
        bx = bars_start_x + i * (bar_w + bar_spacing)

        if is_stale:
            bh = 3.5
        else:
            raw_h = _clamp(wave_fn(i, t), 4.0, 22.0)
            if amp_scale is not None:
                # Center bar reacts slightly stronger for natural equalizer look
                center_boost = 1.0 + (0.12 if i == 2 else (0.05 if i in (1, 3) else 0.0))
                bh = _clamp(4.0 + (raw_h - 4.0) * amp_scale * center_boost, 4.0, 22.0)
            else:
                bh = raw_h

        by = mid_y - (bh / 2.0)

        # Build theme linear gradient
        pat = cairo.LinearGradient(bx, by, bx, by + bh)
        if is_stale:
            pat.add_color_stop_rgb(0.0, 0.95, 0.60, 0.20)
            pat.add_color_stop_rgb(1.0, 0.85, 0.45, 0.15)
        else:
            for stop in color_stops:
                pos = stop[0]
                r, g, b = stop[1], stop[2], stop[3]
                pat.add_color_stop_rgb(pos, r, g, b)

        cr.set_source(pat)
        cr.new_sub_path()
        cr.arc(bx + bar_r, by + bar_r, bar_r, math.pi, 3 * math.pi / 2)
        cr.arc(bx + bar_w - bar_r, by + bar_r, bar_r, 3 * math.pi / 2, 2 * math.pi)
        cr.arc(bx + bar_w - bar_r, by + bh - bar_r, bar_r, 0, math.pi / 2)
        cr.arc(bx + bar_r, by + bh - bar_r, bar_r, math.pi / 2, math.pi)
        cr.close_path()
        cr.fill()

    return name
