"""Self-contained HTML evaluation report with inline SVG visualizations."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from spreadconformal.config import Settings
from spreadconformal.eval.shocks import ShockComparisonResult
from spreadconformal.eval.walkforward import ReliabilityBin, WalkForwardResult


def _svg_reliability_plot(bins: tuple[ReliabilityBin, ...]) -> str:
    w, h, pad = 360, 240, 36
    span = w - 2 * pad
    y_span = h - 2 * pad
    diag = (
        f'<line x1="{pad}" y1="{h - pad}" x2="{w - pad}" y2="{pad}" '
        f'stroke="#94a3b8" stroke-dasharray="4 4"/>'
    )
    pts: list[str] = []
    circles: list[str] = []
    for b in bins:
        cx = pad + b.nominal * span
        cy = (h - pad) - b.empirical * y_span
        pts.append(f"{cx:.1f},{cy:.1f}")
        circles.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="#2563eb">'
            f"<title>Nominal {b.nominal:.0%}: Empirical {b.empirical:.1%}</title></circle>"
        )
    poly = f'<polyline fill="none" stroke="#2563eb" stroke-width="2.2" points="{" ".join(pts)}"/>'
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'role="img" aria-label="Reliability Plot">'
        f'<rect x="{pad}" y="{pad}" width="{span}" height="{y_span}" '
        'fill="#f8fafc" stroke="#cbd5e1"/>'
        f"{diag}{poly}{''.join(circles)}"
        f'<text x="{w / 2:.0f}" y="{h - 8}" text-anchor="middle" '
        'font-size="11" fill="#334155">Nominal Coverage</text>'
        f'<text x="12" y="{h / 2:.0f}" text-anchor="middle" font-size="11" '
        f'fill="#334155" transform="rotate(-90 12 {h / 2:.0f})">Empirical</text>'
        "</svg>"
    )


def _svg_liquidity_width_plot(wf: WalkForwardResult) -> str:
    rows = wf.summary.liquidity_width_rows
    w, h, pad = 360, 240, 42
    max_w = max((r.mean_width for r in rows), default=100.0)
    bar_w = 56
    gap = 28
    bars: list[str] = []
    for idx, row in enumerate(rows):
        bh = (row.mean_width / max(max_w, 1e-6)) * (h - 2 * pad)
        bx = pad + 20 + idx * (bar_w + gap)
        by = (h - pad) - bh
        bars.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w}" height="{bh:.1f}" '
            'fill="#0f766e" rx="4"/>'
            f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" text-anchor="middle" '
            f'font-size="11" fill="#0f172a">{row.mean_width:.1f}</text>'
            f'<text x="{bx + bar_w / 2:.1f}" y="{h - pad + 15}" text-anchor="middle" '
            f'font-size="11" fill="#334155">{html.escape(row.liquidity_tier)}</text>'
        )
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'role="img" aria-label="Width vs Liquidity">'
        f'<rect x="{pad}" y="{pad}" width="{w - 2 * pad}" height="{h - 2 * pad}" '
        'fill="#f8fafc" stroke="#cbd5e1"/>'
        f"{''.join(bars)}"
        f'<text x="{w / 2:.0f}" y="22" text-anchor="middle" font-size="12" '
        'fill="#0f172a">Avg Width (bps) by Liquidity Tier</text>'
        "</svg>"
    )


def _svg_shock_plot(shock: ShockComparisonResult) -> str:
    w, h, pad = 740, 220, 36
    n = len(shock.daily_dates)
    if n < 2:
        return "<p>Insufficient days for shock plot.</p>"
    span = w - 2 * pad
    y_span = h - 2 * pad

    def to_pts(vals: tuple[float, ...]) -> str:
        return " ".join(
            f"{pad + (i / (n - 1)) * span:.1f},{(h - pad) - v * y_span:.1f}"
            for i, v in enumerate(vals)
        )

    shock_idx = next((i for i, d in enumerate(shock.daily_dates) if d >= shock.shock_date), n // 2)
    sx = pad + (shock_idx / max(n - 1, 1)) * span
    nom_y = (h - pad) - 0.90 * y_span
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'role="img" aria-label="Shock Experiment">'
        f'<rect x="{pad}" y="{pad}" width="{span}" height="{y_span}" '
        'fill="#f8fafc" stroke="#cbd5e1"/>'
        f'<line x1="{pad}" y1="{nom_y:.1f}" x2="{w - pad}" y2="{nom_y:.1f}" '
        'stroke="#64748b" stroke-dasharray="4 4"/>'
        f'<line x1="{sx:.1f}" y1="{pad}" x2="{sx:.1f}" y2="{h - pad}" '
        'stroke="#dc2626" stroke-dasharray="3 3"/>'
        f'<polyline fill="none" stroke="#94a3b8" stroke-width="2" '
        f'points="{to_pts(shock.daily_static_cov)}"/>'
        f'<polyline fill="none" stroke="#16a34a" stroke-width="2.4" '
        f'points="{to_pts(shock.daily_aci_cov)}"/>'
        f'<text x="{sx + 5:.1f}" y="{pad + 14}" font-size="11" '
        f'fill="#dc2626">Shock ({shock.shock_date})</text>'
        f'<text x="{pad + 8}" y="{pad + 14}" font-size="11" '
        'fill="#16a34a">Green: ACI | Gray: Static CQR</text>'
        "</svg>"
    )


def write_html_report(
    wf: WalkForwardResult,
    shock: ShockComparisonResult,
    cfg: Settings,
    out_path: Path,
) -> Path:
    """Render a zero-external-asset HTML evaluation report with inline SVGs."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    s = wf.summary
    seg_rows_html = "".join(
        f"<tr><td>{html.escape(r.segment)}</td><td>{r.n}</td>"
        f"<td>{r.coverage:.1%}</td><td>{r.mean_width:.1f}</td><td>{r.winkler:.1f}</td></tr>"
        for r in s.segment_rows
    )
    cfg_json = html.escape(json.dumps(cfg.model_dump(mode="json"), indent=2))
    worst_seg_str = (
        f"{s.worst_segment_coverage:.1%}" if s.worst_segment_coverage is not None else "n/a"
    )

    doc = "\n".join(
        [
            "<!DOCTYPE html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8"/>',
            "<title>Spread-Conformal Evaluation Report</title>",
            "<style>",
            "  body { font-family: system-ui, sans-serif; margin: 24px; color: #0f172a; }",
            "  h1, h2 { color: #1e293b; }",
            "  .grid { display: flex; flex-wrap: wrap; gap: 20px; margin-bottom: 20px; }",
            "  .card { border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px 18px; ",
            "          background: #f8fafc; }",
            "  table { border-collapse: collapse; width: 100%; max-width: 780px; margin: 12px 0; }",
            "  th, td { border: 1px solid #cbd5e1; padding: 6px 10px; text-align: left; ",
            "           font-size: 13px; }",
            "  th { background: #e2e8f0; }",
            "  pre { background: #f1f5f9; padding: 12px; border-radius: 6px; font-size: 12px; }",
            "</style>",
            "</head>",
            "<body>",
            "<h1>Spread-Conformal Evaluation Report</h1>",
            '<div class="grid">',
            f'  <div class="card"><strong>Marginal Coverage</strong><br/>'
            f"{s.marginal_coverage:.1%} (nominal {s.nominal_coverage:.0%})</div>",
            f'  <div class="card"><strong>Answered Coverage / Abstain</strong><br/>'
            f"{s.coverage_on_answered:.1%} / {s.abstention_rate:.1%}</div>",
            f'  <div class="card"><strong>Worst Segment (n &ge; {cfg.n_min_segment})</strong><br/>'
            f"{worst_seg_str}</div>",
            f'  <div class="card"><strong>Avg Interval Width</strong><br/>'
            f"{s.avg_width_bps:.1f} bps</div>",
            f'  <div class="card"><strong>Latency p50 / p95 / p99</strong><br/>'
            f"{s.latency_p50_ms:.2f} / {s.latency_p95_ms:.2f} / "
            f"{s.latency_p99_ms:.2f} ms</div>",
            "</div>",
            "<h2>1. Calibration &amp; Sharpness Plots</h2>",
            '<div class="grid">',
            f'  <div class="card">{_svg_reliability_plot(wf.reliability_bins)}</div>',
            f'  <div class="card">{_svg_liquidity_width_plot(wf)}</div>',
            "</div>",
            "<h2>2. Segment Coverage Breakdown</h2>",
            "<table>",
            "  <thead><tr><th>Segment</th><th>N</th><th>Coverage</th>"
            "<th>Avg Width (bps)</th><th>Winkler Score</th></tr></thead>",
            f"  <tbody>{seg_rows_html}</tbody>",
            "</table>",
            "<h2>3. Baseline Comparison (Out-of-Sample Walk-Forward)</h2>",
            "<table>",
            "  <thead><tr><th>Model</th><th>Spread MAE (bps)</th>"
            "<th>Clean Price MAE</th><th>Notes</th></tr></thead>",
            "  <tbody>",
            f"    <tr><td>Spread-Conformal (Median GBM)</td>"
            f"<td>{s.mae_spread_bps:.2f}</td><td>{s.mae_price:.3f}</td>"
            f"<td>Pinball lo/hi: {s.pinball_lo:.2f} / {s.pinball_hi:.2f}</td></tr>",
            f"    <tr><td>Last-Trade Carry Baseline</td>"
            f"<td>{s.last_trade_mae_spread_bps:.2f}</td>"
            f"<td>{s.last_trade_mae_price:.3f}</td>"
            "<td>Carried spread &lt; asof</td></tr>",
            f"    <tr><td>Matrix Pricing Baseline</td>"
            f"<td>{s.matrix_mae_spread_bps:.2f}</td>"
            f"<td>{s.matrix_mae_price:.3f}</td>"
            "<td>Rating &times; Tenor cell median</td></tr>",
            "  </tbody>",
            "</table>",
            "<h2>4. Regime Shock Experiment (+100 bp Rate + +400 bp Credit Jump)</h2>",
            f"<p>Pre-shock static CQR: <strong>{shock.pre_shock_static_cov:.1%}</strong> &rarr; "
            f"Post-shock static CQR: <strong>{shock.post_shock_static_cov:.1%}</strong> vs. "
            f"Post-shock ACI: <strong>{shock.post_shock_aci_cov:.1%}</strong>.</p>",
            f'<div class="card">{_svg_shock_plot(shock)}</div>',
            "<h2>5. Reproducible Config Snapshot</h2>",
            f"<pre>{cfg_json}</pre>",
            "</body>",
            "</html>",
        ]
    )
    out_path.write_text(doc + "\n", encoding="utf-8")
    return out_path


def write_summary_json(wf: WalkForwardResult, shock: ShockComparisonResult, out_path: Path) -> Path:
    """Write machine-readable evaluation summary JSON alongside the HTML report."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(wf.summary)
    payload["n_folds"] = wf.n_folds
    payload["shock_pre_static_cov"] = shock.pre_shock_static_cov
    payload["shock_post_static_cov"] = shock.post_shock_static_cov
    payload["shock_post_aci_cov"] = shock.post_shock_aci_cov
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out_path
