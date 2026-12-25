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
CROUCH = 0.16                        # how long she gathers herself before a hop
SECONDS = {"dormant": 5.2, "thirsty": 4.8, "budding": 4.4, "blooming": 3.2, "full-bloom": 3.6}
MOODS = tuple(SECONDS)
STEPS = 240                          # simulation steps a second
TAU = 2 * math.pi
BEATS = 4                            # beats in a loop while she is blooming
FILL = (0.12, 0.2, 0.4)              # the heights of her three hops when she is in full bloom

# how each mood holds itself when still: the stem's bend (to her left, towards you) in radians,
# how open the bloom is, and how high the leaves are held
REST = {"dormant": dict(bend=(-0.95, -0.42), bloom=0.12, leaves=-0.4),
        "thirsty": dict(bend=(-0.3, -0.18), bloom=0.42, leaves=-0.12),
        "budding": dict(bend=(0.0, -0.04), bloom=0.28, leaves=0.08),
        "blooming": dict(bend=(0.0, -0.03), bloom=0.72, leaves=0.1),
        "full-bloom": dict(bend=(0.0, 0.0), bloom=0.88, leaves=0.2)}


def fill():
    """The full-bloom drum fill: when each hop leaves the ground and how long it is in the air."""
    out, t = [], 0.0
    for h in FILL:
        t += CROUCH + (0.06 if out else 0)
        air = math.sqrt(8 * h / G)
        out.append((t, air, h))
        t += air
    return out


def times(mood):
    """When each frame is taken. The hops get more frames than the settling after them."""
    if mood == "full-bloom":
        end = fill()[-1][0] + fill()[-1][1] + 0.1
        return [i * end / 30 for i in range(30)] + [end + i * (SECONDS[mood] - end) / 18 for i in range(18)]
    n = 32 if mood == "dormant" else 40
    return [i * SECONDS[mood] / n for i in range(n)]


def pot_r(z):
    return R_BOTTOM + (R_TOP - R_BOTTOM) * z / POT_H


def smooth(x):
    x = min(max(x, 0), 1)
    return x * x * (3 - 2 * x)


def bump(x):
    """0 outside 0..1, rising to 1 in the middle and back."""
    return math.sin(math.pi * min(max(x, 0), 1)) ** 2


def motion(mood, t):
    """Her pose at t seconds, in a loop. Angles in degrees; hands lift the leaves, in radians.
    droop bends the stem further than it rests, and bloom opens the flower more, on top of the physics."""
    T = SECONDS[mood]
    t %= T
    a, f = t / T * TAU, t / T
    p = dict(x=0, lift=0, stretch=1, yaw=0, roll=0, pitch=0, hands=(0, 0), droop=0, bloom=0)
    if mood == "dormant":                            # wilted over the side; once a loop a sleepy sigh lifts her, and she flops back
        sigh = bump((f - 0.25) / 0.45)
        p.update(yaw=8, roll=-4 + 1.2 * math.sin(a), pitch=3, stretch=1 + 0.018 * math.cos(a) + 0.02 * sigh,
                 droop=-0.2 * sigh, hands=(0.12 * sigh,) * 2)
    elif mood == "thirsty":                          # sags lower and lower, then perks up with a shiver
        sag = smooth(f / 0.68) * (1 - smooth((f - 0.7) / 0.1))
        shiver = math.exp(-((f - 0.8) / 0.06) ** 2)
        p.update(yaw=-6, roll=-3 * sag + 3.5 * shiver * math.sin(t * 52), pitch=2 + 3 * sag, stretch=1 - 0.035 * sag,
                 droop=0.55 * sag, bloom=-0.12 * sag, hands=(-0.35 * sag + 0.3 * shiver,) * 2)
    elif mood == "budding":                          # the bud opens and closes once a loop, with a little pop and a wave at the top
        opening = bump(f)
        pop = bump((f - 0.38) / 0.2)
        wave = max(math.sin(6 * a), 0) * bump((f - 0.3) / 0.45)
        p.update(yaw=12 * math.sin(a + 0.4), roll=2.5 * math.sin(a), lift=0.05 * pop, stretch=1 + 0.03 * pop,
                 bloom=0.38 * opening, hands=(0.08 + 0.55 * wave, 0.05 + 0.1 * opening))
    elif mood == "blooming":                         # bops to a beat: down on the beat, a twist every other one
        k, b = int(f * BEATS), f * BEATS % 1
        bob = math.sin(math.pi * b) ** 2
        p.update(lift=0.07 * bob, stretch=1 - 0.09 * math.exp(-9 * b) * math.cos(b * 9) + 0.04 * bob,
                 yaw=14 * math.sin(math.pi * f * BEATS / 2), roll=2.5 * math.sin(math.pi * f * BEATS / 2),
                 droop=0.16 * math.exp(-6 * b) * math.sin(min(b * 14, math.pi)),     # the bloom nods on the beat
                 hands=(0.5 * bob * (k % 2 == 0), 0.5 * bob * (k % 2 == 1)))
    elif mood == "full-bloom":                       # a drum fill: three hops, each bigger, opening wider each time
        hops = fill()
        p["hands"] = (0.0, 0.0)
        for n, (leave, air, h) in enumerate(hops):
            ready, down = t - (leave - CROUCH), t - leave - air
            fly = (t - leave) / air
            if 0 <= ready < CROUCH:                  # gathers herself
                p["stretch"] = 1 - (0.06 + 0.04 * n) * math.sin(ready / CROUCH * math.pi) ** 2
            if 0 <= fly <= 1:
                p["lift"] = h * 4 * fly * (1 - fly)
                p["stretch"] = 1 + 0.05 * math.sin(fly * math.pi)
                p["yaw"] = (18, -18, 0)[n] * math.sin(fly * math.pi)
                p["hands"] = ((0.4, 0.6, 1.1)[n] * math.sin(fly * math.pi),) * 2
        last, (leave, air, h) = len(hops) - 1, hops[-1]
        down = t - leave - air
        p["bloom"] = 0.08 * smooth((t - hops[0][0]) / 0.3) + 0.08 * smooth((t - hops[1][0]) / 0.3) + 0.1 * smooth((t - leave) / 0.3)
        if down >= 0:                                # lands, wiggles, and spreads her leaves in a ta-da, then settles
            fade = max(1 - down / (T - leave - air), 0)
            p["stretch"] = 1 - 0.15 * math.exp(-4.5 * down) * math.sin(down * 13) * fade
            p["roll"] = 6 * math.exp(-2.2 * down) * math.sin(down * 9) * fade
            p["hands"] = (0.7 * (1 - smooth((down - 0.6) / 1.2)),) * 2
            p["bloom"] *= 1 - smooth((down - 0.9) / (T - leave - air - 0.9))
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
            way = np.array(rest["bend"]) / max(math.hypot(*rest["bend"]), 1e-9) if any(rest["bend"]) else np.array([-0.7, -0.3])
            track.append(dict(bend=np.array(rest["bend"]) + way * poses[i]["droop"] + bend, bloom=rest["bloom"] + poses[i]["bloom"] + bloom,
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
