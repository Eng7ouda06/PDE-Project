# Traffic Flow Simulation (LWR Model)

Python simulation of traffic on a 10 km road, showing shockwaves, phantom jams and lane-closure queues.

## Model

The Lighthill-Whitham-Richards (LWR) conservation law with the Greenshields speed-density relation:

$$\rho_t + \frac{\partial}{\partial x}\left[v_f\,\rho\left(1-\frac{\rho}{\rho_{max}}\right)\right] = 0$$

It is solved with a first-order Godunov finite-volume scheme in supply/demand form, under the CFL condition.

| Parameter | Value |
|---|---|
| Free-flow speed | 100 km/h |
| Jam density (3 lanes) | 150 veh/km |
| Road length | 10 km |
| Cells | 400 (25 m each) |
| CFL number | 0.9 |

## Scenarios

1. **Normal traffic:** a platoon moves forward and spreads out.
2. **Increasing density:** on a ring road, a small disturbance moves forward, stands still or moves backward.
3. **Sudden braking:** a 3-minute red light creates a backward shockwave that later dissolves.
4. **Lane closure:** 3 lanes drop to 1 and a queue grows upstream.

## Run

```bash
pip install -r requirements.txt
python PDE.py
```

## Output

Everything is saved in `figures/`: the fundamental diagram, space-time density maps, snapshots and GIF animations. The terminal prints a table comparing theoretical and simulated values, including Rankine-Hugoniot shock speeds.
