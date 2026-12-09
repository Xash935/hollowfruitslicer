import os
import random
import cv2

from game.utils.effects import overlay_image, Piece, Particle, average_color

# Folder that contains the images: <project>/assets/images
IMAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "images")


def load_image(name):
    """Loads a PNG with transparency from assets/images. Always returns a 4-channel image."""
    path = os.path.normpath(os.path.join(IMAGE_DIR, name))
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise FileNotFoundError(f"Could not load image: {path}")
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    return img


class Fruit:
    """A falling fruit. When sliced it splits into two halves and splashes juice."""

    _image_cache = None
    _color_cache = None

    def __init__(self):
        if Fruit._image_cache is None:
            Fruit._image_cache = load_image("apple.png")
            Fruit._color_cache = average_color(Fruit._image_cache)
        self.image = Fruit._image_cache
        self.juice_color = Fruit._color_cache

        self.x = random.randint(50, 600)
        self.y = 0
        self.speed = random.randint(5, 10)
        self.is_cut = False
        self.pieces = []
        self.particles = []

    @property
    def off_screen(self):
        return not self.is_cut and self.y > 500

    @property
    def finished(self):
        """True when the slicing animation is over and the fruit can be removed."""
        return (self.is_cut
                and not any(p.alive for p in self.pieces)
                and not any(q.alive for q in self.particles))

    def cut(self):
        """Slices the fruit: starts the two flying halves and the juice splash."""
        if self.is_cut:
            return
        self.is_cut = True
        h, w = self.image.shape[:2]
        mid = w // 2
        left = self.image[:, :mid].copy()
        right = self.image[:, mid:].copy()
        cy = self.y + h / 2
        self.pieces = [
            Piece(left, self.x + mid / 2, cy,
                  random.uniform(-6, -2), random.uniform(-7, -3), random.uniform(-12, -4)),
            Piece(right, self.x + mid + (w - mid) / 2, cy,
                  random.uniform(2, 6), random.uniform(-7, -3), random.uniform(4, 12)),
        ]
        self.particles = [Particle(self.x + w / 2, cy, self.juice_color) for _ in range(14)]

    def update_position(self):
        if not self.is_cut:
            self.y += self.speed
        else:
            for p in self.pieces:
                p.update()
            for q in self.particles:
                q.update()

    def check_collision(self, hand_position):
        if hand_position:
            hand_x = int(hand_position.x * 640)
            hand_y = int(hand_position.y * 480)
            distance = ((hand_x - self.x) ** 2 + (hand_y - self.y) ** 2) ** 0.5
            return distance < 50
        return False

    def draw(self, frame):
        if not self.is_cut:
            overlay_image(frame, self.image, self.x, self.y)
        else:
            for p in self.pieces:
                p.draw(frame)
            for q in self.particles:
                q.draw(frame)