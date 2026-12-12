"""Estimate scene variation and camera motion from reduced video frames."""
from math import hypot
from statistics import median

WIDTH, HEIGHT, FPS = 128, 80, 2


def histogram(frame):
    bins = [0] * 16
    for pixel in frame[::5]:
        bins[pixel >> 4] += 1
    return bins


def motion(previous, current):
    vectors = []
    for y in (38, 51, 63):
        for x in (41, 64, 87):
            pixels = [(y + dy) * WIDTH + x + dx for dy in (-4, -2, 0, 2, 4)
                      for dx in (-4, -2, 0, 2, 4)]
            patch = [current[i] for i in pixels]
            if max(patch) - min(patch) < 20:
                continue
            def error(dx, dy):
                return sum(abs(value - previous[i + dy * WIDTH + dx])
                           for i, value in zip(pixels, patch))
            initial = error(0, 0)
            candidates = [(error(dx, dy), abs(dx)+abs(dy), dx, dy)
                          for dy in range(-6, 7, 3) for dx in range(-6, 7, 3)]
            cost, _, dx, dy = min(candidates)
            if cost < initial * .82:
                vectors.append((x, dx, dy))
    if len(vectors) < 4:
        return 0.0, 0.0
    lateral = median(dx for _, dx, _ in vectors)
    # Opposite flows on the two sides indicate forward expansion.
    left = [dx for x, dx, _ in vectors if x < 64]
    right = [dx for x, dx, _ in vectors if x > 64]
    expansion = max(0, (median(left)-median(right))/2) if left and right else 0
    return lateral, expansion


def measure(raw):
    stride = WIDTH * HEIGHT
    frames = [memoryview(raw)[i:i+stride] for i in range(0, len(raw)-stride+1, stride)]
    if not frames:
        return [], []
    signals = [(0.0, 0.0, 0.0)]
    previous_hist = histogram(frames[0])
    for previous, current in zip(frames, frames[1:]):
        hist = histogram(current)
        scene = min(1, sum(abs(a-b) for a,b in zip(hist, previous_hist))/1200)
        lateral, expansion = motion(previous, current)
        signals.append((lateral, expansion, scene))
        previous_hist = hist
    scores, turns = [], []
    for sample in range(0, len(signals), FPS):
        nearby = signals[max(0, sample-2):sample+4]
        directions = [row[0] for row in nearby]
        curve = abs(median(directions))/6 * max(
            sum(v>0 for v in directions), sum(v<0 for v in directions)) / len(nearby)
        rhythm = median(row[1] for row in nearby)
        earlier = median(row[1] for row in signals[max(0,sample-6):sample+1])
        variation = min(1, abs(rhythm-earlier)/4)
        scene = median(row[2] for row in nearby)
        jitter = (sum(x*y<0 for x,y in zip(directions,directions[1:])) /
                  max(1,len(directions)-1))
        scores.append(max(0, 14*curve+12*scene+4*variation+min(2,rhythm)-4*jitter))
        turns.append(curve)
    return scores, turns
