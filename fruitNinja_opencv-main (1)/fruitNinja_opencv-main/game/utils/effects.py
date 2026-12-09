import math
import random
from collections import deque

import cv2
import numpy as np


def overlay_image(frame, img, x, y, opacity=1.0):
    """Alpha-blend a BGRA image onto the frame at top-left (x, y). Clips at the frame edges."""
    x, y = int(x), int(y)
    h, w = img.shape[:2]
    fh, fw = frame.shape[:2]
    x1, y1 = max(x, 0), max(y, 0)
    x2, y2 = min(x + w, fw), min(y + h, fh)
    if x1 >= x2 or y1 >= y2:
        return
    crop = img[y1 - y:y2 - y, x1 - x:x2 - x]
    alpha = (crop[:, :, 3] / 255.0 * opacity)[:, :, None]
    region = frame[y1:y2, x1:x2]
    region[:] = (alpha * crop[:, :, :3] + (1 - alpha) * region).astype(np.uint8)


def rotate_image(img, angle):
    """Rotates a BGRA image on a transparent canvas big enough that nothing gets cut off."""
    h, w = img.shape[:2]
    size = int(math.hypot(h, w)) + 2
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    m[0, 2] += (size - w) / 2
    m[1, 2] += (size - h) / 2
    return cv2.warpAffine(img, m, (size, size), borderMode=cv2.BORDER_CONSTANT,
                          borderValue=(0, 0, 0, 0))


def average_color(img):
    """Average BGR color of the visible pixels (used for the juice splash)."""
    mask = img[:, :, 3] > 128
    if not mask.any():
        return (0, 0, 200)
    b, g, r = img[mask][:, :3].mean(axis=0)
    return (int(b), int(g), int(r))


class Piece:
    """One half of a sliced fruit. Flies apart, spins, falls and fades out."""
    LIFE = 30

    def __init__(self, img, cx, cy, vx, vy, spin):
        self.img = img
        self.cx, self.cy = cx, cy
        self.vx, self.vy = vx, vy
        self.angle = 0.0
        self.spin = spin
        self.life = self.LIFE

    @property
    def alive(self):
        return self.life > 0

    def update(self):
        self.vy += 0.9  # gravity
        self.cx += self.vx
        self.cy += self.vy
        self.angle += self.spin
        self.life -= 1

    def draw(self, frame):
        if not self.alive:
            return
        opacity = min(1.0, self.life / 10)
        rot = rotate_image(self.img, self.angle)
        rh, rw = rot.shape[:2]
        overlay_image(frame, rot, self.cx - rw / 2, self.cy - rh / 2, opacity)


class Particle:
    """A droplet of juice."""

    def __init__(self, x, y, color):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(2, 9)
        self.x, self.y = x, y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 2
        self.color = color
        self.max_life = random.randint(12, 24)
        self.life = self.max_life
        self.radius = random.randint(3, 6)

    @property
    def alive(self):
        return self.life > 0

    def update(self):
        self.vy += 0.6
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def draw(self, frame):
        if not self.alive:
            return
        r = max(1, int(self.radius * self.life / self.max_life))
        cv2.circle(frame, (int(self.x), int(self.y)), r, self.color, -1, cv2.LINE_AA)


class BladeTrail:
    """A fading white streak that follows the fingertip."""

    def __init__(self, length=10):
        self.points = deque(maxlen=length)

    def add(self, point):
        self.points.append(point)

    def fade(self):
        if self.points:
            self.points.popleft()

    def draw(self, frame):
        pts = list(self.points)
        n = len(pts)
        for i in range(1, n):
            thickness = max(1, int(10 * i / n))
            cv2.line(frame, pts[i - 1], pts[i], (255, 255, 255), thickness, cv2.LINE_AA)
            cv2.line(frame, pts[i - 1], pts[i], (255, 220, 150), max(1, thickness // 2), cv2.LINE_AA)


def _glow(frame, center, radius, color):
    """Draws a glowing orb (soft halo added on top of the frame, then a bright core)."""
    layer = np.zeros_like(frame)
    cv2.circle(layer, center, radius * 2, color, -1, cv2.LINE_AA)
    layer = cv2.GaussianBlur(layer, (0, 0), min(radius * 0.8, 30))
    cv2.add(frame, layer, dst=frame)
    cv2.circle(frame, center, radius, color, -1, cv2.LINE_AA)
    cv2.circle(frame, center, max(radius // 2, 2), (255, 255, 255), -1, cv2.LINE_AA)


class HollowPurple:
    """
    Blue and red orbs rush together, merge into a purple orb, then a flash and a purple
    wave sweeps the screen. update() returns True once, on the frame the fruit should be wiped.
    """
    DURATION = 75
    MERGE_FRAME = 24
    WIPE_FRAME = 44

    BLUE = (255, 140, 30)    # BGR
    RED = (40, 40, 255)
    PURPLE = (210, 40, 160)

    def __init__(self, center_norm):
        self.center_norm = center_norm  # (x, y) between 0 and 1
        self.frame_no = 0

    @property
    def active(self):
        return self.frame_no < self.DURATION

    def update(self):
        self.frame_no += 1
        return self.frame_no == self.WIPE_FRAME

    def draw(self, frame):
        h, w = frame.shape[:2]
        cx, cy = int(self.center_norm[0] * w), int(self.center_norm[1] * h)
        t = self.frame_no

        if t < self.MERGE_FRAME:
            # blue (left) and red (right) orbs rush toward each other
            p = t / self.MERGE_FRAME
            dist = int(180 * (1 - p * p))
            radius = int(18 + 14 * p)
            _glow(frame, (cx - dist, cy), radius, self.BLUE)
            _glow(frame, (cx + dist, cy), radius, self.RED)

        elif t < self.WIPE_FRAME:
            # merged purple orb growing
            p = (t - self.MERGE_FRAME) / (self.WIPE_FRAME - self.MERGE_FRAME)
            _glow(frame, (cx, cy), int(32 + 40 * p), self.PURPLE)

        else:
            # purple wave expands over the whole screen, then fades
            p = (t - self.WIPE_FRAME) / (self.DURATION - self.WIPE_FRAME)
            radius = int(72 + p * max(w, h) * 1.2)
            alpha = 0.85 * (1 - p)
            layer = frame.copy()
            cv2.circle(layer, (cx, cy), radius, self.PURPLE, -1, cv2.LINE_AA)
            cv2.addWeighted(layer, alpha, frame, 1 - alpha, 0, frame)

            flash = 0.7 * max(0.0, 1 - p * 4)  # quick white flash right at the wipe
            if flash > 0:
                white = np.full_like(frame, 255)
                cv2.addWeighted(white, flash, frame, 1 - flash, 0, frame)

        if self.MERGE_FRAME <= t < self.DURATION - 10:
            font = cv2.FONT_HERSHEY_TRIPLEX
            text = "HOLLOW PURPLE"
            size, _ = cv2.getTextSize(text, font, 1.3, 3)
            pos = ((w - size[0]) // 2, h - 50)
            cv2.putText(frame, text, pos, font, 1.3, (0, 0, 0), 7, cv2.LINE_AA)
            cv2.putText(frame, text, pos, font, 1.3, (255, 255, 255), 3, cv2.LINE_AA)