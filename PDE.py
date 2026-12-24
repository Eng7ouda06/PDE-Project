"""
Traffic flow on a one-dimensional road
======================================
LWR model with the Greenshields speed-density law:

    rho_t + d/dx [ vf * rho * (1 - rho / rho_max) ] = 0

solved with a first-order Godunov finite-volume scheme (supply/demand form,
proposal Sections 3.3 and 4.6). The time step satisfies the CFL condition
vf * dt / dx <= 1 (Section 4.7).

Running this file produces, in the ./figures folder:
  0_fundamental_diagram.png   speed-density and flow-density curves
  <scenario>_spacetime.png    space-time density map + vehicle trajectories
  <scenario>_snapshots.png    density and speed along the road at several times
  <scenario>.gif              animation of the road and the density profile
and prints a table that compares the shock speeds measured in the simulation
with the Rankine-Hugoniot predictions.

Scenarios (proposal Section 3.4):
  1. normal      - low density, a platoon of cars travels forward and spreads
  2. increasing  - ring road at three densities: a small disturbance moves
                   forward, stands still, or moves BACKWARD (phantom jam)
  3. braking     - a red light stops traffic for 3 minutes: a shockwave grows
                   backward, then dissolves after the release
  4. closure     - two of three lanes closed between 6 and 7 km: a queue forms
                   and grows upstream
"""

import os

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

# ----------------------------------------------------------------------------
# Parameters (units: km, hours, vehicles)
# ----------------------------------------------------------------------------
VF = 100.0          # free-flow speed            [km/h]
RHO_MAX = 150.0     # jam density, 3 lanes       [veh/km]
L = 10.0            # road length                [km]
N = 400             # number of cells
DX = L / N          # cell length                [km]
X = (np.arange(N) + 0.5) * DX          # cell centres
XI = np.arange(N + 1) * DX             # cell interfaces
CFL = 0.9
DT = CFL * DX / VF  # time step                  [h]  (about 0.8 s)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
CMAP = "RdYlGn_r"   # green = free flow, red = jammed
GIF_FPS = 15
_live_animations = []  # keeps each FuncAnimation alive until its window closes


# ----------------------------------------------------------------------------
# Model: Greenshields law and Godunov flux
# ----------------------------------------------------------------------------
def flux(rho, rm):
    """q = rho * v(rho) = vf * rho * (1 - rho / rho_max)"""
    return VF * rho * (1.0 - rho / rm)


def speed(rho, rm):
    """v(rho) = vf * (1 - rho / rho_max)"""
    return VF * (1.0 - rho / rm)


def demand(rho, rm):
    """D(u) = q(min(u, rho_c)): the most a cell can send downstream."""
    return flux(np.minimum(rho, rm / 2), rm)


def supply(rho, rm):
    """S(w) = q(max(w, rho_c)): the most a cell can receive from upstream."""
    return flux(np.maximum(rho, rm / 2), rm)


def godunov_flux(rho_left, rm_left, rho_right, rm_right):
    """F(u, w) = min{D(u), S(w)}  (proposal eq. 19-20).
    Using each cell's own rho_max makes this also valid for a lane closure."""
    return np.minimum(demand(rho_left, rm_left), supply(rho_right, rm_right))


def wave_speed(rho, rm=RHO_MAX):
    """Characteristic speed c(rho) = q'(rho) = vf (1 - 2 rho / rho_max)."""
    return VF * (1.0 - 2.0 * rho / rm)


def rh_speed(rho1, rho2, rm=RHO_MAX):
    """Rankine-Hugoniot shock speed s = (q2 - q1) / (rho2 - rho1)."""
    return (flux(rho2, rm) - flux(rho1, rm)) / (rho2 - rho1)


# ----------------------------------------------------------------------------
# Solver
# ----------------------------------------------------------------------------
def simulate(rho0, T, rm=None, inflow=None, periodic=False, blocked=None,
             n_frames=120, veh_per_dot=5.0):
    """Advance the LWR equation from rho0 up to time T [h].

    rm        rho_max in every cell (array); defaults to RHO_MAX everywhere
    inflow    function t -> density of the traffic arriving at x = 0
    periodic  ring road (what leaves at x = L re-enters at x = 0)
    blocked   function t -> interface index with zero flux (red light) or None
    Each 'car' dot drawn in the plots stands for `veh_per_dot` vehicles and
    moves with the local speed v(rho), so the dot spacing shows the density.
    """
    rm = np.full(N, RHO_MAX) if rm is None else rm
    rho = rho0.astype(float).copy()
    nsteps = int(np.ceil(T / DT))
    save_every = max(1, nsteps // n_frames)

    # place dots so that each one holds the same number of vehicles
    cum = np.concatenate([[0.0], np.cumsum(rho * DX)])
    cars = np.interp(np.arange(veh_per_dot / 2, cum[-1], veh_per_dot), cum, XI)
    ids = np.arange(len(cars))
    next_id = len(cars)
    entered = 0.0

    frames_t, frames_rho, frames_cars = [], [], []
    mass = []

    for n in range(nsteps + 1):
        t = n * DT
        v_cells = speed(rho, rm)
        if n % save_every == 0 or n == nsteps:
            frames_t.append(t)
            frames_rho.append(rho.copy())
            v_cars = np.interp(cars, X, v_cells)
            frames_cars.append((ids.copy(), cars.copy(), v_cars))
            mass.append(rho.sum() * DX)
        if n == nsteps:
            break

        # ---- numerical fluxes at the N+1 interfaces --------------------------
        F = np.empty(N + 1)
        F[1:-1] = godunov_flux(rho[:-1], rm[:-1], rho[1:], rm[1:])
        if periodic:
            F[0] = F[-1] = godunov_flux(rho[-1], rm[-1], rho[0], rm[0])
        else:
            F[0] = godunov_flux(inflow(t), rm[0], rho[0], rm[0])  # q(0,t)
            F[-1] = demand(rho[-1], rm[-1])                       # free exit
        j_block = blocked(t) if blocked else None
        if j_block is not None:
            F[j_block] = 0.0

        # ---- conservative update (eq. 9) -------------------------------------
        rho = rho - DT / DX * (F[1:] - F[:-1])

        # ---- move the car dots -----------------------------------------------
        new = cars + DT * np.interp(cars, X, v_cells)
        if j_block is not None:                      # nobody runs the red light
            xb = XI[j_block]
            stop = (cars < xb) & (new >= xb)
            new[stop] = xb - 1e-4
        cars = new
        if periodic:
            cars %= L
        else:
            keep = cars < L
            cars, ids = cars[keep], ids[keep]
            entered += F[0] * DT
            while entered >= veh_per_dot:            # new arrivals at x = 0
                entered -= veh_per_dot
                cars = np.append(cars, 0.0)
                ids = np.append(ids, next_id)
                next_id += 1
        order = np.argsort(cars)
        cars, ids = cars[order], ids[order]

    return dict(t=np.array(frames_t), rho=np.array(frames_rho),
                cars=frames_cars, rm=rm, periodic=periodic, blocked=blocked,
                mass=np.array(mass))


# ----------------------------------------------------------------------------
# Measurements
# ----------------------------------------------------------------------------
def track_front(res, level, x_lo, x_hi, t_lo, t_hi):
    """Position of the upstream edge of the region where rho > level, found by
    searching from x_lo towards x_hi. Returns fitted speed [km/h], times, xs."""
    inside = (X >= x_lo) & (X <= x_hi)
    ts, xs = [], []
    for t, r in zip(res["t"], res["rho"]):
        if not (t_lo <= t <= t_hi):
            continue
        above = np.where(inside & (r > level))[0]
        if len(above) == 0 or above[0] == 0:
            continue
        i = above[0]
        x = X[i - 1] + (level - r[i - 1]) / (r[i] - r[i - 1]) * DX
        ts.append(t)
        xs.append(x)
    ts, xs = np.array(ts), np.array(xs)
    return np.polyfit(ts, xs, 1)[0], ts, xs


def track_centroid(res, background):
    """Centre of the extra vehicles of a small bump on a ring road."""
    ts, xs = [], []
    x_prev = None
    for t, r in zip(res["t"], res["rho"]):
        w = np.clip(r - background, 0, None)
        ang = 2 * np.pi * X / L                      # circular mean (ring road)
        x = (np.arctan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum())
             % (2 * np.pi)) * L / (2 * np.pi)
        if x_prev is not None:                       # unwrap
            x += L * np.round((x_prev - x) / L)
        ts.append(t)
        xs.append(x)
        x_prev = x
    ts, xs = np.array(ts), np.array(xs)
    return np.polyfit(ts, xs, 1)[0], ts, xs


# ----------------------------------------------------------------------------
# Plotting
# ----------------------------------------------------------------------------
def trajectories(res, max_lines=70):
    tr = {}
    for t, (ids, xs, _) in zip(res["t"], res["cars"]):
        for i, x in zip(ids, xs):
            tr.setdefault(i, ([], []))
            tr[i][0].append(t * 60)
            tr[i][1].append(x)
    keys = sorted(tr)
    out = []
    for k in keys[::max(1, len(keys) // max_lines)]:
        t, x = np.array(tr[k][0], float), np.array(tr[k][1])
        if res["periodic"]:                      # break the line at the wrap
            jumps = np.where(np.diff(x) < -L / 2)[0] + 1
            t, x = np.insert(t, jumps, np.nan), np.insert(x, jumps, np.nan)
        out.append((t, x))
    return out


def spacetime(ax, res, title, vmax=RHO_MAX):
    tm = res["t"] * 60
    im = ax.imshow(res["rho"].T, origin="lower", aspect="auto", cmap=CMAP,
                   extent=[tm[0], tm[-1], 0, L], vmin=0, vmax=vmax,
                   interpolation="bilinear")
    for t, x in trajectories(res):
        ax.plot(t, x, color="k", lw=0.5, alpha=0.55)
    ax.set_xlim(tm[0], tm[-1])
    ax.set_ylim(0, L)
    ax.set_xlabel("time  [min]")
    ax.set_ylabel("position along road  [km]")
    ax.set_title(title, fontsize=11)
    return im


def snapshots(res, name, title, times_min, extra=None):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
    colors = plt.cm.viridis(np.linspace(0, 0.9, len(times_min)))
    for tmin, c in zip(times_min, colors):
        k = np.argmin(np.abs(res["t"] * 60 - tmin))
        r = res["rho"][k]
        a1.plot(X, r, color=c, lw=2, label=f"t = {res['t'][k]*60:.1f} min")
        a2.plot(X, speed(r, res["rm"]), color=c, lw=2)
    a1.plot(X, res["rm"], "k--", lw=1, label=r"$\rho_{max}(x)$")
    a1.plot(X, res["rm"] / 2, "k:", lw=1, label=r"$\rho_c = \rho_{max}/2$")
    a1.set_ylabel(r"density $\rho$  [veh/km]")
    a1.set_ylim(0, RHO_MAX * 1.05)
    a1.legend(fontsize=8, ncol=2, loc="upper left")
    a2.set_ylabel("speed $v$  [km/h]")
    a2.set_ylim(0, VF * 1.05)
    a2.set_xlabel("position along road  [km]")
    for a in (a1, a2):
        a.grid(alpha=0.3)
        if extra:
            extra(a)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, f"{name}_snapshots.png"), dpi=130)


def animate(res, name, title, closure=None, light_x=None):
    """Top: the road with car dots coloured by speed. Bottom: rho(x, t)."""
    fig, (ar, ad) = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True,
                                 gridspec_kw=dict(height_ratios=[1, 2.2]))
    ar.set_facecolor("#3a3a3a")
    ar.set_ylim(-0.6, 2.6)
    ar.set_yticks([])
    for y in (0.5, 1.5):
        ar.axhline(y, color="w", ls=(0, (6, 6)), lw=0.8)
    if closure:
        for y0 in (-0.6, 1.5):
            ar.add_patch(plt.Rectangle((closure[0], y0), closure[1] - closure[0],
                                       1.1, color="#f39c12", alpha=0.8, zorder=3))
        ad.axvspan(*closure, color="#f39c12", alpha=0.2, label="lane closure")
    light = ar.axvline(light_x, color="red", lw=4, zorder=4) if light_x else None
    sc = ar.scatter([], [], c=[], cmap=CMAP, vmin=0, vmax=VF, s=14,
                    zorder=5, edgecolors="none")
    sc.set_cmap(plt.cm.RdYlGn)
    ar.set_title(title, fontsize=11)

    (line,) = ad.plot([], [], color="#c0392b", lw=2, label=r"density $\rho(x,t)$")
    ad.plot(X, res["rm"], "k--", lw=1, label=r"$\rho_{max}$")
    ad.plot(X, res["rm"] / 2, "k:", lw=1, label=r"$\rho_c$ (max flow)")
    fill = [ad.fill_between(X, 0, res["rho"][0], color="#e74c3c", alpha=0.25)]
    ad.set_xlim(0, L)
    ad.set_ylim(0, RHO_MAX * 1.08)
    ad.set_xlabel("position along road  [km]")
    ad.set_ylabel("density  [veh/km]")
    ad.legend(loc="upper left", fontsize=8, ncol=4)
    ad.grid(alpha=0.3)
    stamp = ad.text(0.99, 0.95, "", transform=ad.transAxes, ha="right",
                    va="top", fontsize=11, family="monospace")
    cb = fig.colorbar(sc, ax=[ar, ad], pad=0.01, fraction=0.03)
    cb.set_label("car speed [km/h]")

    def draw(k):
        ids, xs, vs = res["cars"][k]
        lane = ids % 3
        if closure:
            lane = np.where((xs >= closure[0]) & (xs <= closure[1]), 1, lane)
        sc.set_offsets(np.column_stack([xs, lane]))
        sc.set_array(vs)
        r = res["rho"][k]
        line.set_data(X, r)
        fill[0].remove()
        fill[0] = ad.fill_between(X, 0, r, color="#e74c3c", alpha=0.25)
        t = res["t"][k]
        if light is not None:
            red = res["blocked"](t) is not None
            light.set_color("red" if red else "limegreen")
        stamp.set_text(f"t = {t*60:5.2f} min")
        return sc, line

    ani = FuncAnimation(fig, draw, frames=len(res["t"]), blit=False,
                        interval=1000 / GIF_FPS, repeat=True)
    ani.save(os.path.join(OUT, f"{name}.gif"),
             writer=PillowWriter(fps=GIF_FPS), dpi=72)
    _live_animations.append(ani)
    fig.canvas.mpl_connect("close_event",
                           lambda event: _live_animations.remove(ani))
    plt.show()  # only this figure is open here; returns when it is closed


def bump(center, width, amp):
    return amp * np.exp(-((X - center) / width) ** 2)


# ----------------------------------------------------------------------------
# Scenarios
# ----------------------------------------------------------------------------
def fundamental_diagram(ring_states):
    r = np.linspace(0, RHO_MAX, 300)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2))
    a1.plot(r, speed(r, RHO_MAX), lw=2.5, color="#2c7fb8")
    a1.set_xlabel(r"density $\rho$  [veh/km]")
    a1.set_ylabel("speed $v$  [km/h]")
    a1.set_title(r"Greenshields: $v=v_f(1-\rho/\rho_{max})$")
    a2.plot(r, flux(r, RHO_MAX), lw=2.5, color="#2c7fb8")
    rc, qm = RHO_MAX / 2, VF * RHO_MAX / 4
    a2.axvspan(0, rc, color="green", alpha=0.08)
    a2.axvspan(rc, RHO_MAX, color="red", alpha=0.08)
    a2.text(rc / 2, qm * 0.15, "FREE FLOW\nwaves move forward\n$c(\\rho)>0$",
            ha="center", fontsize=9)
    a2.text(rc * 1.5, qm * 0.15, "CONGESTED\nwaves move backward\n$c(\\rho)<0$",
            ha="center", fontsize=9)
    a2.plot(rc, qm, "ko")
    a2.annotate(rf"capacity $q_{{max}}={qm:.0f}$ veh/h at $\rho_c={rc:.0f}$",
                (rc, qm), (rc - 45, qm * 1.08), fontsize=9)
    for rho0, c in ring_states:
        a1.plot(rho0, speed(rho0, RHO_MAX), "o", color=c, ms=9)
        a2.plot(rho0, flux(rho0, RHO_MAX), "o", color=c, ms=9)
    a2.set_ylim(0, qm * 1.2)
    a2.set_xlabel(r"density $\rho$  [veh/km]")
    a2.set_ylabel("flow $q$  [veh/h]")
    a2.set_title(r"Flow $q=\rho v$ (slope of curve = wave speed $c$)")
    for a in (a1, a2):
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "0_fundamental_diagram.png"), dpi=130)
    plt.show()


def scenario_normal(report):
    rho_b, amp = 20.0, 30.0
    rho0 = rho_b + bump(2.0, 0.5, amp)
    res = simulate(rho0, T=6 / 60, inflow=lambda t: rho_b)
    animate(res, "1_normal", "Scenario 1 - normal traffic (low density)")
    fp = np.gradient(rho0, DX).max()
    tb = RHO_MAX / (2 * VF * fp)                         # eq. (16)
    report.append(("1 normal: breaking time of platoon tail (eq. 16)",
                   f"{tb*60:.2f} min", "-"))
    fig, ax = plt.subplots(figsize=(9, 5))
    im = spacetime(ax, res, "Scenario 1 - normal traffic: a platoon travels "
                   "forward at almost free-flow speed", vmax=80)
    ax.axvline(tb * 60, color="w", ls="--", lw=1)
    ax.text(tb * 60, 0.3, f" shock forms at $t_b$={tb*60:.1f} min", color="w")
    fig.colorbar(im, label="density [veh/km]")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "1_normal_spacetime.png"), dpi=130)
    snapshots(res, "1_normal", "Scenario 1 - normal flow: the platoon moves "
              "forward and spreads out", [0, 1.5, 3, 4.5, 6])
    plt.show()


def scenario_increasing(report):
    states = [(30.0, "#1a9850"), (75.0, "#fdae61"), (110.0, "#d73027")]
    runs = [simulate(rho_b + bump(5.0, 0.4, 6.0), T=4 / 60, periodic=True)
            for rho_b, _ in states]
    animate(runs[-1], "2_phantom_jam", "Scenario 2 - dense ring road "
            "(110 veh/km): the jam moves BACKWARD while cars move forward")
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharey=True)
    for ax, (rho_b, c), res in zip(axes, states, runs):
        s, _, _ = track_centroid(res, rho_b)
        pred = wave_speed(rho_b)
        report.append((f"2 ring road rho={rho_b:.0f}: disturbance speed c(rho)",
                       f"{pred:+.1f} km/h", f"{s:+.1f} km/h"))
        report.append((f"2 ring road rho={rho_b:.0f}: vehicles conserved",
                       f"{res['mass'][0]:.3f}", f"{res['mass'][-1]:.3f}"))
        im = spacetime(ax, res, rf"$\rho$ = {rho_b:.0f} veh/km" "\n"
                       rf"cars {speed(rho_b, RHO_MAX):.0f} km/h, "
                       rf"wave {pred:+.0f} km/h", vmax=130)
        tm = res["t"] * 60
        ax.plot(tm, 5.0 + pred * res["t"], "w--", lw=1.5,
                label=r"predicted $x=x_0+c(\rho)t$")
        ax.legend(loc="lower right", fontsize=8)
        if ax is not axes[0]:
            ax.set_ylabel("")
    fig.colorbar(im, ax=axes, label="density [veh/km]", pad=0.01)
    fig.suptitle("Scenario 2 - increasing density: the same small disturbance "
                 "on a ring road", y=1.06)
    fig.savefig(os.path.join(OUT, "2_increasing_spacetime.png"), dpi=130,
                bbox_inches="tight")
    plt.show()
    return states


def scenario_braking(report):
    rho1, x_light, t_red = 50.0, 7.0, 3 / 60
    j = int(round(x_light / DX))
    blocked = lambda t: j if t < t_red else None
    res = simulate(np.full(N, rho1), T=9 / 60, inflow=lambda t: rho1,
                   blocked=blocked)
    animate(res, "3_braking", "Scenario 3 - sudden braking at x = 7 km "
            "(red for 3 min)", light_x=x_light)
    s_pred = rh_speed(rho1, RHO_MAX)                     # = -vf rho1 / rho_max
    s_meas, ts, xs = track_front(res, (rho1 + RHO_MAX) / 2, 0, x_light,
                                 0.3 / 60, t_red)
    report.append(("3 braking: shock speed (Rankine-Hugoniot, eq. 18)",
                   f"{s_pred:+.1f} km/h", f"{s_meas:+.1f} km/h"))
    fig, ax = plt.subplots(figsize=(9, 5))
    im = spacetime(ax, res, "Scenario 3 - sudden stop at x = 7 km for 3 min, "
                   "then release")
    tt = np.linspace(0, t_red, 20)
    ax.plot(tt * 60, x_light + s_pred * tt, "w--", lw=2,
            label=f"Rankine-Hugoniot shock, s = {s_pred:.1f} km/h")
    ax.plot([0, t_red * 60], [x_light] * 2, color="red", lw=4, label="red light")
    ax.legend(loc="lower right", fontsize=9)
    fig.colorbar(im, label="density [veh/km]")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "3_braking_spacetime.png"), dpi=130)
    snapshots(res, "3_braking", "Scenario 3 - sudden braking: a jam grows "
              "backward, then dissolves", [0, 1, 2, 3, 5, 8],
              extra=lambda a: a.axvline(x_light, color="red", lw=1))
    plt.show()


def scenario_closure(report):
    rho1, (a, b) = 40.0, (6.0, 7.0)
    rm = np.where((X >= a) & (X <= b), RHO_MAX / 3, RHO_MAX)  # 3 lanes -> 1
    res = simulate(np.full(N, rho1).clip(max=rm), T=12 / 60, rm=rm,
                   inflow=lambda t: rho1)
    animate(res, "4_closure", "Scenario 4 - lane closure between 6 and 7 km",
            closure=(a, b))
    q_cap = VF * (RHO_MAX / 3) / 4                     # bottleneck capacity
    rho2 = RHO_MAX / 2 * (1 + np.sqrt(1 - 4 * q_cap / (VF * RHO_MAX)))
    s_pred = rh_speed(rho1, rho2)
    s_meas, _, _ = track_front(res, (rho1 + rho2) / 2, 0, a, 3 / 60, 12 / 60)
    report.append(("4 closure: demand upstream vs bottleneck capacity",
                   f"{flux(rho1, RHO_MAX):.0f} veh/h", f"{q_cap:.0f} veh/h"))
    report.append(("4 closure: queue density behind bottleneck",
                   f"{rho2:.1f} veh/km",
                   f"{res['rho'][-1][(X > a - 1) & (X < a - 0.2)].mean():.1f} veh/km"))
    report.append(("4 closure: queue tail speed (Rankine-Hugoniot)",
                   f"{s_pred:+.1f} km/h", f"{s_meas:+.1f} km/h"))
    fig, ax = plt.subplots(figsize=(9, 5))
    im = spacetime(ax, res, "Scenario 4 - lane closure (3 -> 1 lane) "
                   "between 6 and 7 km")
    ax.axhspan(a, b, color="#f39c12", alpha=0.35, label="1 lane open")
    t0 = 3 / 60
    x0 = np.interp(t0, *track_front(res, (rho1 + rho2) / 2, 0, a, 0, 1)[1:])
    tt = np.linspace(t0, 12 / 60, 20)
    ax.plot(tt * 60, x0 + s_pred * (tt - t0), "w--", lw=2,
            label=f"Rankine-Hugoniot, s = {s_pred:.1f} km/h")
    ax.legend(loc="lower right", fontsize=9)
    fig.colorbar(im, label="density [veh/km]")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "4_closure_spacetime.png"), dpi=130)
    snapshots(res, "4_closure", "Scenario 4 - lane closure: the queue grows "
              "upstream of the bottleneck", [0, 3, 6, 9, 12],
              extra=lambda ax: ax.axvspan(a, b, color="#f39c12", alpha=0.2))
    plt.show()
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    report = []
    print(f"dx = {DX*1000:.0f} m, dt = {DT*3600:.2f} s, "
          f"CFL number vf*dt/dx = {VF*DT/DX:.2f}")
    print("running scenario 1 ...")
    scenario_normal(report)
    print("running scenario 2 ...")
    states = scenario_increasing(report)
    fundamental_diagram(states)
    print("running scenario 3 ...")
    scenario_braking(report)
    print("running scenario 4 ...")
    scenario_closure(report)

    print("\n" + "-" * 86)
    print(f"{'quantity':<52}{'theory':>17}{'simulation':>17}")
    print("-" * 86)
    for q, th, sim in report:
        print(f"{q:<52}{th:>17}{sim:>17}")
    print("-" * 86)
    print(f"figures written to {OUT}")


if __name__ == "__main__":
    main()
