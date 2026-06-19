import cv2
import numpy as np
import math
from utils.particles import ParticleSystem


def _add_glow(frame, cx, cy, radius, color, intensity=1.0):
    h, w = frame.shape[:2]
    glow = np.zeros((h, w, 3), dtype=np.float32)
    for r, strength in [
        (radius * 3,   0.05 * intensity),
        (radius * 2.2, 0.10 * intensity),
        (radius * 1.4, 0.18 * intensity),
        (radius,       0.35 * intensity),
    ]:
        r = max(1, int(r))
        col = (color[0] * strength, color[1] * strength, color[2] * strength)
        cv2.circle(glow, (cx, cy), r, col, -1)

    ksize = max(3, (int(radius) * 4) | 1)
    glow = cv2.GaussianBlur(glow, (ksize, ksize), 0)
    frame_f = frame.astype(np.float32)
    frame_f = np.clip(frame_f + glow * 255, 0, 255)
    return frame_f.astype(np.uint8)


class WebShooterEffect:
    def __init__(self):
        self.particles = ParticleSystem(180)
        self.active = False
        self.fade = 0.0
        self._t = 0.0
        self._shots = []

    def trigger(self):
        if not self.active:
            self._spawn_shots()
        self.active = True

    def deactivate(self):
        self.active = False

    def _spawn_shots(self):
        self._shots = []
        for i in range(3):
            angle = np.random.uniform(-0.8, 0.8) + i * 0.25
            self._shots.append({
                'angle': angle,
                'length': 0.0,
                'speed': np.random.uniform(260, 360),
                'life': 0.4,
                'age': 0.0,
            })

    def draw(self, frame, palm_xy=None, dt=0.033):
        if not self.active and self.fade <= 0:
            return frame

        h, w = frame.shape[:2]
        if self.active:
            self.fade = min(1.0, self.fade + dt * 4)
        else:
            self.fade = max(0.0, self.fade - dt * 4)
            if self.fade <= 0:
                self._shots = []
                return frame

        self._t += dt
        alpha = self.fade

        if palm_xy is not None:
            cx = int(palm_xy[0] * w)
            cy = int(palm_xy[1] * h)
        else:
            cx = int(w * 0.70)
            cy = int(h * 0.35)

        cx = max(60, min(w - 60, cx))
        cy = max(60, min(h - 60, cy))

        # Web glow anchor
        frame = _add_glow(frame, cx, cy, 26, (220, 240, 255), intensity=alpha * 1.2)

        # Web core
        cv2.circle(frame, (cx, cy), 10, (240, 245, 255), -1)
        cv2.circle(frame, (cx, cy), 16, (190, 220, 255), 2)

        # Active web shots
        for shot in self._shots:
            shot['age'] += dt
            if shot['age'] > shot['life']:
                continue
            shot['length'] = min(220, shot['length'] + shot['speed'] * dt)
            dx = int(math.cos(shot['angle']) * shot['length'])
            dy = int(math.sin(shot['angle']) * shot['length'])
            x2 = cx + dx
            y2 = cy + dy
            alpha_seg = alpha * max(0.15, 1.0 - shot['age'] / shot['life'])

            cv2.line(frame, (cx, cy), (x2, y2), (255, 255, 255), 2)
            cv2.line(frame, (cx, cy), (x2, y2), (210, 235, 255), 1)
            for i in range(3):
                t = i / 3.0
                px = int(cx + dx * t + np.sin(self._t * 18 + i*1.7) * 4)
                py = int(cy + dy * t + np.cos(self._t * 18 + i*2.0) * 4)
                if 0 <= px < w and 0 <= py < h:
                    cv2.circle(frame, (px, py), 2, (255, 255, 255), -1)

            if self.active:
                ex = cx + int(math.cos(shot['angle']) * shot['length'])
                ey = cy + int(math.sin(shot['angle']) * shot['length'])
                self.particles.emit(ex, ey, 4, (240, 245, 255),
                                    speed=2.5, spread=90,
                                    direction=int(math.degrees(shot['angle']) + 90),
                                    lifetime=0.3, size=2)

        # Net shimmer
        for i in range(5):
            radius = 20 + i * 8
            alpha_ring = alpha * (0.4 - i * 0.06)
            if alpha_ring <= 0:
                continue
            color = (int(240 * alpha_ring), int(250 * alpha_ring), int(255 * alpha_ring))
            cv2.circle(frame, (cx, cy), radius, color, 1)

        if self.active:
            self.particles.emit(cx, cy, 6, (240, 245, 255),
                                speed=2.0, spread=360,
                                lifetime=0.35, size=2)

        self.particles.update(dt)
        self.particles.draw(frame)

        if alpha > 0.3:
            _draw_text(frame, alpha, self._t)

        return frame


def _draw_text(frame, alpha, t):
    h, w = frame.shape[:2]
    font = cv2.FONT_HERSHEY_DUPLEX
    text = "WEB SHOOTER"
    scale = 1.2
    thick = 3
    (tw, _), _ = cv2.getTextSize(text, font, scale, thick)
    x = (w - tw) // 2
    y = h - 38
    glow_color = (int(210 * alpha), int(230 * alpha), int(255 * alpha))
    cv2.putText(frame, text, (x + 2, y + 2), font, scale, (0, 0, 0), thick + 2)
    cv2.putText(frame, text, (x, y), font, scale, glow_color, thick)
