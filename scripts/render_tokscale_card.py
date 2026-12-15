#!/usr/bin/env python3
"""Render responsive light/dark & bilingual Tokscale SVG cards for GitHub profile README."""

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

THEMES = {
    "light": {
        "bg_top": "#FDFEFE",
        "bg_bottom": "#F7F9FC",
        "wash_start": "#FFE5CF",
        "wash_opacity": "0.32",
        "border": "#E2E8F0",
        "divider": "#EAEFF6",
        "ink": "#1E2436",
        "ink_secondary": "#525D73",
        "ink_muted": "#8590A6",
        "accent_primary": "#D45B43",
        "heat": [
            "#EBEEF5",  # 0: inactive
            "#FADBC0",  # 1: Q1 warm apricot
            "#F5AD7C",  # 2: Q2 sunset orange
            "#E37252",  # 3: Q3 terracotta coral (echoes sky.svg #e67262 / #db733a)
            "#9B3548",  # 4: Q4 dusk crimson-plum (echoes sky.svg #4c3e63 / #2b2340)
        ],
        "bar_track": "#EBEEF5",
        "clients_palette": [
            "#DC6549",  # 1st: Sunset terracotta
            "#4A7CC7",  # 2nd: Beijing sky blue
            "#7D5683",  # 3rd: Twilight plum
            "#E3A23B",  # 4th: Rooftop amber
            "#35988A",  # 5th: Jade teal
            "#94A0B8",  # 6th+: Slate
        ],
        "models_palette": [
            "#3E72BE",  # 1st: Sky royal blue
            "#E07A54",  # 2nd: Warm coral
            "#76537E",  # 3rd: Dusk violet
            "#D99B38",  # 4th: Golden amber
            "#38988B",  # 5th: Teal
            "#94A0B8",  # 6th+: Slate
        ],
    },
    "dark": {
        "bg_top": "#0B1428",
        "bg_bottom": "#101C36",
        "wash_start": "#956393",
        "wash_opacity": "0.14",
        "border": "#213254",
        "divider": "#1A2947",
        "ink": "#EEF3FC",
        "ink_secondary": "#9AA9C4",
        "ink_muted": "#677897",
        "accent_primary": "#FFC46B",
        "heat": [
            "#15223D",  # 0: empty midnight cell
            "#21437A",  # 1: Q1 starlight deep blue (echoes sky-dark.svg #254f88)
            "#6F5891",  # 2: Q2 twilight violet (echoes sky-dark.svg #956393)
            "#E68A63",  # 3: Q3 dusk coral (echoes sky-dark.svg #ec9668)
            "#FFD073",  # 4: Q4 rooftop gold (echoes sky-dark.svg #ffc264)
        ],
        "bar_track": "#162440",
        "clients_palette": [
            "#EE9468",  # 1st: Dusk coral
            "#5EA2E3",  # 2nd: Starlight sky blue
            "#A97AC4",  # 3rd: Twilight purple
            "#FFD073",  # 4th: Rooftop gold
            "#4CC4B0",  # 5th: Mint teal
            "#5A6C8E",  # 6th+: Muted slate
        ],
        "models_palette": [
            "#5EA2E3",  # 1st: Starlight sky blue
            "#EE9468",  # 2nd: Dusk coral
            "#A97AC4",  # 3rd: Twilight purple
            "#FFD073",  # 4th: Rooftop gold
            "#4CC4B0",  # 5th: Mint teal
            "#5A6C8E",  # 6th+: Muted slate
        ],
    },
}

CLIENT_LABELS = {
    "codex": "Codex",
    "cursor": "Cursor",
    "claude": "Claude",
    "claude-code": "Claude",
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

MONTH_NAMES_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_NAMES_ZH = ["1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"]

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
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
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
                "User-Agent": "GuanZhengPM-Tokscale-Card-Generator/1.0",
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

    # Build 53-week Sunday-aligned calendar ending on end_date
    end_row = (end_date.weekday() + 1) % 7  # Sun=0, Mon=1 .. Sat=6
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
            if isinstance(tok_dict, dict):
                cl_tok = sum(int(v or 0) for v in tok_dict.values())
            else:
                cl_tok = int(tok_dict or 0)
            if cl_tok > 0:
                client_counter[label] += cl_tok

    # Quantile thresholds across active days in the 53-week window (avoids single-day outlier compression)
    window_positive = sorted(
        tok for d_obj, tok in day_tokens.items() if first_sunday <= d_obj <= end_date and tok > 0
    )
    q1 = quantile(window_positive, 0.25)
    q2 = quantile(window_positive, 0.55)
    q3 = quantile(window_positive, 0.82)
    median_daily = quantile(window_positive, 0.50)
    peak_daily = window_positive[-1] if window_positive else 0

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

    weeks: list[list[tuple[dt.date, int, int]]] = []
    for w in range(53):
        col_sunday = first_sunday + dt.timedelta(weeks=w)
        col = []
        for r in range(7):
            cur = col_sunday + dt.timedelta(days=r)
            if cur > end_date:
                col.append((cur, -1, -1))
            else:
                tok = day_tokens.get(cur, 0)
                col.append((cur, tok, level_for(tok)))
        weeks.append(col)

    model_counter: Counter[str] = Counter()
    for m in data.get("modelUsage", []):
        tok = int(m.get("tokens", 0) or 0)
        if tok > 0:
            fam = classify_model_family(m.get("model", ""))
            model_counter[fam] += tok

    def top_breakdown(counter: Counter[str], max_items: int = 5) -> list[tuple[str, int, float]]:
        total = sum(counter.values()) or 1
        items = counter.most_common()
        head = items[:max_items]
        tail_sum = sum(v for _, v in items[max_items:])
        result = [(name, val, val / total * 100.0) for name, val in head]
        if tail_sum > 0 and (tail_sum / total * 100.0) >= 0.4:
            result.append(("Other", tail_sum, tail_sum / total * 100.0))
        return result

    updated_raw = data.get("updatedAt") or ""
    updated_date = updated_raw[:10] if len(updated_raw) >= 10 else end_date.isoformat()

    return {
        "username": user.get("username", "GuanZhengPM"),
        "display_name": user.get("displayName", "Guanzheng Wei"),
        "rank": user.get("rank"),
        "total_tokens": int(stats.get("totalTokens", 0)),
        "total_cost": float(stats.get("totalCost", 0.0)),
        "active_days": int(stats.get("activeDays", len(window_positive))),
        "median_daily": median_daily,
        "peak_daily": peak_daily,
        "weeks": weeks,
        "clients": top_breakdown(client_counter, max_items=5),
        "models": top_breakdown(model_counter, max_items=5),
        "updated_date": updated_date,
    }


def render_stacked_bar(
    *,
    bar_id: str,
    x: float,
    y: float,
    width: float,
    height: float,
    items: list[tuple[str, int, float]],
    palette: list[str],
    track_color: str,
    legend_y: float,
    ink_secondary: str,
    ink_muted: str,
    lang: str,
    max_legend_items: int = 5,
    font_size: float = 10.0,
) -> str:
    rx = height / 2.0
    lines = [
        f'  <clipPath id="{bar_id}-clip"><rect x="{fmt_num(x)}" y="{fmt_num(y)}" width="{fmt_num(width)}" height="{fmt_num(height)}" rx="{fmt_num(rx)}"/></clipPath>',
        f'  <rect x="{fmt_num(x)}" y="{fmt_num(y)}" width="{fmt_num(width)}" height="{fmt_num(height)}" rx="{fmt_num(rx)}" fill="{track_color}"/>',
        f'  <g clip-path="url(#{bar_id}-clip)">',
    ]

    non_zero = [(name, val, pct) for name, val, pct in items if pct > 0]
    gap = 1.5 if len(non_zero) > 1 else 0.0
    avail_w = max(10.0, width - gap * (len(non_zero) - 1))
    min_seg_w = 5.0

    raw_widths = [max(min_seg_w, avail_w * (pct / 100.0)) for _, _, pct in non_zero]
    scale = avail_w / sum(raw_widths) if sum(raw_widths) > 0 else 1.0
    seg_widths = [w * scale for w in raw_widths]

    cur_x = x
    for idx, ((_, _, _), seg_w) in enumerate(zip(non_zero, seg_widths)):
        color = palette[min(idx, len(palette) - 1)]
        lines.append(
            f'    <rect x="{fmt_num(cur_x)}" y="{fmt_num(y)}" width="{fmt_num(seg_w)}" height="{fmt_num(height)}" fill="{color}"/>'
        )
        cur_x += seg_w + gap
    lines.append("  </g>")

    shown = non_zero[:max_legend_items]
    item_labels = []
    for idx, (name, _, pct) in enumerate(shown):
        disp_name = "其他" if (lang == "zh" and name == "Other") else name
        pct_str = f"{pct:.1f}%"
        color = palette[min(idx, len(palette) - 1)]
        item_labels.append((disp_name, pct_str, color))

    def est_w(lbl: str, p: str) -> float:
        cjk = sum(1 for ch in lbl if ord(ch) > 127)
        ascii_c = len(lbl) - cjk
        return 9.5 + (cjk * 1.02 + ascii_c * 0.57 + len(p) * 0.58 + 0.6) * font_size

    est_widths = [est_w(n, p) for n, p, _ in item_labels]
    total_est = sum(est_widths)
    if len(item_labels) > 1 and total_est < width:
        extra_gap = min(16.0, (width - total_est) / (len(item_labels) - 1))
    else:
        extra_gap = 6.0

    lx = x
    dot_r = 3.2 if font_size >= 10.0 else 2.8
    for (disp_name, pct_str, color), iw in zip(item_labels, est_widths):
        if lx + iw > x + width + 6 and lx > x:
            break
        cy = legend_y - font_size * 0.34
        lines.append(f'  <circle cx="{fmt_num(lx + dot_r)}" cy="{fmt_num(cy)}" r="{fmt_num(dot_r)}" fill="{color}"/>')
        lines.append(
            f'  <text x="{fmt_num(lx + dot_r * 2 + 3.5)}" y="{fmt_num(legend_y)}" font-size="{fmt_num(font_size)}" fill="{ink_secondary}" font-family="{FONT_SANS}">'
            f'{html.escape(disp_name)} <tspan fill="{ink_muted}" font-family="{FONT_MONO}" font-size="{fmt_num(font_size - 0.5)}">{pct_str}</tspan></text>'
        )
        lx += iw + extra_gap

    return "\n".join(lines)


def render_heatmap(
    *,
    weeks: list[list[tuple[dt.date, int, int]]],
    x: float,
    y: float,
    cell: float,
    gap: float,
    rx: float,
    heat_colors: list[str],
    ink_muted: str,
    lang: str,
    show_weekdays: bool,
    month_font_size: float = 9.5,
) -> str:
    step = cell + gap
    grid_x = x + (18.0 if show_weekdays else 0.0)
    grid_y = y + 13.0

    out: list[str] = []

    # Place month labels on the first Sunday of each month; skip partial leading stub (<3 cols) so Jan isn't crowded out
    month_cols: list[tuple[int, int]] = []
    prev_month = None
    for w_idx, col in enumerate(weeks):
        m_num = col[0][0].month
        if m_num != prev_month:
            month_cols.append((w_idx, m_num))
            prev_month = m_num

    last_label_x = -999.0
    min_gap = 25.0 if cell >= 7.5 else 23.0
    max_x = grid_x + 53 * step - (16.0 if cell >= 7.5 else 14.0)
    for idx, (w_idx, m_num) in enumerate(month_cols):
        next_w = month_cols[idx + 1][0] if idx + 1 < len(month_cols) else 53
        if idx == 0 and (next_w - w_idx) < (3 if cell >= 7.5 else 4):
            continue
        mx = grid_x + w_idx * step
        if mx - last_label_x >= min_gap and mx <= max_x:
            m_str = MONTH_NAMES_ZH[m_num - 1] if lang == "zh" else MONTH_NAMES_EN[m_num - 1]
            out.append(
                f'  <text x="{fmt_num(mx)}" y="{fmt_num(y + 8.5)}" font-size="{fmt_num(month_font_size)}" fill="{ink_muted}" font-family="{FONT_SANS if lang == "zh" else FONT_MONO}">{m_str}</text>'
            )
            last_label_x = mx

    if show_weekdays:
        wd_labels = [(1, "一" if lang == "zh" else "M"), (3, "三" if lang == "zh" else "W"), (5, "五" if lang == "zh" else "F")]
        for r_idx, w_lbl in wd_labels:
            wy = grid_y + r_idx * step + cell * 0.82
            out.append(
                f'  <text x="{fmt_num(x)}" y="{fmt_num(wy)}" font-size="9" fill="{ink_muted}" font-family="{FONT_SANS if lang == "zh" else FONT_MONO}">{w_lbl}</text>'
            )

    by_level: dict[int, list[tuple[float, float]]] = {lvl: [] for lvl in range(5)}
    for w_idx, col in enumerate(weeks):
        cx = grid_x + w_idx * step
        for r_idx, (_, _, lvl) in enumerate(col):
            if lvl < 0:
                continue
            cy = grid_y + r_idx * step
            by_level[lvl].append((cx, cy))

    cs, rs = fmt_num(cell), fmt_num(rx)
    for lvl in range(5):
        coords = by_level[lvl]
        if not coords:
            continue
        out.append(f'  <g fill="{heat_colors[lvl]}">')
        for cx, cy in coords:
            out.append(
                f'    <rect x="{fmt_num(cx)}" y="{fmt_num(cy)}" width="{cs}" height="{cs}" rx="{rs}"/>'
            )
        out.append("  </g>")

    return "\n".join(out)


def render_desktop_svg(m: dict, theme_name: str, lang: str) -> str:
    t = THEMES[theme_name]
    w, h = 864, 224

    title_text = "Token 使用记录" if lang == "zh" else "Token Usage"
    rank_val = f"#{m['rank']}" if m.get("rank") else "—"
    if lang == "zh":
        meta_right = f"更新于 {m['updated_date']}  ·  Tokscale ↗"
        lbl_tokens = "累计 Tokens"
        lbl_cost = "等效 API 成本"
        lbl_days = "活跃天数"
        lbl_rank = "Tokscale 排名"
        heat_summary = f"日均中位 {fmt_compact_tokens(m['median_daily'])}  ·  单日峰值 {fmt_compact_tokens(m['peak_daily'])}"
        lbl_less, lbl_more = "少", "多"
        lbl_clients = "Coding Agent 工具占比"
        lbl_models = "模型家族占比"
        aria = f"@{m['username']} 的 Coding Agent Token 使用记录"
    else:
        meta_right = f"Updated {m['updated_date']}  ·  Tokscale ↗"
        lbl_tokens = "Total Tokens"
        lbl_cost = "Est. API Cost"
        lbl_days = "Active Days"
        lbl_rank = "Tokscale Rank"
        heat_summary = f"Median {fmt_compact_tokens(m['median_daily'])}/d  ·  Peak {fmt_compact_tokens(m['peak_daily'])}/d"
        lbl_less, lbl_more = "Less", "More"
        lbl_clients = "Coding Agent Clients"
        lbl_models = "Model Families"
        aria = f"Coding Agent token usage stats for @{m['username']}"

    heatmap_svg = render_heatmap(
        weeks=m["weeks"],
        x=298.0,
        y=53.0,
        cell=8.0,
        gap=2.0,
        rx=2.0,
        heat_colors=t["heat"],
        ink_muted=t["ink_muted"],
        lang=lang,
        show_weekdays=True,
        month_font_size=9.5,
    )

    sw_end_x = 844.0
    more_w = 13.0 if lang == "zh" else 26.0
    sw_start_x = sw_end_x - more_w - 6.0 - 50.0
    legend_parts = [
        f'  <text x="{fmt_num(sw_start_x - 6.0)}" y="151" font-size="9.5" fill="{t["ink_muted"]}" text-anchor="end" font-family="{FONT_SANS}">{lbl_less}</text>'
    ]
    for i in range(5):
        sx = sw_start_x + i * 10.5
        legend_parts.append(
            f'  <rect x="{fmt_num(sx)}" y="143" width="8" height="8" rx="2" fill="{t["heat"][i]}"/>'
        )
    legend_parts.append(
        f'  <text x="{fmt_num(sw_end_x)}" y="151" font-size="9.5" fill="{t["ink_muted"]}" text-anchor="end" font-family="{FONT_SANS}">{lbl_more}</text>'
    )

    clients_bar = render_stacked_bar(
        bar_id="clients",
        x=20.0,
        y=185.0,
        width=398.0,
        height=6.5,
        items=m["clients"],
        palette=t["clients_palette"],
        track_color=t["bar_track"],
        legend_y=207.5,
        ink_secondary=t["ink_secondary"],
        ink_muted=t["ink_muted"],
        lang=lang,
        max_legend_items=5,
        font_size=10.0,
    )

    models_bar = render_stacked_bar(
        bar_id="models",
        x=446.0,
        y=185.0,
        width=398.0,
        height=6.5,
        items=m["models"],
        palette=t["models_palette"],
        track_color=t["bar_track"],
        legend_y=207.5,
        ink_secondary=t["ink_secondary"],
        ink_muted=t["ink_muted"],
        lang=lang,
        max_legend_items=5,
        font_size=10.0,
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{html.escape(aria)}">
  <defs>
    <style>text {{ font-variant-numeric: tabular-nums; }}</style>
    <linearGradient id="card-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['bg_top']}"/>
      <stop offset="100%" stop-color="{t['bg_bottom']}"/>
    </linearGradient>
    <radialGradient id="sky-wash" cx="92%" cy="0%" r="58%">
      <stop offset="0%" stop-color="{t['wash_start']}" stop-opacity="{t['wash_opacity']}"/>
      <stop offset="100%" stop-color="{t['wash_start']}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="{w}" height="{h}" rx="8" fill="url(#card-bg)"/>
  <rect width="{w}" height="{h}" rx="8" fill="url(#sky-wash)"/>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="7.5" stroke="{t['border']}"/>

  <!-- Header -->
  <circle cx="26" cy="24" r="4" fill="{t['accent_primary']}"/>
  <text x="36" y="28.5" font-size="13.5" font-weight="600" fill="{t['ink']}" font-family="{FONT_SANS}">{title_text}<tspan dx="8" font-size="11.5" font-weight="400" fill="{t['ink_muted']}" font-family="{FONT_MONO}">@{html.escape(m['username'])}</tspan></text>
  <text x="{w - 20}" y="28" font-size="11" fill="{t['ink_muted']}" text-anchor="end" font-family="{FONT_SANS}">{html.escape(meta_right)}</text>
  <line x1="20" y1="41" x2="{w - 20}" y2="41" stroke="{t['divider']}"/>

  <!-- Left KPI 2x2 Grid -->
  <text x="20" y="63" font-size="10.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_tokens}</text>
  <text x="20" y="90" font-size="23" font-weight="700" fill="{t['accent_primary']}" font-family="{FONT_MONO}">{fmt_compact_tokens(m['total_tokens'])}</text>

  <text x="152" y="63" font-size="10.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_cost}</text>
  <text x="152" y="90" font-size="23" font-weight="700" fill="{t['ink']}" font-family="{FONT_MONO}">{fmt_cost(m['total_cost'])}</text>

  <text x="20" y="121" font-size="10.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_days}</text>
  <text x="20" y="144" font-size="17" font-weight="600" fill="{t['ink']}" font-family="{FONT_MONO}">{m['active_days']}<tspan dx="4" font-size="11" font-weight="400" fill="{t['ink_muted']}">/ 365d</tspan></text>

  <text x="152" y="121" font-size="10.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_rank}</text>
  <text x="152" y="144" font-size="17" font-weight="600" fill="{t['ink']}" font-family="{FONT_MONO}">{html.escape(rank_val)}</text>

  <line x1="280" y1="53" x2="280" y2="151" stroke="{t['divider']}"/>

  <!-- Right 53-Week Quantile Heatmap -->
{heatmap_svg}
  <text x="316" y="151" font-size="10" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{html.escape(heat_summary)}</text>
{chr(10).join(legend_parts)}

  <!-- Bottom Agent & Model Breakdown -->
  <line x1="20" y1="162" x2="{w - 20}" y2="162" stroke="{t['divider']}"/>
  <text x="20" y="178" font-size="10.5" font-weight="600" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{lbl_clients}</text>
{clients_bar}

  <line x1="432" y1="170" x2="432" y2="212" stroke="{t['divider']}"/>
  <text x="446" y="178" font-size="10.5" font-weight="600" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{lbl_models}</text>
{models_bar}
</svg>
"""


def render_mobile_svg(m: dict, theme_name: str, lang: str) -> str:
    t = THEMES[theme_name]
    w, h = 420, 290

    title_text = "Token 使用记录" if lang == "zh" else "Token Usage"
    rank_val = f"#{m['rank']}" if m.get("rank") else "—"
    if lang == "zh":
        meta_right = f"{m['updated_date']} · Tokscale ↗"
        lbl_tokens = "累计 Tokens"
        lbl_cost = "等效成本"
        lbl_days = "活跃天数"
        lbl_rank = "Tokscale 排名"
        heat_summary = f"日均中位 {fmt_compact_tokens(m['median_daily'])} · 峰值 {fmt_compact_tokens(m['peak_daily'])}/天"
        lbl_less, lbl_more = "少", "多"
        lbl_clients = "Coding Agent 工具占比"
        lbl_models = "模型家族占比"
        aria = f"@{m['username']} 的 Coding Agent Token 使用记录"
    else:
        meta_right = f"{m['updated_date']} · Tokscale ↗"
        lbl_tokens = "Tokens"
        lbl_cost = "Est. Cost"
        lbl_days = "Active"
        lbl_rank = "Tokscale Rank"
        heat_summary = f"Median {fmt_compact_tokens(m['median_daily'])}/d · Peak {fmt_compact_tokens(m['peak_daily'])}/d"
        lbl_less, lbl_more = "Less", "More"
        lbl_clients = "Coding Agent Clients"
        lbl_models = "Model Families"
        aria = f"Coding Agent token usage stats for @{m['username']}"

    heatmap_svg = render_heatmap(
        weeks=m["weeks"],
        x=17.0,
        y=96.0,
        cell=5.8,
        gap=1.5,
        rx=1.4,
        heat_colors=t["heat"],
        ink_muted=t["ink_muted"],
        lang=lang,
        show_weekdays=False,
        month_font_size=8.8,
    )

    sw_end_x = 404.0
    more_w = 12.0 if lang == "zh" else 24.0
    sw_start_x = sw_end_x - more_w - 5.0 - 42.0
    legend_parts = [
        f'  <text x="{fmt_num(sw_start_x - 5.0)}" y="173" font-size="9" fill="{t["ink_muted"]}" text-anchor="end" font-family="{FONT_SANS}">{lbl_less}</text>'
    ]
    for i in range(5):
        sx = sw_start_x + i * 8.8
        legend_parts.append(
            f'  <rect x="{fmt_num(sx)}" y="166" width="6.8" height="6.8" rx="1.5" fill="{t["heat"][i]}"/>'
        )
    legend_parts.append(
        f'  <text x="{fmt_num(sw_end_x)}" y="173" font-size="9" fill="{t["ink_muted"]}" text-anchor="end" font-family="{FONT_SANS}">{lbl_more}</text>'
    )

    clients_bar = render_stacked_bar(
        bar_id="m-clients",
        x=16.0,
        y=204.0,
        width=388.0,
        height=6.0,
        items=m["clients"],
        palette=t["clients_palette"],
        track_color=t["bar_track"],
        legend_y=224.5,
        ink_secondary=t["ink_secondary"],
        ink_muted=t["ink_muted"],
        lang=lang,
        max_legend_items=5,
        font_size=9.2,
    )

    models_bar = render_stacked_bar(
        bar_id="m-models",
        x=16.0,
        y=253.0,
        width=388.0,
        height=6.0,
        items=m["models"],
        palette=t["models_palette"],
        track_color=t["bar_track"],
        legend_y=273.5,
        ink_secondary=t["ink_secondary"],
        ink_muted=t["ink_muted"],
        lang=lang,
        max_legend_items=5,
        font_size=9.2,
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" role="img" aria-label="{html.escape(aria)}">
  <defs>
    <style>text {{ font-variant-numeric: tabular-nums; }}</style>
    <linearGradient id="m-card-bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['bg_top']}"/>
      <stop offset="100%" stop-color="{t['bg_bottom']}"/>
    </linearGradient>
    <radialGradient id="m-sky-wash" cx="92%" cy="0%" r="65%">
      <stop offset="0%" stop-color="{t['wash_start']}" stop-opacity="{t['wash_opacity']}"/>
      <stop offset="100%" stop-color="{t['wash_start']}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="{w}" height="{h}" rx="8" fill="url(#m-card-bg)"/>
  <rect width="{w}" height="{h}" rx="8" fill="url(#m-sky-wash)"/>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="7.5" stroke="{t['border']}"/>

  <!-- Header -->
  <circle cx="21" cy="22.5" r="3.5" fill="{t['accent_primary']}"/>
  <text x="30" y="26.5" font-size="12.5" font-weight="600" fill="{t['ink']}" font-family="{FONT_SANS}">{title_text}</text>
  <text x="{w - 16}" y="26" font-size="10" fill="{t['ink_muted']}" text-anchor="end" font-family="{FONT_SANS}">{html.escape(meta_right)}</text>
  <line x1="16" y1="38" x2="{w - 16}" y2="38" stroke="{t['divider']}"/>

  <!-- 4-Column KPI Strip -->
  <text x="16" y="54" font-size="9.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_tokens}</text>
  <text x="16" y="75" font-size="17" font-weight="700" fill="{t['accent_primary']}" font-family="{FONT_MONO}">{fmt_compact_tokens(m['total_tokens'])}</text>

  <text x="118" y="54" font-size="9.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_cost}</text>
  <text x="118" y="75" font-size="17" font-weight="700" fill="{t['ink']}" font-family="{FONT_MONO}">{fmt_cost(m['total_cost'])}</text>

  <text x="220" y="54" font-size="9.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_days}</text>
  <text x="220" y="75" font-size="16" font-weight="600" fill="{t['ink']}" font-family="{FONT_MONO}">{m['active_days']}<tspan font-size="10.5" font-weight="400" fill="{t['ink_muted']}">/365d</tspan></text>

  <text x="322" y="54" font-size="9.5" fill="{t['ink_muted']}" font-family="{FONT_SANS}">{lbl_rank}</text>
  <text x="322" y="75" font-size="16" font-weight="600" fill="{t['ink']}" font-family="{FONT_MONO}">{html.escape(rank_val)}</text>

  <line x1="16" y1="86" x2="{w - 16}" y2="86" stroke="{t['divider']}"/>

  <!-- 53-Week Quantile Heatmap -->
{heatmap_svg}
  <text x="17" y="173" font-size="9.2" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{html.escape(heat_summary)}</text>
{chr(10).join(legend_parts)}

  <!-- Agent Clients & Model Families -->
  <line x1="16" y1="183" x2="{w - 16}" y2="183" stroke="{t['divider']}"/>
  <text x="16" y="198" font-size="10" font-weight="600" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{lbl_clients}</text>
{clients_bar}

  <text x="16" y="247" font-size="10" font-weight="600" fill="{t['ink_secondary']}" font-family="{FONT_SANS}">{lbl_models}</text>
{models_bar}
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Tokscale SVG cards.")
    parser.add_argument("--url", default=DEFAULT_API_URL, help="Tokscale user JSON endpoint")
    parser.add_argument("--input", default=None, help="Optional local JSON file path")
    parser.add_argument("--out-dir", default="assets", help="Output directory for SVG files")
    args = parser.parse_args()

    data = load_data(args.url, args.input)
    metrics = extract_metrics(data)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "tokscale.svg": render_desktop_svg(metrics, "light", "en"),
        "tokscale-en.svg": render_desktop_svg(metrics, "light", "en"),
        "tokscale-dark.svg": render_desktop_svg(metrics, "dark", "en"),
        "tokscale-mobile.svg": render_mobile_svg(metrics, "light", "en"),
        "tokscale-mobile-dark.svg": render_mobile_svg(metrics, "dark", "en"),
        "tokscale-zh.svg": render_desktop_svg(metrics, "light", "zh"),
        "tokscale-zh-dark.svg": render_desktop_svg(metrics, "dark", "zh"),
        "tokscale-zh-mobile.svg": render_mobile_svg(metrics, "light", "zh"),
        "tokscale-zh-mobile-dark.svg": render_mobile_svg(metrics, "dark", "zh"),
    }

    for filename, svg_content in outputs.items():
        target = out_dir / filename
        target.write_text(svg_content, encoding="utf-8")
        print(f"Wrote {target} ({len(svg_content):,} bytes)")


if __name__ == "__main__":
    main()
