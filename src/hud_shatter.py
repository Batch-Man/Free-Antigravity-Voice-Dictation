#!/usr/bin/env python3
"""
Lightweight, clearly visible Thanos-snap shatter / dust dissolve animation for HUD close.
Pure Cairo rects/circles (~1-2 ms/frame) with a right-to-left dissolving capsule silhouette.
"""

import math
import random
from typing import List, Tuple

SHATTER_DURATION_S = 0.85


def spawn_shatter_particles(
    x: float,
    y: float,
    w: float,
    h: float,
    aura_rgb: Tuple[float, float, float] = (0.25, 0.85, 1.0),
    count: int = 260,
) -> List[dict]:
    """Generates glowing dust/ash shards spread across the capsule with right-to-left peel timing."""
    particles = []
    ar, ag, ab = aura_rgb
    for _ in range(count):
        rx = random.random()
        ry = random.random()
        px = x + rx * w
        py = y + ry * h
        # Right edge peels immediately; wave sweeps smoothly across to the left edge
        delay = (1.0 - rx) * 0.34 + random.uniform(0.0, 0.08)
        size = random.uniform(2.2, 6.0)
        tone = random.random()
        if tone < 0.45:
            rgb = (ar, ag, ab)
        elif tone < 0.78:
            rgb = (0.80, 0.86, 0.96)
        else:
            rgb = (0.98, 0.99, 1.0)
        particles.append({
            "x": px,
            "y": py,
            "vx": random.uniform(45.0, 210.0),
            "vy": random.uniform(-130.0, -15.0),
            "size": size,
            "delay": delay,
            "life": random.uniform(0.38, 0.62),
            "rgb": rgb,
            "rot": random.uniform(0.0, math.tau),
            "vrot": random.uniform(-9.0, 9.0),
            "is_dot": (random.random() < 0.40),
        })
    return particles


def draw_shatter_particles(
    cr,
    particles: List[dict],
    elapsed: float,
    capsule_rect: Tuple[float, float, float, float] = None,
    aura_rgb: Tuple[float, float, float] = (0.25, 0.85, 1.0),
) -> bool:
    """Draws the right-to-left dissolving capsule silhouette plus drifting dust particles."""
    if capsule_rect is not None and elapsed < 0.42:
        cx, cy, cw, ch = capsule_rect
        r = min(22.0, ch / 2.0)
        # Peel fraction moves from right edge toward left edge over 0.38s
        peel = max(0.0, min(1.0, elapsed / 0.38))
        remain_w = cw * (1.0 - peel)
        if remain_w > 6.0:
            cr.save()
            cr.rectangle(cx, cy, remain_w, ch)
            cr.clip()
            cr.new_sub_path()
            cr.arc(cx + cw - r, cy + r, r, -math.pi / 2, 0)
            cr.arc(cx + cw - r, cy + ch - r, r, 0, math.pi / 2)
            cr.arc(cx + r, cy + ch - r, r, math.pi / 2, math.pi)
            cr.arc(cx + r, cy + r, r, math.pi, 3 * math.pi / 2)
            cr.close_path()
            fade = max(0.0, 1.0 - peel * 0.85)
            cr.set_source_rgba(0.06, 0.08, 0.12, 0.88 * fade)
            cr.fill_preserve()
            ar, ag, ab = aura_rgb
            cr.set_source_rgba(ar, ag, ab, 0.65 * fade)
            cr.set_line_width(1.2)
            cr.stroke()
            cr.restore()

    alive = False
    for p in particles:
        local_t = elapsed - p["delay"]
        if local_t < 0.0:
            alive = True
            continue
        prog = local_t / p["life"]
        if prog >= 1.0:
            continue
        alive = True
        ease = 1.0 - (1.0 - prog) * (1.0 - prog)
        px = p["x"] + p["vx"] * ease
        py = p["y"] + p["vy"] * ease + math.sin(elapsed * 14.0 + p["rot"]) * 3.5
        sz = max(0.8, p["size"] * (1.0 - prog * 0.68))
        alpha = max(0.0, 1.0 - prog * prog)
        r, g, b = p["rgb"]
        cr.set_source_rgba(r, g, b, alpha * 0.96)
        if p["is_dot"]:
            cr.arc(px, py, sz * 0.5, 0.0, math.tau)
            cr.fill()
        else:
            cr.save()
            cr.translate(px, py)
            cr.rotate(p["rot"] + p["vrot"] * local_t)
            cr.rectangle(-sz * 0.5, -sz * 0.5, sz, sz)
            cr.fill()
            cr.restore()
    return alive
