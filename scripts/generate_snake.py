#!/usr/bin/env python3
"""
Generate dark and light full-year Nokia-style Contribution Snake SVGs.
Each run chooses a fresh random starting position and path across the 53x7 grid,
eating every green tile across the year before looping continuously.
"""

from __future__ import annotations

import os
import random
from collections import deque
from pathlib import Path

COLS = 53
ROWS = 7
STEP = 16
CELL_SIZE = 12
DURATION_MS = 48000  # Full cycle duration in milliseconds

PALETTES = {
    "dark": {
        "cb": "#1b1f230a",
        "ce": "#161b22",
        "c1": "#0e4429",
        "c2": "#006d32",
        "c3": "#26a641",
        "c4": "#39d353",
        "head": "#38bdf8",
        "body1": "#22d3ee",
        "body2": "#818cf8",
        "body3": "#a78bfa",
    },
    "light": {
        "cb": "#1b1f230a",
        "ce": "#ebedf0",
        "c1": "#9be9a8",
        "c2": "#40c463",
        "c3": "#30a14e",
        "c4": "#216e39",
        "head": "#0284c7",
        "body1": "#0ea5e9",
        "body2": "#6366f1",
        "body3": "#8b5cf6",
    },
}


def build_full_year_grid(rng: random.Random) -> list[list[int]]:
    """Create a vibrant full-year 53x7 contribution grid with levels 1..4."""
    grid = [[0 for _ in range(COLS)] for _ in range(ROWS)]
    for col in range(COLS):
        # Ensure every week across the entire year has rich green activity (5-7 days/week)
        active_rows = rng.sample(range(ROWS), rng.randint(5, ROWS))
        for row in active_rows:
            grid[row][col] = rng.choices([1, 2, 3, 4], weights=[25, 32, 26, 17])[0]
    return grid


def bfs_path(
    start: tuple[int, int],
    targets: set[tuple[int, int]],
    rng: random.Random,
) -> list[tuple[int, int]]:
    """Find shortest grid path from start to one of the nearest target cells."""
    queue = deque([start])
    parent: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    found_targets: list[tuple[int, int]] = []
    found_dist: int | None = None
    dist = {start: 0}

    while queue:
        cur = queue.popleft()
        cur_d = dist[cur]
        if found_dist is not None and cur_d > found_dist:
            break
        if cur in targets and cur != start:
            found_dist = cur_d
            found_targets.append(cur)
            continue
        shuffled_dirs = dirs[:]
        rng.shuffle(shuffled_dirs)
        for dx, dy in shuffled_dirs:
            nx, ny = cur[0] + dx, cur[1] + dy
            if 0 <= nx < COLS and 0 <= ny < ROWS and (nx, ny) not in parent:
                parent[(nx, ny)] = cur
                dist[(nx, ny)] = cur_d + 1
                queue.append((nx, ny))

    goal = rng.choice(found_targets)
    path: list[tuple[int, int]] = []
    node: tuple[int, int] | None = goal
    while node is not None and node != start:
        path.append(node)
        node = parent[node]
    path.reverse()
    return path


def compute_snake_route(grid: list[list[int]], rng: random.Random) -> tuple[list[tuple[int, int]], dict[tuple[int, int], int]]:
    """Compute a complete snake route from a random starting border cell eating all green cells."""
    remaining = {(c, r) for r in range(ROWS) for c in range(COLS) if grid[r][c] > 0}

    # Pick a random starting entry point around the perimeter of the grid
    entry_candidates = (
        [(c, -1) for c in range(0, COLS, 4)]
        + [(c, ROWS) for c in range(0, COLS, 4)]
        + [(-1, r) for r in range(ROWS)]
        + [(COLS, r) for r in range(ROWS)]
    )
    entry = rng.choice(entry_candidates)
    # Clamp first inside step
    first_c = max(0, min(COLS - 1, entry[0]))
    first_r = max(0, min(ROWS - 1, entry[1]))

    route: list[tuple[int, int]] = [entry, (first_c, first_r)]
    eaten_at: dict[tuple[int, int], int] = {}
    cur = (first_c, first_r)
    if cur in remaining:
        remaining.remove(cur)
        eaten_at[cur] = 1

    while remaining:
        segment = bfs_path(cur, remaining, rng)
        for nxt in segment:
            route.append(nxt)
            step_idx = len(route) - 1
            if nxt in remaining:
                remaining.remove(nxt)
                eaten_at[nxt] = step_idx
            cur = nxt

    # Exit smoothly off the nearest edge
    cx, cy = cur
    edge_dists = [
        (cy + 1, (0, -1)),
        (ROWS - cy, (0, 1)),
        (cx + 1, (-1, 0)),
        (COLS - cx, (1, 0)),
    ]
    steps_out, (dx, dy) = min(edge_dists, key=lambda item: item[0])
    for _ in range(steps_out + 1):
        cx += dx
        cy += dy
        route.append((cx, cy))

    return route, eaten_at


def compress_waypoints(positions: list[tuple[int, int]], total_steps: int) -> list[tuple[float, int, int]]:
    """Keep only start, corner-turn, and end keyframes for smooth linear interpolation."""
    waypoints: list[tuple[float, int, int]] = []
    n = len(positions)
    for i, (x, y) in enumerate(positions):
        pct = round((i / total_steps) * 96.0, 2)  # 96%..100% reserved for brief reset pause
        if i == 0 or i == n - 1:
            waypoints.append((pct, x, y))
            continue
        px, py = positions[i - 1]
        nx, ny = positions[i + 1]
        if (x - px, y - py) != (nx - x, ny - y):
            waypoints.append((pct, x, y))
    return waypoints


def render_svg(
    grid: list[list[int]],
    route: list[tuple[int, int]],
    eaten_at: dict[tuple[int, int], int],
    theme: str,
) -> str:
    pal = PALETTES[theme]
    total_steps = len(route) - 1
    css_parts: list[str] = [
        f":root{{--cb:{pal['cb']};--ce:{pal['ce']};--c1:{pal['c1']};--c2:{pal['c2']};--c3:{pal['c3']};--c4:{pal['c4']}}}",
        f".c{{shape-rendering:geometricPrecision;fill:var(--ce);stroke-width:1px;stroke:var(--cb);animation:none {DURATION_MS}ms linear infinite}}",
        f".s{{shape-rendering:geometricPrecision;animation:none {DURATION_MS}ms linear infinite}}",
        f".u{{transform-origin:2px 0;transform:scale(0,1);animation:u0 {DURATION_MS}ms linear infinite;fill:var(--c3)}}",
        "@keyframes u0{0%{transform:scale(0,1)}96%{transform:scale(1,1)}98.5%,100%{transform:scale(0,1)}}",
    ]

    # Cell animations
    cell_rects: list[str] = []
    idx = 0
    for col in range(COLS):
        for row in range(ROWS):
            lvl = grid[row][col]
            x = col * STEP + 2
            y = row * STEP + 2
            if lvl > 0 and (col, row) in eaten_at:
                eat_step = eaten_at[(col, row)]
                p_eat = round((eat_step / total_steps) * 96.0, 2)
                p_before = round(max(0.0, p_eat - 0.05), 2)
                cls = f"k{idx}"
                css_parts.append(
                    f"@keyframes {cls}{{0%,{p_before}%{{fill:var(--c{lvl})}}{p_eat}%,98.2%{{fill:var(--ce)}}99.6%,100%{{fill:var(--c{lvl})}}}}"
                    f".c.{cls}{{fill:var(--c{lvl});animation-name:{cls}}}"
                )
                cell_rects.append(
                    f'<rect class="c {cls}" x="{x}" y="{y}" width="{CELL_SIZE}" height="{CELL_SIZE}" rx="2" ry="2"/>'
                )
                idx += 1
            else:
                cell_rects.append(
                    f'<rect class="c" x="{x}" y="{y}" width="{CELL_SIZE}" height="{CELL_SIZE}" rx="2" ry="2"/>'
                )

    # Snake segments (head + 3 trailing body segments)
    seg_specs = [
        ("s0", pal["head"], 0.8, 14.4, 4.5),
        ("s1", pal["body1"], 1.8, 12.4, 4.1),
        ("s2", pal["body2"], 2.6, 10.8, 3.6),
        ("s3", pal["body3"], 3.2, 9.6, 3.2),
    ]

    snake_rects: list[str] = []
    for offset, (sname, scolor, pad, size, radius) in enumerate(seg_specs):
        seg_positions: list[tuple[int, int]] = []
        for i in range(len(route)):
            src_i = max(0, i - offset)
            if i < offset:
                # Stagger initial tail behind entry point
                ex, ey = route[0]
                nx, ny = route[1]
                dx, dy = ex - nx, ey - ny
                seg_positions.append((ex + dx * (offset - i), ey + dy * (offset - i)))
            else:
                seg_positions.append(route[src_i])

        waypoints = compress_waypoints(seg_positions, total_steps)
        sx0, sy0 = seg_positions[0]
        _, ex_end, ey_end = waypoints[-1]
        frames = "".join(
            f"{pct}%{{transform:translate({wx * STEP}px,{wy * STEP}px);opacity:1}}"
            for pct, wx, wy in waypoints
        )
        frames += (
            f"96.5%{{transform:translate({ex_end * STEP}px,{ey_end * STEP}px);opacity:0}}"
            f"97.5%{{transform:translate({sx0 * STEP}px,{sy0 * STEP}px);opacity:0}}"
            f"99.5%,100%{{transform:translate({sx0 * STEP}px,{sy0 * STEP}px);opacity:1}}"
        )
        css_parts.append(
            f"@keyframes {sname}{{{frames}}}"
            f".s.{sname}{{fill:{scolor};transform:translate({sx0 * STEP}px,{sy0 * STEP}px);animation-name:{sname}}}"
        )
        snake_rects.append(
            f'<rect class="s {sname}" x="{pad}" y="{pad}" width="{size}" height="{size}" rx="{radius}" ry="{radius}"/>'
        )

    # Progress bar under the contribution grid
    bar_width = COLS * STEP - 4
    progress_rect = f'<rect class="u" x="2" y="{ROWS * STEP + 12}" width="{bar_width}" height="4" rx="2" ry="2"/>'

    style_block = "".join(css_parts)
    body = "".join(cell_rects) + progress_rect + "".join(snake_rects)
    return (
        f'<svg viewBox="-16 -16 880 148" width="880" height="148" xmlns="http://www.w3.org/2000/svg">'
        f"<desc>Full-Year Contribution Snake Animation</desc>"
        f"<style>{style_block}</style>"
        f"{body}</svg>"
    )


def main() -> None:
    seed_env = os.environ.get("SNAKE_SEED")
    seed = int(seed_env) if seed_env else int.from_bytes(os.urandom(4), "big")
    rng = random.Random(seed)

    grid = build_full_year_grid(rng)
    route, eaten_at = compute_snake_route(grid, rng)

    out_dir = Path(__file__).resolve().parent.parent / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    dark_svg = render_svg(grid, route, eaten_at, "dark")
    light_svg = render_svg(grid, route, eaten_at, "light")

    (out_dir / "github-snake-dark.svg").write_text(dark_svg, encoding="utf-8")
    (out_dir / "github-snake.svg").write_text(light_svg, encoding="utf-8")

    print(
        f"Generated snake SVGs (seed={seed}, green_tiles={len(eaten_at)}, "
        f"route_steps={len(route)}, dark_bytes={len(dark_svg)}, light_bytes={len(light_svg)})"
    )


if __name__ == "__main__":
    main()
