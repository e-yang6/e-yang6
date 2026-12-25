"""How Rosie moves, and what that does to her stem, petals and leaves. Needs only numpy.

The stem is a springy rod with the bloom's weight on top: one bending mode in each direction, driven by
the push the bloom feels from inside the pot (gravity minus the pot's acceleration). Gravity along a bent
stem bends it further, so it sags into a lean, whips back when she lands and wobbles after a hop.

The petals open and close around how open the bloom is in each mood. A hard landing throws them open,
being weightless in the air lets them fold in, and spinning flings them out. The leaves are her arms:
they lift and drop with her weight and trail behind when she turns.

Everything is linear and damped, so running the loop a few times settles it into a cycle that repeats.
Whatever is left over is spread along the loop so the last frame meets the first.

She runs in slow motion: G is what gives a hop of her height its time in the air, and everything uses it.
"""
import math

import numpy as np

POT_H, R_BOTTOM, R_TOP = 1.2, 0.58, 0.8
LIP = 0.2                            # the rolled rim at the top of the pot
SOIL = POT_H - 0.1
STEM = 0.8                           # soil to the bloom
LEAF_AT = 0.45                       # how far up the stem the leaves grow
G = 14.0
AIR, HOP = 0.48, G * 0.48 ** 2 / 8   # seconds in the air, and the height that takes
CROUCH = 0.3
SECONDS = {"napping": 4.8, "daydreaming": 5.2, "curious": 4.4, "focused": 3.6, "thrilled": 3.1}
STEPS = 240                          # simulation steps a second
TAU = 2 * math.pi

# how each mood holds itself when still: the stem's bend (to her left, towards you) in radians,
# how open the bloom is, and how high the leaves are held
REST = {"napping": dict(bend=(-0.95, -0.42), bloom=0.12, leaves=-0.4),
        "daydreaming": dict(bend=(0.0, -0.05), bloom=0.55, leaves=0.02),
        "curious": dict(bend=(0.0, -0.04), bloom=0.68, leaves=0.12),
        "focused": dict(bend=(0.0, -0.03), bloom=0.72, leaves=0.1),
        "thrilled": dict(bend=(0.0, 0.0), bloom=0.9, leaves=0.2)}


def times(mood):
    """When each frame is taken. The hop gets more frames than the settling after it."""
    if mood == "thrilled":
        return [i / 20 for i in range(24)] + [1.2 + i * 1.9 / 20 for i in range(20)]
    n = 32 if mood == "napping" else 40
    return [i * SECONDS[mood] / n for i in range(n)]


def pot_r(z):
    return R_BOTTOM + (R_TOP - R_BOTTOM) * z / POT_H


def smooth(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def motion(mood, t):
    """Her pose at t seconds, in a loop. Angles in degrees; hands lift the leaves, in radians."""
    T = SECONDS[mood]
    t %= T
    a = t / T * TAU
    p = dict(x=0, lift=0, stretch=1, yaw=0, roll=0, pitch=0, hands=(0, 0))
    if mood == "focused":                            # bops from side to side, twice a loop, looking about
        beat = math.sin(2 * a)
        p.update(yaw=16 * math.sin(a), roll=6 * beat, x=0.07 * beat, lift=0.035 * (1 - math.cos(4 * a)),
                 hands=(0.35 * max(beat, 0), 0.35 * max(-beat, 0)))
    elif mood == "napping":                          # slow breaths, slumped to one side
        p.update(yaw=8, roll=-4 + 1.4 * math.sin(a), pitch=3, stretch=1 + 0.02 * math.cos(a), hands=(0.05 * math.cos(a),) * 2)
    elif mood == "daydreaming":                      # floats, in a slow figure of eight
        p.update(yaw=-10 + 13 * math.sin(a), x=0.1 * math.sin(a), roll=5 * math.sin(a + 0.6), lift=0.1 + 0.07 * math.sin(2 * a),
                 hands=(0.12 * math.sin(a + 1), 0.12 * math.sin(a + 2.6)))
    elif mood == "curious":                          # tips one way for a look, then quickly the other
        k = smooth((t / T - 0.05) / 0.17) - smooth((t / T - 0.55) / 0.17)
        p.update(yaw=-14 + 34 * k, roll=-6 + 13 * k, x=0.05 * (2 * k - 1), pitch=4, hands=(0, 0.55 * k))
    elif mood == "thrilled":                         # crouch, a full turn in the air, land, settle
        up, down = (t - CROUCH) / AIR, t - CROUCH - AIR
        fly = min(max(up, 0), 1)
        lean_in = math.sin(min(t / (CROUCH + AIR), 1) * math.pi)
        p["lift"] = HOP * 4 * fly * (1 - fly)
        p["yaw"] = 360 * smooth((t - CROUCH * 0.7) / (AIR + CROUCH * 0.7))
        p["x"], p["roll"] = -0.1 * lean_in, -9 * lean_in
        if up < 0:
            p["stretch"] = 1 - 0.13 * math.sin(t / CROUCH * math.pi) ** 2
        elif down < 0:
            p["stretch"] = 1 + 0.06 * math.sin(fly * math.pi)
        else:                                        # she jiggles as she lands, and rocks back
            fade = max(1 - down / (T - CROUCH - AIR), 0)
            p["stretch"] = 1 - 0.15 * math.exp(-4.5 * down) * math.sin(down * 13) * fade
            p["roll"] += 5 * math.exp(-2.6 * down) * math.sin(down * 7.5) * fade
        p["hands"] = (0.9 * math.sin(fly * math.pi),) * 2
    return p


def felt(mood, t, height=SOIL):
    """The push felt at `height` up the pot, by finite differences: across her (x, towards the back), and along her."""
    h = 0.028                                        # also softens the jolt of leaving and landing

    def at(t):
        p = motion(mood, t)
        r = math.radians(p["roll"])
        z = height * p["stretch"]
        return np.array([p["x"] + z * math.sin(r), p["lift"] + z * math.cos(r)])

    ax, az = (at(t + h) - 2 * at(t) + at(t - h)) / h ** 2
    p = motion(mood, t)
    r, q = math.radians(p["roll"]), math.radians(p["pitch"])
    down = -G - az
    side = -ax * math.cos(r) - down * math.sin(r)
    return np.array([side, down * math.sin(q)]), ax * math.sin(r) - down * math.cos(r)


# the stem's one mode: how fast it swings, how fast that dies away, and the length that the bloom's weight acts at
STEM_W, STEM_DAMP, STEM_L = 2 * math.pi * 1.1, 0.13, STEM * 0.85
PETAL_W, PETAL_DAMP = 2 * math.pi * 1.4, 0.16
LEAF_W, LEAF_DAMP = 2 * math.pi * 1.2, 0.14


def simulate(mood):
    """Run the loop until it repeats, then return the stem, bloom and leaves at each frame."""
    T, dt = SECONDS[mood], 1 / STEPS
    n = round(T * STEPS)
    rest = REST[mood]
    push = [felt(mood, i * dt) for i in range(n)]
    poses = [motion(mood, i * dt) for i in range(n)]
    turn = np.unwrap(np.radians([p["yaw"] for p in poses]))
    whole = turn[:1] + TAU * round((turn[-1] - turn[0]) / TAU)
    rate = np.gradient(np.concatenate([turn, whole]), dt)[:n]
    spin_up = np.gradient(np.concatenate([rate, rate[:1]]), dt)[:n]
    # state: stem bend (2) and its speed, petals (1), leaf lifts (2), leaf swings (2), each with a speed
    bend, bend_v = np.zeros(2), np.zeros(2)
    bloom, bloom_v = 0.0, 0.0
    lift, lift_v = np.zeros(2), np.zeros(2)
    swing, swing_v = np.zeros(2), np.zeros(2)
    laps, takes, track = 6, {round(t * STEPS): k for k, t in enumerate(times(mood))}, []
    state = lambda: np.concatenate([bend, bend_v, [bloom, bloom_v], lift, lift_v, swing, swing_v])
    for step in range(laps * n):
        i = step % n
        side, weight = push[i]
        if step == (laps - 1) * n:
            begin = state()
        if step >= (laps - 1) * n and i in takes:
            track.append(dict(bend=np.array(rest["bend"]) + bend, bloom=rest["bloom"] + bloom,
                              lift=rest["leaves"] + np.array(poses[i]["hands"]) + lift, swing=swing.copy(), at=i / n))
        # the stem: pushed across, sagging under the bloom's weight, springing back
        bend_v += (side / STEM_L + weight / STEM_L * bend * 0.6 - STEM_W ** 2 * bend - 2 * STEM_DAMP * STEM_W * bend_v) * dt
        bend += bend_v * dt
        # the petals: thrown open by a landing, folding in while weightless, flung out by a spin
        drive = PETAL_W ** 2 * (0.004 * (weight - G) + 0.0015 * rate[i] ** 2)
        bloom_v += (drive - PETAL_W ** 2 * bloom - 2 * PETAL_DAMP * PETAL_W * bloom_v) * dt
        bloom += bloom_v * dt
        # the leaves: heavier when she lands, lighter in the air; left behind by a turn
        lift_v += (-LEAF_W ** 2 * 0.012 * (weight - G) - LEAF_W ** 2 * lift - 2 * LEAF_DAMP * LEAF_W * lift_v) * dt
        lift += lift_v * dt
        swing_v += (-0.4 * spin_up[i] - LEAF_W ** 2 * swing - 2 * LEAF_DAMP * LEAF_W * swing_v) * dt
        swing += swing_v * dt
    drift = state() - begin
    for s in track:                                  # whatever is left over is spread along the loop
        s["bend"] = s["bend"] - drift[0:2] * s["at"]
        s["bloom"] = s["bloom"] - drift[4] * s["at"]
        s["lift"] = s["lift"] - drift[6:8] * s["at"]
        s["swing"] = s["swing"] - drift[10:12] * s["at"]
    return track, float(np.abs(drift[[0, 1, 4, 6, 7, 10, 11]]).max())


def stem_path(bend, n=28):
    """Points up the stem from the soil, bent like a rod loaded at its tip, and the direction at its top."""
    size = math.hypot(*bend)
    way = np.array(bend) / size if size > 1e-9 else np.array([1.0, 0.0])
    s = np.linspace(0, 1, n)
    angle = size * (2 * s - s * s)                   # how far from upright, along the stem
    ds = STEM / (n - 1)
    across = np.concatenate([[0], np.cumsum(np.sin((angle[:-1] + angle[1:]) / 2) * ds)])
    up = np.concatenate([[0], np.cumsum(np.cos((angle[:-1] + angle[1:]) / 2) * ds)])
    pts = np.stack([across * way[0], across * way[1], SOIL + up], 1)
    tip = np.array([math.sin(size) * way[0], math.sin(size) * way[1], math.cos(size)])
    return pts, tip


if __name__ == "__main__":
    for mood in SECONDS:
        track, drift = simulate(mood)
        b = np.array([s["bend"] for s in track]) - REST[mood]["bend"]
        o = np.array([s["bloom"] for s in track])
        l = np.array([s["lift"] for s in track])
        w = np.array([s["swing"] for s in track])
        print("%-12s %d frames; stem swings %.2f to %.2f rad; bloom %.2f to %.2f; leaves %.2f to %.2f, trail %.2f; loop error %.4f"
              % (mood, len(track), b.min(), b.max(), o.min(), o.max(), l.min(), l.max(), np.abs(w).max(), drift))
