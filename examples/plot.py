"""Regenerate the two synthetic figures beside this file with Matplotlib."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

folder = Path(__file__).resolve().parent / "figures"
folder.mkdir(exist_ok=True)
matplotlib.rcParams.update({
    "font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#82929d", "axes.labelcolor": "#172d42", "pdf.fonttype": 42,
    "xtick.color": "#344b5e", "ytick.color": "#344b5e", "lines.linewidth": 1.65,
})
t = np.linspace(0, 6, 2401)
rate = .35
w = 2 * np.pi
env = 4 * np.exp(-rate * t)
x = env * np.cos(w * t)
v = -rate * x - w * env * np.sin(w * t)
ink, teal, copper = "#172d42", "#006f71", "#b34b24"

fig, ax = plt.subplots(figsize=(6.3, 2.08), constrained_layout=True)
ax.set(xlim=(0, 6), ylim=(-4.5, 4.5), yticks=range(-4, 5, 2),
       xlabel="Time (s)", ylabel="Displacement (cm)")
ax.grid(axis="y", color="#d9e3e5", linewidth=.6)
ax.fill_between(t, -env, env, color="#e9f4f2")
for y in [env, -env]:
    ax.plot(t, y, color=teal, linestyle=(0, (4, 3)), linewidth=1.1)
ax.plot(t, x, color=ink)
ax.scatter([2], [x[800]], s=24, zorder=4, color=copper)
ax.annotate(f"{x[800]:.2f} cm", xy=(2, x[800]), xytext=(2.6, 3.05), color=copper,
            arrowprops=dict(arrowstyle="-", color=copper))
fig.savefig(folder / "displacement.png", dpi=360)
plt.close(fig)

fig, ax = plt.subplots(figsize=(5.8, 2.18), constrained_layout=True)
ax.set(xlim=(-4, 4.5), ylim=(-25, 25), yticks=range(-20, 21, 10),
       xlabel="Displacement (cm)", ylabel="Velocity (cm/s)")
ax.grid(color="#dae2e6", linewidth=.6)
ax.plot(x, v, color=teal)
ax.scatter(x[400::400], v[400::400], color=copper, s=19, zorder=3,
           edgecolors="white", linewidths=.5)
ax.scatter(x[0], v[0], color=ink, marker="D", s=24, zorder=3)
ax.annotate("Start", xy=(x[0], v[0]), xytext=(3.45, 5.5), color=ink)
fig.savefig(folder / "phase.pdf", metadata={"CreationDate": None})
plt.close(fig)
