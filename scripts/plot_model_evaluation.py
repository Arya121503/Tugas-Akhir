#!/usr/bin/env python3
"""
Visualisasi Evaluasi Model C1-C7
Dataset: Tanah & Bangunan
Metrics: R², MAPE, MAE, RMSE
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import os
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# ── Data Evaluasi Model ──────────────────────────────────────────────

models = ['C1\nRandom\nForest', 'C2\nXGBoost', 'C3\nCatBoost',
          'C4\nRF+XGB', 'C5\nRF+Cat', 'C6\nXGB+Cat', 'C7\nVoting\n(All)']

models_short = ['C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7']

# --- Tanah ---
tanah = {
    'R²':   [0.9378, 0.9509, 0.8937, 0.9460, 0.9277, 0.9288, 0.9364],
    'MAPE': [0.0935, 0.1215, 0.3563, 0.0977, 0.2067, 0.2262, 0.1720],
    'MAE':  [9230535.82, 6814245.00, 8910624.43, 7839675.28, 7781733.06, 7437944.75, 7339522.68],
    'RMSE': [40230948.05, 35758035.90, 52603256.02, 37513914.99, 43388066.21, 43063702.85, 40706174.56],
}

# --- Bangunan ---
bangunan = {
    'R²':   [0.9154, 0.9359, 0.9162, 0.9289, 0.9234, 0.9301, 0.9291],
    'MAPE': [0.1598, 0.1346, 0.1326, 0.1414, 0.1351, 0.1289, 0.1330],
    'MAE':  [3488764.35, 2976883.25, 3036057.25, 3126227.04, 3031510.13, 2889187.19, 2961410.40],
    'RMSE': [5527093.58, 4810134.25, 5499878.10, 5066080.45, 5258806.99, 5024580.89, 5058894.57],
}

# ── Style ────────────────────────────────────────────────────────────

plt.rcParams.update({
    'font.family': 'sans-serif',
    'font.sans-serif': ['Segoe UI', 'Arial', 'DejaVu Sans'],
    'font.size': 11,
    'axes.titlesize': 14,
    'axes.titleweight': 'bold',
    'axes.labelsize': 12,
    'figure.facecolor': '#0f172a',
    'axes.facecolor': '#1e293b',
    'text.color': '#e2e8f0',
    'axes.edgecolor': '#334155',
    'axes.labelcolor': '#cbd5e1',
    'xtick.color': '#94a3b8',
    'ytick.color': '#94a3b8',
    'grid.color': '#334155',
    'grid.alpha': 0.5,
})

COLOR_TANAH = '#38bdf8'      # sky-400
COLOR_BANGUNAN = '#f472b6'   # pink-400
COLOR_TANAH_EDGE = '#0ea5e9'
COLOR_BANGUNAN_EDGE = '#ec4899'
HIGHLIGHT_BEST = '#4ade80'   # green-400

output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'charts')
os.makedirs(output_dir, exist_ok=True)


def annotate_bars(ax, bars, fmt='{:.4f}', fontsize=8, offset=0):
    """Add value labels on top of bars."""
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + offset,
                fmt.format(h), ha='center', va='bottom',
                fontsize=fontsize, color='#e2e8f0', fontweight='bold')


def format_rupiah(x, _):
    """Format number as millions (Juta)."""
    return f'{x / 1e6:.1f} Jt'


# ═══════════════════════════════════════════════════════════════════
# CHART 1 — R² Score Comparison (Grouped Bar)
# ═══════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(14, 7))
x = np.arange(len(models_short))
w = 0.35

bars1 = ax.bar(x - w/2, tanah['R²'], w, label='Tanah',
               color=COLOR_TANAH, edgecolor=COLOR_TANAH_EDGE, linewidth=0.8, alpha=0.9)
bars2 = ax.bar(x + w/2, bangunan['R²'], w, label='Bangunan',
               color=COLOR_BANGUNAN, edgecolor=COLOR_BANGUNAN_EDGE, linewidth=0.8, alpha=0.9)

# Highlight best
best_tanah_r2 = np.argmax(tanah['R²'])
best_bang_r2 = np.argmax(bangunan['R²'])
bars1[best_tanah_r2].set_edgecolor(HIGHLIGHT_BEST)
bars1[best_tanah_r2].set_linewidth(2.5)
bars2[best_bang_r2].set_edgecolor(HIGHLIGHT_BEST)
bars2[best_bang_r2].set_linewidth(2.5)

annotate_bars(ax, bars1, fmt='{:.4f}', fontsize=8, offset=0.001)
annotate_bars(ax, bars2, fmt='{:.4f}', fontsize=8, offset=0.001)

ax.set_ylabel('R² Score')
ax.set_title('Perbandingan R² Score — Model C1–C7', pad=15)
ax.set_xticks(x)
ax.set_xticklabels(models, fontsize=9)
ax.set_ylim(0.85, 0.97)
ax.legend(loc='lower right', framealpha=0.8, facecolor='#1e293b', edgecolor='#475569')
ax.grid(axis='y', linestyle='--')
ax.axhline(y=0.93, color='#fbbf24', linestyle=':', alpha=0.5, label='Threshold 0.93')

fig.tight_layout()
path1 = os.path.join(output_dir, 'eval_r2_comparison.png')
fig.savefig(path1, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path1}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 2 — MAPE Comparison (Grouped Bar)
# ═══════════════════════════════════════════════════════════════════
fig, ax = plt.subplots(figsize=(14, 7))

# Convert to percentage
tanah_mape_pct = [v * 100 for v in tanah['MAPE']]
bang_mape_pct = [v * 100 for v in bangunan['MAPE']]

bars1 = ax.bar(x - w/2, tanah_mape_pct, w, label='Tanah',
               color=COLOR_TANAH, edgecolor=COLOR_TANAH_EDGE, linewidth=0.8, alpha=0.9)
bars2 = ax.bar(x + w/2, bang_mape_pct, w, label='Bangunan',
               color=COLOR_BANGUNAN, edgecolor=COLOR_BANGUNAN_EDGE, linewidth=0.8, alpha=0.9)

# Highlight best (lowest MAPE)
best_tanah_mape = np.argmin(tanah['MAPE'])
best_bang_mape = np.argmin(bangunan['MAPE'])
bars1[best_tanah_mape].set_edgecolor(HIGHLIGHT_BEST)
bars1[best_tanah_mape].set_linewidth(2.5)
bars2[best_bang_mape].set_edgecolor(HIGHLIGHT_BEST)
bars2[best_bang_mape].set_linewidth(2.5)

annotate_bars(ax, bars1, fmt='{:.2f}%', fontsize=8, offset=0.3)
annotate_bars(ax, bars2, fmt='{:.2f}%', fontsize=8, offset=0.3)

ax.set_ylabel('MAPE (%)')
ax.set_title('Perbandingan MAPE (%) — Model C1–C7', pad=15)
ax.set_xticks(x)
ax.set_xticklabels(models, fontsize=9)
ax.legend(loc='upper right', framealpha=0.8, facecolor='#1e293b', edgecolor='#475569')
ax.grid(axis='y', linestyle='--')

fig.tight_layout()
path2 = os.path.join(output_dir, 'eval_mape_comparison.png')
fig.savefig(path2, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path2}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 3 — MAE Comparison (Grouped Bar)
# ═══════════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

# Tanah MAE
bars_t = ax1.bar(x, tanah['MAE'], 0.6, color=COLOR_TANAH,
                 edgecolor=COLOR_TANAH_EDGE, linewidth=0.8, alpha=0.9)
best_t_mae = np.argmin(tanah['MAE'])
bars_t[best_t_mae].set_edgecolor(HIGHLIGHT_BEST)
bars_t[best_t_mae].set_linewidth(2.5)
for bar in bars_t:
    h = bar.get_height()
    ax1.text(bar.get_x() + bar.get_width()/2, h + 200000,
             f'Rp {h/1e6:.1f} Jt', ha='center', va='bottom',
             fontsize=8, color='#e2e8f0', fontweight='bold')

ax1.set_title('MAE — Dataset Tanah', pad=12)
ax1.set_ylabel('MAE (Rp)')
ax1.set_xticks(x)
ax1.set_xticklabels(models, fontsize=8)
ax1.yaxis.set_major_formatter(mticker.FuncFormatter(format_rupiah))
ax1.grid(axis='y', linestyle='--')

# Bangunan MAE
bars_b = ax2.bar(x, bangunan['MAE'], 0.6, color=COLOR_BANGUNAN,
                 edgecolor=COLOR_BANGUNAN_EDGE, linewidth=0.8, alpha=0.9)
best_b_mae = np.argmin(bangunan['MAE'])
bars_b[best_b_mae].set_edgecolor(HIGHLIGHT_BEST)
bars_b[best_b_mae].set_linewidth(2.5)
for bar in bars_b:
    h = bar.get_height()
    ax2.text(bar.get_x() + bar.get_width()/2, h + 30000,
             f'Rp {h/1e6:.1f} Jt', ha='center', va='bottom',
             fontsize=8, color='#e2e8f0', fontweight='bold')

ax2.set_title('MAE — Dataset Bangunan', pad=12)
ax2.set_ylabel('MAE (Rp)')
ax2.set_xticks(x)
ax2.set_xticklabels(models, fontsize=8)
ax2.yaxis.set_major_formatter(mticker.FuncFormatter(format_rupiah))
ax2.grid(axis='y', linestyle='--')

fig.suptitle('Perbandingan MAE — Model C1–C7', fontsize=16, fontweight='bold', y=1.02, color='#e2e8f0')
fig.tight_layout()
path3 = os.path.join(output_dir, 'eval_mae_comparison.png')
fig.savefig(path3, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path3}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 4 — RMSE Comparison (Grouped Bar)
# ═══════════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))

# Tanah RMSE
bars_t = ax1.bar(x, tanah['RMSE'], 0.6, color=COLOR_TANAH,
                 edgecolor=COLOR_TANAH_EDGE, linewidth=0.8, alpha=0.9)
best_t_rmse = np.argmin(tanah['RMSE'])
bars_t[best_t_rmse].set_edgecolor(HIGHLIGHT_BEST)
bars_t[best_t_rmse].set_linewidth(2.5)
for bar in bars_t:
    h = bar.get_height()
    ax1.text(bar.get_x() + bar.get_width()/2, h + 500000,
             f'Rp {h/1e6:.1f} Jt', ha='center', va='bottom',
             fontsize=8, color='#e2e8f0', fontweight='bold')

ax1.set_title('RMSE — Dataset Tanah', pad=12)
ax1.set_ylabel('RMSE (Rp)')
ax1.set_xticks(x)
ax1.set_xticklabels(models, fontsize=8)
ax1.yaxis.set_major_formatter(mticker.FuncFormatter(format_rupiah))
ax1.grid(axis='y', linestyle='--')

# Bangunan RMSE
bars_b = ax2.bar(x, bangunan['RMSE'], 0.6, color=COLOR_BANGUNAN,
                 edgecolor=COLOR_BANGUNAN_EDGE, linewidth=0.8, alpha=0.9)
best_b_rmse = np.argmin(bangunan['RMSE'])
bars_b[best_b_rmse].set_edgecolor(HIGHLIGHT_BEST)
bars_b[best_b_rmse].set_linewidth(2.5)
for bar in bars_b:
    h = bar.get_height()
    ax2.text(bar.get_x() + bar.get_width()/2, h + 50000,
             f'Rp {h/1e6:.1f} Jt', ha='center', va='bottom',
             fontsize=8, color='#e2e8f0', fontweight='bold')

ax2.set_title('RMSE — Dataset Bangunan', pad=12)
ax2.set_ylabel('RMSE (Rp)')
ax2.set_xticks(x)
ax2.set_xticklabels(models, fontsize=8)
ax2.yaxis.set_major_formatter(mticker.FuncFormatter(format_rupiah))
ax2.grid(axis='y', linestyle='--')

fig.suptitle('Perbandingan RMSE — Model C1–C7', fontsize=16, fontweight='bold', y=1.02, color='#e2e8f0')
fig.tight_layout()
path4 = os.path.join(output_dir, 'eval_rmse_comparison.png')
fig.savefig(path4, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path4}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 5 — Radar / Spider Chart (All Metrics, Normalized)
# ═══════════════════════════════════════════════════════════════════
def make_radar(dataset_name, data, color, ax):
    """Create a radar chart for a single dataset."""
    categories = ['R²', '1-MAPE', '1-MAE\n(norm)', '1-RMSE\n(norm)']
    N = len(categories)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()
    angles += angles[:1]

    # Normalize: higher is better
    r2_vals = data['R²']
    mape_vals = [1 - v for v in data['MAPE']]  # invert: lower MAPE = better
    mae_norm = [1 - (v - min(data['MAE'])) / (max(data['MAE']) - min(data['MAE'])) for v in data['MAE']]
    rmse_norm = [1 - (v - min(data['RMSE'])) / (max(data['RMSE']) - min(data['RMSE'])) for v in data['RMSE']]

    colors_radar = ['#f87171', '#fb923c', '#fbbf24', '#4ade80', '#38bdf8', '#a78bfa', '#f472b6']

    for i, model in enumerate(models_short):
        values = [r2_vals[i], mape_vals[i], mae_norm[i], rmse_norm[i]]
        values += values[:1]
        ax.plot(angles, values, 'o-', linewidth=1.5, label=model,
                color=colors_radar[i], markersize=4, alpha=0.85)
        ax.fill(angles, values, alpha=0.05, color=colors_radar[i])

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(categories, fontsize=9, color='#cbd5e1')
    ax.set_ylim(0, 1.05)
    ax.set_title(f'Radar — {dataset_name}', pad=20, fontsize=13, fontweight='bold', color='#e2e8f0')
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=8,
              framealpha=0.8, facecolor='#1e293b', edgecolor='#475569', labelcolor='#e2e8f0')
    ax.set_facecolor('#1e293b')
    ax.tick_params(colors='#94a3b8')
    for spine in ax.spines.values():
        spine.set_color('#475569')


fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8), subplot_kw=dict(polar=True))
fig.patch.set_facecolor('#0f172a')
make_radar('Tanah', tanah, COLOR_TANAH, ax1)
make_radar('Bangunan', bangunan, COLOR_BANGUNAN, ax2)
fig.suptitle('Radar Chart — Performa Model C1–C7 (Normalized)', fontsize=16,
             fontweight='bold', y=1.02, color='#e2e8f0')
fig.tight_layout()
path5 = os.path.join(output_dir, 'eval_radar_comparison.png')
fig.savefig(path5, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path5}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 6 — Heatmap Summary
# ═══════════════════════════════════════════════════════════════════
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

def make_heatmap(ax, data, title, metric_labels):
    matrix = np.array([data['R²'],
                       [v * 100 for v in data['MAPE']],
                       [v / 1e6 for v in data['MAE']],
                       [v / 1e6 for v in data['RMSE']]])

    im = ax.imshow(matrix, cmap='RdYlGn_r', aspect='auto')

    ax.set_xticks(np.arange(len(models_short)))
    ax.set_yticks(np.arange(len(metric_labels)))
    ax.set_xticklabels(models_short, fontsize=10, color='#cbd5e1')
    ax.set_yticklabels(metric_labels, fontsize=10, color='#cbd5e1')

    # R² row should use different colormap direction (higher=better)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            if i == 0:
                fmt = f'{val:.4f}'
            elif i == 1:
                fmt = f'{val:.2f}%'
            else:
                fmt = f'{val:.1f}Jt'
            ax.text(j, i, fmt, ha='center', va='center', fontsize=8,
                    color='white', fontweight='bold')

    ax.set_title(title, pad=12, fontweight='bold', color='#e2e8f0')
    return im

metric_labels = ['R²', 'MAPE (%)', 'MAE (Jt Rp)', 'RMSE (Jt Rp)']
make_heatmap(ax1, tanah, 'Dataset Tanah', metric_labels)
make_heatmap(ax2, bangunan, 'Dataset Bangunan', metric_labels)

fig.suptitle('Heatmap Evaluasi Model C1–C7', fontsize=16, fontweight='bold', y=1.02, color='#e2e8f0')
fig.tight_layout()
path6 = os.path.join(output_dir, 'eval_heatmap_summary.png')
fig.savefig(path6, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path6}')
plt.close(fig)


# ═══════════════════════════════════════════════════════════════════
# CHART 7 — Combined 4-Metric Dashboard
# ═══════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(2, 2, figsize=(18, 12))

metrics = [
    ('R²', tanah['R²'], bangunan['R²'], '{:.4f}', True, 0.001),
    ('MAPE (%)', [v*100 for v in tanah['MAPE']], [v*100 for v in bangunan['MAPE']], '{:.2f}%', False, 0.3),
    ('MAE (Rp)', tanah['MAE'], bangunan['MAE'], None, False, None),
    ('RMSE (Rp)', tanah['RMSE'], bangunan['RMSE'], None, False, None),
]

for idx, (title, t_data, b_data, fmt, higher_better, offset) in enumerate(metrics):
    ax = axes[idx // 2][idx % 2]

    bars1 = ax.bar(x - w/2, t_data, w, label='Tanah',
                   color=COLOR_TANAH, edgecolor=COLOR_TANAH_EDGE, linewidth=0.8, alpha=0.9)
    bars2 = ax.bar(x + w/2, b_data, w, label='Bangunan',
                   color=COLOR_BANGUNAN, edgecolor=COLOR_BANGUNAN_EDGE, linewidth=0.8, alpha=0.9)

    # Highlight best
    if higher_better:
        best_t = np.argmax(t_data)
        best_b = np.argmax(b_data)
    else:
        best_t = np.argmin(t_data)
        best_b = np.argmin(b_data)

    bars1[best_t].set_edgecolor(HIGHLIGHT_BEST)
    bars1[best_t].set_linewidth(2.5)
    bars2[best_b].set_edgecolor(HIGHLIGHT_BEST)
    bars2[best_b].set_linewidth(2.5)

    if fmt:
        annotate_bars(ax, bars1, fmt=fmt, fontsize=7, offset=offset)
        annotate_bars(ax, bars2, fmt=fmt, fontsize=7, offset=offset)
    else:
        for bar in bars1:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, h * 1.01,
                    f'{h/1e6:.1f}Jt', ha='center', va='bottom',
                    fontsize=7, color='#e2e8f0', fontweight='bold')
        for bar in bars2:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, h * 1.01,
                    f'{h/1e6:.1f}Jt', ha='center', va='bottom',
                    fontsize=7, color='#e2e8f0', fontweight='bold')

    ax.set_title(title, pad=10)
    ax.set_xticks(x)
    ax.set_xticklabels(models_short, fontsize=9)
    ax.legend(loc='best', fontsize=8, framealpha=0.8, facecolor='#1e293b', edgecolor='#475569')
    ax.grid(axis='y', linestyle='--')

    if title in ['MAE (Rp)', 'RMSE (Rp)']:
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(format_rupiah))

fig.suptitle('Dashboard Evaluasi Model C1–C7 — Tanah & Bangunan',
             fontsize=18, fontweight='bold', y=1.01, color='#e2e8f0')
fig.tight_layout()
path7 = os.path.join(output_dir, 'eval_dashboard_all.png')
fig.savefig(path7, dpi=180, bbox_inches='tight')
print(f'[OK] Saved: {path7}')
plt.close(fig)


print('\n' + '='*60)
print('Semua grafik evaluasi model berhasil dibuat!')
print(f'Output directory: {output_dir}')
print('='*60)
