#!/usr/bin/env python3
"""Render bottom-docked rooftop Tokscale SVG strips that fuse seamlessly under sky*.svg."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import urllib.request
from collections import Counter
from pathlib import Path

DEFAULT_API_URL = "https://tokscale.ai/api/users/GuanZhengPM"

PALETTES = {
    "light": {
        "base_top": "#2b2340",  # Matches bottom pixel row of sky.svg / sky-mobile.svg
        "base_bot": "#221b34",
        "hero_gold": "#ffc264",
        "hero_sec": "#fff1d7",
        "ink_sub": "#d6c8e4",
        "ink_dim": "#9e8cb2",
        "divider": "rgba(255, 225, 195, 0.13)",
        "heat": ["#392f54", "#6e5078", "#cf6a57", "#ff9d66", "#ffd479"],
        "track": "#392f54",
        "pal_c": ["#ff9666", "#7eb7e3", "#b884c4", "#ffd073", "#58c4b0", "#7d6b91"],
        "pal_m": ["#7eb7e3", "#ff9666", "#b884c4", "#ffd073", "#58c4b0", "#7d6b91"],
    },
    "dark": {
        "base_top": "#0b142d",  # Matches bottom pixel row of sky-dark.svg / sky-mobile-dark.svg
        "base_bot": "#080f22",
        "hero_gold": "#ffc46b",
        "hero_sec": "#eef3fc",
        "ink_sub": "#abc0e4",
        "ink_dim": "#6d82a8",
        "divider": "rgba(146, 216, 252, 0.13)",
        "heat": ["#142244", "#23477e", "#745b96", "#ec9668", "#ffd275"],
        "track": "#152345",
        "pal_c": ["#ee9468", "#63a4e0", "#a97ac4", "#ffd073", "#4cc4b0", "#51658a"],
        "pal_m": ["#63a4e0", "#ee9468", "#a97ac4", "#ffd073", "#4cc4b0", "#51658a"],
    },
}

CLIENT_LABELS = {
    "codex": "Codex",
    "cursor": "Cursor",
    "claude": "Claude Code",
    "claude-code": "Claude Code",
    "pi": "Pi",
    "antigravity": "Antigravity",
    "antigravity-cli": "Antigravity",
    "antigravity-extension": "Antigravity",
    "trae": "Trae",
    "windsurf": "Windsurf",
    "aider": "Aider",
    "cline": "Cline",
    "roo": "Roo",
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"


def fmt_num(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s else "0"


def fmt_compact_tokens(n: float) -> str:
    if n >= 1e12:
        return f"{n / 1e12:.2f}T"
    if n >= 1e10:
        return f"{n / 1e9:.1f}B"
    if n >= 1e9:
        return f"{n / 1e9:.2f}B"
    if n >= 1e7:
        return f"{n / 1e6:.1f}M"
    if n >= 1e6:
        return f"{n / 1e6:.2f}M"
    if n >= 1e3:
        return f"{n / 1e3:.1f}K"
    return f"{int(n)}"


def fmt_cost(cost: float) -> str:
    if cost >= 1e5:
        return f"${cost / 1e3:.0f}K"
    if cost >= 1e3:
        return f"${cost / 1e3:.1f}K"
    return f"${cost:,.0f}"


def classify_model_family(model_name: str) -> str:
    m = model_name.lower()
    if any(k in m for k in ("gpt-", "codex", "o1", "o3", "o4", "chatgpt")):
        return "GPT"
    if "openrouter" in m:
        return "OpenRouter"
    if "grok" in m:
        return "Grok"
    if "claude" in m:
        return "Claude"
    if "gemini" in m:
        return "Gemini"
    if "deepseek" in m:
        return "DeepSeek"
    if "kimi" in m:
        return "Kimi"
    if "glm" in m:
        return "GLM"
    if "seed" in m or "doubao" in m:
        return "Seed"
    return "Other"


def quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * q
    lo, hi = int(math.floor(idx)), int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)


def load_data(source_url: str, input_path: str | None) -> dict:
    if input_path:
        data = json.loads(Path(input_path).read_text(encoding="utf-8"))
    else:
        req = urllib.request.Request(
            source_url,
            headers={
                "User-Agent": "GuanZhengPM-Tokscale-Card-Generator/2.0",
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))

    if not isinstance(data, dict) or "stats" not in data or "contributions" not in data:
        raise ValueError("Invalid Tokscale payload: missing 'stats' or 'contributions'")
    if data["stats"].get("totalTokens", 0) <= 0:
        raise ValueError("Invalid Tokscale payload: totalTokens <= 0")
    return data


def extract_metrics(data: dict) -> dict:
    user = data.get("user", {})
    stats = data["stats"]
    chart_range = data.get("chartRange", {})

    end_str = chart_range.get("end") or data.get("dateRange", {}).get("end")
    end_date = dt.date.fromisoformat(end_str) if end_str else dt.datetime.now(dt.timezone.utc).date()

    end_row = (end_date.weekday() + 1) % 7
    last_sunday = end_date - dt.timedelta(days=end_row)
    first_sunday = last_sunday - dt.timedelta(weeks=52)

    day_tokens: dict[dt.date, int] = {}
    client_counter: Counter[str] = Counter()

    for entry in data.get("contributions", []):
        d_str = entry.get("date")
        if not d_str:
            continue
        d_obj = dt.date.fromisoformat(d_str)
        t_val = int(entry.get("totals", {}).get("tokens", 0) or 0)
        day_tokens[d_obj] = day_tokens.get(d_obj, 0) + t_val

        for cl in entry.get("clients", []):
            raw_name = (cl.get("client") or "other").lower()
            label = CLIENT_LABELS.get(raw_name, raw_name.replace("-", " ").title())
            tok_dict = cl.get("tokens", {})
            cl_tok = sum(int(v or 0) for v in tok_dict.values()) if isinstance(tok_dict, dict) else int(tok_dict or 0)
            if cl_tok > 0:
                client_counter[label] += cl_tok

    window_positive = sorted(
        tok for d_obj, tok in day_tokens.items() if first_sunday <= d_obj <= end_date and tok > 0
    )
    q1 = quantile(window_positive, 0.25)
    q2 = quantile(window_positive, 0.55)
    q3 = quantile(window_positive, 0.82)

    def level_for(tok: int) -> int:
        if tok <= 0:
            return 0
        if tok <= q1:
            return 1
        if tok <= q2:
            return 2
        if tok <= q3:
            return 3
        return 4

    weeks: list[list[int]] = []
    for w in range(53):
        col_sunday = first_sunday + dt.timedelta(weeks=w)
        col = []
        for r in range(7):
            cur = col_sunday + dt.timedelta(days=r)
            col.append(-1 if cur > end_date else level_for(day_tokens.get(cur, 0)))
        weeks.append(col)

    model_counter: Counter[str] = Counter()
    for m in data.get("modelUsage", []):
        tok = int(m.get("tokens", 0) or 0)
        if tok > 0:
            model_counter[classify_model_family(m.get("model", ""))] += tok

    def top_breakdown(counter: Counter[str], max_items: int = 5) -> list[tuple[str, float]]:
        total = sum(counter.values()) or 1
        items = counter.most_common()
        head = items[:max_items]
        tail_pct = sum(v for _, v in items[max_items:]) / total * 100.0
        res = [(name, val / total * 100.0) for name, val in head]
        if tail_pct >= 0.4:
            res.append(("Other", tail_pct))
        return res

    return {
        "username": user.get("username", "GuanZhengPM"),
        "tokens": fmt_compact_tokens(int(stats.get("totalTokens", 0))),
        "cost": fmt_cost(float(stats.get("totalCost", 0.0))),
        "weeks": weeks,
        "clients": top_breakdown(client_counter, 5),
        "models": top_breakdown(model_counter, 5),
    }


def render_grid(weeks: list[list[int]], x: float, y: float, cell: float, gap: float, rx: float, colors: list[str]) -> str:
    step = cell + gap
    by_lvl: dict[int, list[tuple[float, float]]] = {i: [] for i in range(5)}
    for wi, col in enumerate(weeks):
        cx = x + wi * step
        for ri, lv in enumerate(col):
            if lv >= 0:
                by_lvl[lv].append((cx, y + ri * step))
    out = []
    cs, rs = fmt_num(cell), fmt_num(rx)
    for lv in range(5):
        if not by_lvl[lv]:
            continue
        out.append(f'    <g fill="{colors[lv]}">')
        for cx, cy in by_lvl[lv]:
            out.append(f'      <rect x="{fmt_num(cx)}" y="{fmt_num(cy)}" width="{cs}" height="{cs}" rx="{rs}"/>')
        out.append("    </g>")
    return "\n".join(out)


def render_tagged_bar(
    *,
    bid: str,
    x: float,
    w: float,
    bar_y: float,
    bar_h: float,
    legend_y: float,
    tag: str,
    tag_offset: float,
    items: list[tuple[str, float]],
    pal: list[str],
    p: dict,
    fs: float,
) -> str:
    bar_x = x + tag_offset
    bar_w = w - tag_offset
    rx = bar_h / 2.0
    out = [
        f'    <text x="{fmt_num(x)}" y="{fmt_num(bar_y + bar_h * 0.86)}" font-size="{fmt_num(fs)}" font-weight="600" fill="{p["ink_dim"]}" font-family="{FONT_SANS}">{html.escape(tag)}</text>',
        f'    <clipPath id="{bid}"><rect x="{fmt_num(bar_x)}" y="{fmt_num(bar_y)}" width="{fmt_num(bar_w)}" height="{fmt_num(bar_h)}" rx="{fmt_num(rx)}"/></clipPath>',
        f'    <rect x="{fmt_num(bar_x)}" y="{fmt_num(bar_y)}" width="{fmt_num(bar_w)}" height="{fmt_num(bar_h)}" rx="{fmt_num(rx)}" fill="{p["track"]}"/>',
        f'    <g clip-path="url(#{bid})">',
    ]
    gap = 1.3 if len(items) > 1 else 0.0
    avail = bar_w - gap * (len(items) - 1)
    raw_w = [max(4.0, avail * pct / 100.0) for _, pct in items]
    sc = avail / sum(raw_w)
    cx = bar_x
    for idx, sw in enumerate(raw_w):
        sw *= sc
        out.append(
            f'      <rect x="{fmt_num(cx)}" y="{fmt_num(bar_y)}" width="{fmt_num(sw)}" height="{fmt_num(bar_h)}" fill="{pal[min(idx, len(pal)-1)]}"/>'
        )
        cx += sw + gap
    out.append("    </g>")

    shown = [(n, pct) for n, pct in items if n != "Other"][:5]
    dot_r = 2.25 if fs <= 8.9 else 2.45
    entries = []
    for idx, (name, pct) in enumerate(shown):
        ps = f"{round(pct)}%" if pct >= 9.5 else f"{pct:.1f}%"
        entries.append((name, ps, pal[min(idx, len(pal) - 1)]))
    est_ws = [dot_r * 2 + 2.8 + (len(n) * 0.55 + len(ps) * 0.56 + 0.4) * fs for n, ps, _ in entries]
    egap = min(13.0, max(3.2, (w - sum(est_ws)) / max(1, len(entries) - 1)))
    lx = x
    for (dn, ps, col), ew in zip(entries, est_ws):
        cy = legend_y - fs * 0.34
        out.append(f'    <circle cx="{fmt_num(lx + dot_r)}" cy="{fmt_num(cy)}" r="{fmt_num(dot_r)}" fill="{col}"/>')
        out.append(
            f'    <text x="{fmt_num(lx + dot_r * 2 + 2.8)}" y="{fmt_num(legend_y)}" font-size="{fmt_num(fs)}" fill="{p["ink_sub"]}" font-family="{FONT_SANS}">'
            f'{html.escape(dn)} <tspan fill="{p["ink_dim"]}" font-family="{FONT_MONO}" font-size="{fmt_num(fs - 0.4)}">{ps}</tspan></text>'
        )
        lx += ew + egap
    return "\n".join(out)


def render_desktop_strip(m: dict, mode: str, lang: str) -> str:
    """Desktop bottom-docked 3-zone rooftop strip (viewBox 864x68, width 1728x136, bottom rx=8)."""
    p = PALETTES[mode]
    w, h, r = 864, 68, 8

    if lang == "zh":
        l_tok, l_cost = "Token 消耗", "API 等效花费"
        l_heat = "近一年每日 Token 热力"
        l_agent, l_model = "工具", "模型"
        tag_off = 26.0
        aria = f"@{m['username']} 的 Coding Agent Token 消耗与模型工具分布（点击查看 Tokscale）"
    else:
        l_tok, l_cost = "Total Tokens", "Est. API Cost"
        l_heat = "52-Week Daily Token Activity"
        l_agent, l_model = "Agents", "Models"
        tag_off = 38.0
        aria = f"Coding Agent token usage for @{m['username']} (click to view on Tokscale)"

    hx, hy = 212.0, 22.0
    grid_svg = render_grid(m["weeks"], x=hx, y=hy, cell=3.85, gap=1.15, rx=0.85, colors=p["heat"])

    swatches = []
    sw_x0 = hx + 263.85 - (5 * 4.0 + 4 * 1.6)
    for i in range(5):
        swatches.append(
            f'    <rect x="{fmt_num(sw_x0 + i * 5.6)}" y="9" width="4" height="4" rx="0.9" fill="{p["heat"][i]}"/>'
        )

    b1 = render_tagged_bar(
        bid="d-c", x=498.0, w=346.0, bar_y=11.0, bar_h=4.0, legend_y=27.5,
        tag=l_agent, tag_offset=tag_off, items=m["clients"], pal=p["pal_c"], p=p, fs=8.65
    )
    b2 = render_tagged_bar(
        bid="d-m", x=498.0, w=346.0, bar_y=36.0, bar_h=4.0, legend_y=52.5,
        tag=l_model, tag_offset=tag_off, items=m["models"], pal=p["pal_m"], p=p, fs=8.65
    )

    clip_path = f"M0 -4h{w}v{h + 4 - r}a{r} {r} 0 0 1-{r} {r}H{r}a{r} {r} 0 0 1-{r}-{r}V-4z"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w * 2}" height="{h * 2}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{html.escape(aria)}">
  <defs>
    <style>text {{ font-variant-numeric: tabular-nums; }}</style>
    <linearGradient id="base-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{p['base_top']}"/>
      <stop offset="100%" stop-color="{p['base_bot']}"/>
    </linearGradient>
    <clipPath id="dock"><path d="{clip_path}"/></clipPath>
  </defs>
  <g clip-path="url(#dock)">
    <rect y="-4" width="{w}" height="{h + 4}" fill="url(#base-bg)"/>

    <!-- Zone 1: Token Consumption & Est. API Cost -->
    <text x="20" y="22" font-size="9.2" fill="{p['ink_dim']}" font-family="{FONT_SANS}">{l_tok}</text>
    <text x="20" y="46" font-size="20" font-weight="700" fill="{p['hero_gold']}" font-family="{FONT_MONO}">{m['tokens']}</text>

    <text x="114" y="22" font-size="9.2" fill="{p['ink_dim']}" font-family="{FONT_SANS}">{l_cost}</text>
    <text x="114" y="46" font-size="20" font-weight="700" fill="{p['hero_sec']}" font-family="{FONT_MONO}">{m['cost']}</text>

    <line x1="198" y1="8" x2="198" y2="56" stroke="{p['divider']}"/>

    <!-- Zone 2: 53x7 Quantile Heatmap -->
    <text x="{hx}" y="13.5" font-size="8.6" fill="{p['ink_dim']}" font-family="{FONT_SANS}">{l_heat}</text>
{chr(10).join(swatches)}
{grid_svg}

    <line x1="486" y1="8" x2="486" y2="56" stroke="{p['divider']}"/>

    <!-- Zone 3: Coding Agent Clients & Model Families -->
{b1}
{b2}
  </g>
</svg>
"""


def _mobile_inner_group(m: dict, mode: str, lang: str, prefix: str) -> tuple[str, str]:
    p = PALETTES[mode]
    w, h = 426, 128

    if lang == "zh":
        l_tok, l_cost = "Token 消耗", "API 等效花费"
        l_heat = "近一年每日热力"
        l_agent, l_model = "工具", "模型"
        tag_off = 25.0
    else:
        l_tok, l_cost = "Total Tokens", "Est. API Cost"
        l_heat = "52-Week Activity"
        l_agent, l_model = "Agents", "Models"
        tag_off = 36.0

    # Sleek 53x7 grid: 53 * (5.9 + 1.56) - 1.56 = 393.82px, height = 7 * (4.8 + 1.3) - 1.3 = 41.4px?
    # Keep square cells! 53 * (5.85 + 1.55) - 1.55 = 390.65px (x=17.5..408.15), height = 7 * 7.4 - 1.55 = 50.25px?
    # Or slightly tighter margin: y=33..78 (cell=5.2, gap=1.35 -> 53*6.55 - 1.35 = 345.8px? No, full width 394px looks best!)
    # With cell=5.85, gap=1.55 (width 390.65px at x=17.5, height 50.25px at y=33..83.25):
    hx, hy = 17.5, 33.0
    hw = 53 * 7.4 - 1.55
    grid_svg = render_grid(m["weeks"], x=hx, y=hy, cell=5.85, gap=1.55, rx=1.25, colors=p["heat"])

    swatches = []
    sw_x0 = hx + hw - (5 * 4.4 + 4 * 1.7)
    for i in range(5):
        swatches.append(
            f'      <rect x="{fmt_num(sw_x0 + i * 6.1)}" y="19.5" width="4.4" height="4.4" rx="1" fill="{p["heat"][i]}"/>'
        )

    b1 = render_tagged_bar(
        bid=f"{prefix}-c", x=16.0, w=394.0, bar_y=91.5, bar_h=4.0, legend_y=105.5,
        tag=l_agent, tag_offset=tag_off, items=m["clients"], pal=p["pal_c"], p=p, fs=8.6
    )
    b2 = render_tagged_bar(
        bid=f"{prefix}-m", x=16.0, w=394.0, bar_y=111.5, bar_h=4.0, legend_y=125.5,
        tag=l_model, tag_offset=tag_off, items=m["models"], pal=p["pal_m"], p=p, fs=8.6
    )

    grad_def = f"""    <linearGradient id="{prefix}-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{p['base_top']}"/>
      <stop offset="100%" stop-color="{p['base_bot']}"/>
    </linearGradient>"""

    body = f"""    <rect y="-4" width="{w}" height="{h + 4}" fill="url(#{prefix}-bg)"/>
    <text x="16" y="12" font-size="8.6" fill="{p['ink_dim']}" font-family="{FONT_SANS}">{l_tok}</text>
    <text x="16" y="27.5" font-size="16" font-weight="700" fill="{p['hero_gold']}" font-family="{FONT_MONO}">{m['tokens']}</text>
    <text x="106" y="12" font-size="8.6" fill="{p['ink_dim']}" font-family="{FONT_SANS}">{l_cost}</text>
    <text x="106" y="27.5" font-size="16" font-weight="700" fill="{p['hero_sec']}" font-family="{FONT_MONO}">{m['cost']}</text>
    <text x="{fmt_num(sw_x0 - 6)}" y="24" font-size="8.4" fill="{p['ink_dim']}" text-anchor="end" font-family="{FONT_SANS}">{l_heat}</text>
{chr(10).join(swatches)}
{grid_svg}
    <line x1="16" y1="86.5" x2="410" y2="86.5" stroke="{p['divider']}"/>
{b1}
{b2}"""
    return grad_def, body


def render_mobile_strip(m: dict, mode: str, lang: str) -> str:
    """Mobile bottom-docked rooftop strip (viewBox 426x128). Supports 'light', 'dark', or 'auto' CSS media switching."""
    w, h, r = 426, 128, 6
    aria = (
        f"@{m['username']} 的 Coding Agent Token 消耗与模型工具分布"
        if lang == "zh"
        else f"Coding Agent token usage for @{m['username']}"
    )
    clip_path = f"M0 -4h{w}v{h + 4 - r}a{r} {r} 0 0 1-{r} {r}H{r}a{r} {r} 0 0 1-{r}-{r}V-4z"

    if mode == "auto":
        g_l, b_l = _mobile_inner_group(m, "light", lang, "ml")
        g_d, b_d = _mobile_inner_group(m, "dark", lang, "md")
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1136" height="341" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{html.escape(aria)}">
  <defs>
    <style>text {{ font-variant-numeric: tabular-nums; }} .dark {{ display: none; }} @media (prefers-color-scheme: dark) {{ .light {{ display: none; }} .dark {{ display: inline; }} }}</style>
{g_l}
{g_d}
    <clipPath id="m-dock"><path d="{clip_path}"/></clipPath>
  </defs>
  <g clip-path="url(#m-dock)">
    <g class="light">
{b_l}
    </g>
    <g class="dark">
{b_d}
    </g>
  </g>
</svg>
"""

    g_s, b_s = _mobile_inner_group(m, mode, lang, "ms")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1136" height="341" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{html.escape(aria)}">
  <defs>
    <style>text {{ font-variant-numeric: tabular-nums; }}</style>
{g_s}
    <clipPath id="m-dock"><path d="{clip_path}"/></clipPath>
  </defs>
  <g clip-path="url(#m-dock)">
{b_s}
  </g>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Render bottom-docked rooftop Tokscale SVG strips.")
    parser.add_argument("--url", default=DEFAULT_API_URL, help="Tokscale user JSON endpoint")
    parser.add_argument("--input", default=None, help="Optional local JSON file path")
    parser.add_argument("--out-dir", default="assets", help="Output directory for SVG files")
    args = parser.parse_args()

    data = load_data(args.url, args.input)
    metrics = extract_metrics(data)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "tokscale.svg": render_desktop_strip(metrics, "light", "en"),
        "tokscale-en.svg": render_desktop_strip(metrics, "light", "en"),
        "tokscale-dark.svg": render_desktop_strip(metrics, "dark", "en"),
        "tokscale-mobile.svg": render_mobile_strip(metrics, "auto", "en"),
        "tokscale-mobile-dark.svg": render_mobile_strip(metrics, "dark", "en"),
        "tokscale-zh.svg": render_desktop_strip(metrics, "light", "zh"),
        "tokscale-zh-dark.svg": render_desktop_strip(metrics, "dark", "zh"),
        "tokscale-zh-mobile.svg": render_mobile_strip(metrics, "auto", "zh"),
        "tokscale-zh-mobile-dark.svg": render_mobile_strip(metrics, "dark", "zh"),
    }

    for filename, svg_content in outputs.items():
        target = out_dir / filename
        target.write_text(svg_content, encoding="utf-8")
        print(f"Wrote {target} ({len(svg_content):,} bytes)")


if __name__ == "__main__":
    main()
