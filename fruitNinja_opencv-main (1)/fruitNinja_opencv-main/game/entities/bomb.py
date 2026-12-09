import random

from game.entities.fruit import load_image
from game.utils.effects import overlay_image


class Bomb:
    """A falling bomb. Slicing it ends the game."""

    _image_cache = None

    def __init__(self):
        if Bomb._image_cache is None:
            Bomb._image_cache = load_image("bomb.png")
        self.image = Bomb._image_cache

        self.x = random.randint(50, 600)
        self.y = 0
        self.speed = random.randint(5, 10)
        self.is_cut = False

    @property
    def off_screen(self):
        return self.y > 500

    def update_position(self):
        if not self.is_cut:
            self.y += self.speed

    def check_collision(self, hand_position):
        if hand_position:
            hand_x = int(hand_position.x * 640)
            hand_y = int(hand_position.y * 480)
            distance = ((hand_x - self.x) ** 2 + (hand_y - self.y) ** 2) ** 0.5
            return distance < 50
        return False

    def draw(self, frame):
        overlay_image(frame, self.image, self.x, self.y)