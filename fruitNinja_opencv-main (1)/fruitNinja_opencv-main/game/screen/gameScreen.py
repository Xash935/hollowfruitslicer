import os
import time
import cv2
import numpy as np
from game.entities.bomb import Bomb
from game.entities.fruit import Fruit
from game.utils.hand_tracker import HandTracker
from game.utils.effects import BladeTrail, HollowPurple
from game.screen.loseScreen import LoseScreen
from game.screen.menuScreen import MenuScreen
from game.utils.score_manager import ScoreManager

WINDOW_NAME = "Fruit Ninja Game"
START_FULLSCREEN = False  # set to True to open the game in fullscreen

FIST_HOLD_FRAMES = 6      # how long the fist must be held (in frames) to trigger Hollow Purple
PURPLE_COOLDOWN = 8       # seconds before Hollow Purple can be used again


class GameController:
    """
    Controls the game logic: menu, playing, game over, fruits and bombs, hand tracking,
    the slicing effects, the Hollow Purple fist power, and fullscreen display.
    """
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        # the game logic assumes a 640x480 picture
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        self.hand_tracker = HandTracker()
        self.score_manager = ScoreManager()
        self.fruits = []
        self.bombs = []
        self.frames_since_last_fruit_spawn = 0
        self.frames_since_last_bomb_spawn = 0
        self.state = "menu"

        self.trail = BladeTrail()
        self.purple = None
        self.fist_frames = 0
        self.last_purple_time = 0.0
        self.fullscreen = START_FULLSCREEN

        self.menu_screen = MenuScreen()
        self.loose_screen = None

        base_dir = os.path.dirname(os.path.abspath(__file__))
        bg_path = os.path.join(base_dir, "..", "..", "assets", "images", "background.jpeg")
        self.background = cv2.imread(bg_path)
        if self.background is None:
            print(f"Warning: background image not found at {bg_path}")

    # ---------- window / fullscreen ----------

    def setup_window(self):
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(WINDOW_NAME, 960, 720)
        self.apply_fullscreen()

    def apply_fullscreen(self):
        mode = cv2.WINDOW_FULLSCREEN if self.fullscreen else cv2.WINDOW_NORMAL
        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, mode)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        self.apply_fullscreen()

    def show_frame(self, frame):
        """Scales the frame to fit the window (keeping its proportions) and shows it."""
        try:
            _, _, win_w, win_h = cv2.getWindowImageRect(WINDOW_NAME)
        except cv2.error:
            win_w = win_h = 0

        if win_w > 0 and win_h > 0:
            h, w = frame.shape[:2]
            scale = min(win_w / w, win_h / h)
            new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
            resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            canvas = np.zeros((win_h, win_w, 3), dtype=np.uint8)
            x0, y0 = (win_w - new_w) // 2, (win_h - new_h) // 2
            canvas[y0:y0 + new_h, x0:x0 + new_w] = resized
            frame = canvas

        cv2.imshow(WINDOW_NAME, frame)

    # ---------- game logic ----------

    def reset(self):
        """Starts over: new score, no fruits or bombs, back to the menu."""
        self.score_manager = ScoreManager()
        self.fruits = []
        self.bombs = []
        self.frames_since_last_fruit_spawn = 0
        self.frames_since_last_bomb_spawn = 0
        self.trail = BladeTrail()
        self.purple = None
        self.fist_frames = 0
        self.last_purple_time = 0.0
        self.loose_screen = None
        self.state = "menu"

    def spawn_fruit(self):
        self.fruits.append(Fruit())

    def spawn_bomb(self):
        self.bombs.append(Bomb())

    def detect_cut_fruit(self, hand_position):
        for fruit in self.fruits:
            if not fruit.is_cut and fruit.check_collision(hand_position):
                fruit.cut()
                self.score_manager.update_score(10)

    def detect_cut_bomb(self, hand_position):
        for bomb in self.bombs:
            if not bomb.is_cut and bomb.check_collision(hand_position):
                bomb.is_cut = True
                self.state = "game_over"

    def update_trail(self, frame, hand_position):
        """Draws the white blade streak behind the fingertip."""
        h, w = frame.shape[:2]
        if hand_position and not self.hand_tracker.is_fist:
            self.trail.add((int(hand_position.x * w), int(hand_position.y * h)))
        else:
            self.trail.fade()
        self.trail.draw(frame)

    def purple_ready(self):
        return time.time() - self.last_purple_time >= PURPLE_COOLDOWN

    def check_hollow_purple(self):
        """Starts Hollow Purple when a fist is held long enough."""
        if self.hand_tracker.is_fist:
            self.fist_frames += 1
        else:
            self.fist_frames = 0

        if self.fist_frames >= FIST_HOLD_FRAMES and self.purple is None and self.purple_ready():
            self.purple = HollowPurple(self.hand_tracker.palm_center or (0.5, 0.5))
            self.last_purple_time = time.time()
            self.fist_frames = 0

    def clear_fruits(self):
        """Hollow Purple wipes every fruit on screen (10 points each)."""
        for fruit in self.fruits:
            if not fruit.is_cut:
                self.score_manager.update_score(10)
        self.fruits = []

    def display_score(self, frame):
        font = cv2.FONT_HERSHEY_TRIPLEX
        score_text = f"Score: {self.score_manager.get_score()}"
        cv2.putText(frame, score_text, (10, 30), font, 1, (255, 0, 0), 2, cv2.LINE_AA)

    def display_purple_hint(self, frame):
        h = frame.shape[0]
        if self.purple is not None:
            return
        if self.purple_ready():
            text, color = "FIST = HOLLOW PURPLE", (255, 80, 200)
        else:
            left = PURPLE_COOLDOWN - (time.time() - self.last_purple_time)
            text, color = f"Hollow Purple in {left:.0f}s", (160, 160, 160)
        cv2.putText(frame, text, (10, h - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)

    def apply_background(self, frame):
        if self.background is None:
            return
        background_resized = cv2.resize(self.background, (frame.shape[1], frame.shape[0]))
        opacity = 0.4
        cv2.addWeighted(background_resized, opacity, frame, 1 - opacity, 0, frame)

    def run(self):
        self.setup_window()

        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            frame = cv2.flip(frame, 1)
            hand_position = self.hand_tracker.track(frame)

            if self.state == "menu":
                self.menu_screen.draw(frame)
                if hand_position and self.menu_screen.check_start(hand_position):
                    self.state = "playing"

            elif self.state == "playing":
                self.apply_background(frame)

                self.frames_since_last_fruit_spawn += 1
                if self.frames_since_last_fruit_spawn > 20:
                    self.spawn_fruit()
                    self.frames_since_last_fruit_spawn = 0

                self.frames_since_last_bomb_spawn += 1
                if self.frames_since_last_bomb_spawn > 40:
                    self.spawn_bomb()
                    self.frames_since_last_bomb_spawn = 0

                for bomb in self.bombs:
                    bomb.update_position()
                    if not bomb.is_cut:
                        bomb.draw(frame)

                for fruit in self.fruits:
                    fruit.update_position()
                    fruit.draw(frame)

                # remove fruits and bombs that are finished or fell off the screen
                self.fruits = [f for f in self.fruits if not f.finished and not f.off_screen]
                self.bombs = [b for b in self.bombs if not b.off_screen]

                if hand_position:
                    self.detect_cut_fruit(hand_position)
                    self.detect_cut_bomb(hand_position)

                self.update_trail(frame, hand_position)

                # fist -> Hollow Purple
                self.check_hollow_purple()
                if self.purple is not None:
                    if self.purple.update():
                        self.clear_fruits()
                    self.purple.draw(frame)
                    if not self.purple.active:
                        self.purple = None

                self.display_score(frame)
                self.display_purple_hint(frame)

            elif self.state == "game_over":
                if self.loose_screen is None:
                    self.loose_screen = LoseScreen(self.score_manager.get_score())
                self.loose_screen.draw(frame)
                cv2.putText(frame, "Press R to restart, Q to quit", (100, 350),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            self.show_frame(frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            if key == ord('r'):
                self.reset()
            if key == ord('f'):
                self.toggle_fullscreen()
            if key == 27 and self.fullscreen:  # Esc leaves fullscreen
                self.toggle_fullscreen()

        self.cap.release()
        cv2.destroyAllWindows()