import os
import cv2


class LoseScreen:
    """
    Game-over screen. Shows the final score and, if a face is detected,
    writes "GAME OVER" on the player's forehead.
    """

    def __init__(self, final_score):
        self.final_score = final_score

        # Prefer the model shipped with the project, otherwise use the one built into OpenCV
        base_dir = os.path.dirname(os.path.abspath(__file__))
        local_model = os.path.normpath(os.path.join(
            base_dir, "..", "..", "assets", "classicator", "haarcascade_frontalface_default.xml"))
        builtin_model = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

        model_path = local_model if os.path.exists(local_model) else builtin_model
        self.face_cascade = cv2.CascadeClassifier(model_path)

    def draw(self, frame):
        font = cv2.FONT_HERSHEY_TRIPLEX
        score_text = f"Final Score: {self.final_score}"
        cv2.putText(frame, score_text, (150, 300), font, 1, (0, 0, 255), 2)

        # If the face model failed to load, show a plain message instead of crashing
        if self.face_cascade.empty():
            cv2.putText(frame, "GAME OVER", (150, 200), font, 1.5, (0, 0, 255), 2, cv2.LINE_AA)
            return

        gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray_frame, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30))

        if len(faces) == 0:
            cv2.putText(frame, "GAME OVER", (150, 200), font, 1.5, (0, 0, 255), 2, cv2.LINE_AA)
            return

        # Put "GAME OVER" on the forehead of the first detected face
        for (x, y, w, h) in faces:
            text_position = (x + w // 6, y + h // 6)
            cv2.putText(frame, "GAME OVER", text_position, font, 1, (0, 0, 255), 2, cv2.LINE_AA)
            break