import cv2
import dlib
import numpy as np
import serial
import time
import os
import sys
import datetime
import mediapipe as mp
from gtts import gTTS
from playsound import playsound
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QMessageBox
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import QTimer, Qt
from database import connect_db
from utils import resource_path
from scipy.spatial import distance as dist

# --- Kirim sinyal ke Arduino
def kirim_perintah_arduino():
    try:
        print("🔁 Menghubungkan ke Arduino di COM3...")
        arduino = serial.Serial('COM3', 9600, timeout=1)
        time.sleep(2)
        arduino.write(b'1')
        print("✅ Sukses kirim ke Arduino!")
        arduino.close()
    except Exception as e:
        print(f"⚠️ Gagal kirim ke Arduino: {e}")

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

# Use resource_path to get the correct file path
shape_predictor_path = resource_path("src\shape_predictor_68_face_landmarks.dat")
face_recognition_model_path = resource_path("src\dlib_face_recognition_resnet_model_v1.dat")

# Initialize dlib models
face_detector = dlib.get_frontal_face_detector()
shape_predictor = dlib.shape_predictor(shape_predictor_path)
face_recognizer = dlib.face_recognition_model_v1(face_recognition_model_path)

# --- Model wajah
# face_detector = dlib.get_frontal_face_detector()
# shape_predictor = dlib.shape_predictor("src\shape_predictor_68_face_landmarks.dat")
# face_recognizer = dlib.face_recognition_model_v1("src\dlib_face_recognition_resnet_model_v1.dat")

# kedipan mata
EYE_AR_THRESH = 0.21
EYE_AR_CONSEC_FRAMES = 2

def eye_aspect_ratio(eye):
    # Jarak vertikal
    A = dist.euclidean(eye[1], eye[5])
    B = dist.euclidean(eye[2], eye[4])
    # Jarak horizontal
    C = dist.euclidean(eye[0], eye[3])
    # EAR
    ear = (A + B) / (2.0 * C)
    return ear

def get_additional_landmarks(landmarks):
    # Titik-titik tambahan yang ingin dipertimbangkan
    jawline = landmarks[0:17]  
    eyebrows_left = landmarks[17:22] 
    eyebrows_right = landmarks[22:27]
    nose_bridge = landmarks[27:30]  
    lower_nose = landmarks[31:35]  
    return jawline, eyebrows_left, eyebrows_right, nose_bridge, lower_nose

class AttendanceWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Absensi Wajah")
        self.setGeometry(300, 100, 700, 550)
        self.setStyleSheet("background-color: #f0f2f5;")  

        layout = QVBoxLayout()
        layout.setContentsMargins(40, 20, 40, 20)
        layout.setSpacing(20)

        self.label = QLabel("🔄 Menunggu kamera diaktifkan...")
        self.label.setStyleSheet("font-size: 18px; font-weight: bold; color: #333;")
        self.label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 16px; color: #333;")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        self.video_label = QLabel()
        self.video_label.setFixedHeight(350)
        self.video_label.setStyleSheet("""
            background-color: #ddd;
            border: 2px solid #bbb;
            border-radius: 10px;
        """)
        layout.addWidget(self.video_label)

        self.btn_start = QPushButton("📸 Mulai Absensi")
        self.btn_start.setFixedHeight(50)
        self.btn_start.setStyleSheet("""
            QPushButton {
                background-color: #6C63FF;
                color: white;
                border-radius: 25px;
                font-size: 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5a52d4;
            }
        """)
        self.btn_start.clicked.connect(self.start_camera)
        layout.addWidget(self.btn_start)

        self.setLayout(layout)
        
        self.cap = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_frame)
        self.absen_sukses = False
        self.prev_position = None
        self.liveness_counter = 0
        self.frame_count = 0
        self.blink_counter = 0
        self.blinked = False
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(refine_landmarks=True)

    def start_camera(self):
        self.absen_sukses = False
        self.cap = cv2.VideoCapture(0)
        self.timer.start(30)

    def closeEvent(self, event):
        print("🛑 Menutup jendela absensi...")
        self.stop_camera()
        event.accept()

    def stop_camera(self):
        if self.timer.isActive():
            self.timer.stop()
        if self.cap:
            if self.cap.isOpened():
                self.cap.release()
            self.cap = None
        self.label.setText("✅ Absensi Dihentikan dan Kamera Dimatikan")

    def update_frame(self):
        if self.absen_sukses:
            self.stop_camera()
            return
        ret, frame = self.cap.read()
        if not ret:
            return

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(frame_rgb)
        self.frame_count += 1

        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                h, w, _ = frame.shape
                landmarks = [(int(p.x * w), int(p.y * h)) for p in face_landmarks.landmark]

                right_eye_idx = [33, 160, 158, 133, 153, 144]
                left_eye_idx = [362, 385, 387, 263, 373, 380]  
                right_eye = [landmarks[i] for i in right_eye_idx]
                left_eye = [landmarks[i] for i in left_eye_idx]

                ear_right = eye_aspect_ratio(right_eye)
                ear_left = eye_aspect_ratio(left_eye)

                if ear_right < EYE_AR_THRESH or ear_left < EYE_AR_THRESH:
                    self.blink_counter += 1
                else:
                    if self.blink_counter >= EYE_AR_CONSEC_FRAMES:
                        self.blinked = True
                    self.blink_counter = 0

                top_lip = landmarks[13]
                bottom_lip = landmarks[14]
                mar = np.linalg.norm(np.array(top_lip) - np.array(bottom_lip))

                nose_tip = landmarks[1]
                if self.prev_position:
                    dx = abs(nose_tip[0] - self.prev_position[0])
                    dy = abs(nose_tip[1] - self.prev_position[1])
                    if dx > 2 or dy > 2:
                        self.liveness_counter += 1
                self.prev_position = nose_tip

                # Mendapatkan fitur wajah tambahan untuk verifikasi
                jawline, eyebrows_left, eyebrows_right, nose_bridge, lower_nose = get_additional_landmarks(landmarks)

                # Visualisasi fitur wajah (opsional)
                for point in jawline + eyebrows_left + eyebrows_right + nose_bridge + lower_nose:
                    cv2.circle(frame, point, 1, (0, 255, 0), -1)

                if self.liveness_counter >= 3 and self.frame_count >= 10:
                    if self.blinked or mar > 20: 
                        x_coords = [p[0] for p in landmarks]
                        y_coords = [p[1] for p in landmarks]
                        x1, y1 = min(x_coords), min(y_coords)
                        x2, y2 = max(x_coords), max(y_coords)
                        face_roi = frame_rgb[y1:y2, x1:x2]

                        dets = face_detector(frame_rgb, 1)
                        if dets:
                            shape = shape_predictor(frame_rgb, dets[0])
                            face_encoding = np.array(face_recognizer.compute_face_descriptor(frame_rgb, shape))
                            matched_id, confidence = self.match_face(face_encoding)
                            self.blinked = False
                            self.liveness_counter = 0

                            if matched_id:
                                self.record_attendance(matched_id)
                                self.absen_sukses = True
                                return
                            else:
                                self.label.setText("❌ Wajah Tidak Dikenali / Belum Terdaftar sebagai Member")
                                QMessageBox.warning(self, "Peringatan", "Wajah tidak terdaftar sebagai member. Silakan registrasi.")
                                self.stop_camera()  
                                return
                        else:
                            self.label.setText("⚠️ Gagal mendeteksi wajah. Coba pastikan wajah terlihat jelas.")
                            QMessageBox.warning(self, "Peringatan", "Gagal mendeteksi wajah. Coba periksa posisi wajah atau pencahayaan.")
                            self.stop_camera()  
                            return
                    else:
                        self.label.setText("👁 Kedipkan mata / Senyum untuk verifikasi")
                else:
                    self.label.setText("👀 Gerakkan wajah sedikit (verifikasi liveness)")

        qimg = QImage(frame_rgb, frame_rgb.shape[1], frame_rgb.shape[0], QImage.Format_RGB888)
        self.video_label.setPixmap(QPixmap.fromImage(qimg))

    def match_face(self, encoding):
        conn = connect_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT member_id, encoding FROM face_encodings")
        records = cursor.fetchall()
        conn.close()

        known_encodings = []
        known_ids = []

        for record in records:
            known_encodings.append(np.frombuffer(record["encoding"], dtype=np.float64))
            known_ids.append(record["member_id"])

        if not known_encodings:
            return None, 0.0  

        distances = [np.linalg.norm(encoding - enc) for enc in known_encodings]
        best_match_idx = np.argmin(distances)
        best_distance = distances[best_match_idx]

        threshold = 0.4  
        is_match = best_distance < threshold

        if is_match:
            confidence = 1 - (best_distance / threshold)  
            return known_ids[best_match_idx], confidence
        return None, 0.0

    def record_attendance(self, member_id):
        today = datetime.date.today()

        conn = connect_db()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT name, due_date FROM members WHERE member_id = %s", (member_id,))
        result = cursor.fetchone()
        due_date = result["due_date"]
        member_name = result["name"]

        cursor.execute("INSERT INTO attendance (member_id, attendance_time) VALUES (%s, NOW())", (member_id,))
        conn.commit()
        conn.close()

        self.status_label.setText(f"✔ {member_name} berhasil absen (ID {member_id})")

        if due_date == today:
            alert_text = f"Perhatian! Masa aktif {member_name} habis hari ini. Silakan lakukan pembayaran ulang."
            tts = gTTS(text=alert_text, lang='id')
            tts.save("alert_due.mp3")
            playsound("alert_due.mp3")

            QMessageBox.warning(
                self, "Masa Aktif Habis",
                f"❗ Masa aktif {member_name} (ID {member_id}) habis hari ini.\nMohon informasikan untuk perpanjangan."
            )
            
            return
            
        kirim_perintah_arduino()

        self.stop_camera()

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    window = AttendanceWindow()
    window.show()
    sys.exit(app.exec())
