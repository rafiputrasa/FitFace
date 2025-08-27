import sys
import cv2
import numpy as np
import face_recognition
import time
import os
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QLabel, QDialog, QLineEdit,
    QDateEdit, QMessageBox, QProgressBar, QHeaderView
)
from PyQt5.QtGui import QFont, QIcon, QColor, QMovie
from PyQt5.QtCore import Qt, QDate, QTimer
from database import connect_db
from gtts import gTTS
from playsound import playsound

class MemberWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kelola Data Member")
        self.setGeometry(200, 200, 900, 600)
        self.setStyleSheet("background-color: #F5F7FA;")

        layout = QVBoxLayout()

        self.label_title = QLabel("📋 Data Member")
        self.label_title.setFont(QFont("Arial", 18, QFont.Bold))
        self.label_title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.label_title)

        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Cari Member...")
        self.search_input.setStyleSheet("padding: 8px; font-size: 14px;")
        self.search_input.textChanged.connect(self.filter_table)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["ID", "Nama", "Telepon", "Join Date", "Due Date", "Edit", "Hapus"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setColumnHidden(0, True)  # Hide ID
        self.table.setStyleSheet("""
            QTableWidget { background-color: white; font-size: 14px; }
            QHeaderView::section { background-color: #6C63FF; color: white; font-size: 14px; padding: 5px; }
        """)
        layout.addWidget(self.table)

        self.btn_add = QPushButton("➕ Tambah Member")
        self.btn_add.setStyleSheet("""
            QPushButton {
                background-color: #6C63FF; color: white; font-size: 14px; padding: 10px;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #5548e0;
            }
        """)
        self.btn_add.clicked.connect(self.add_member)
        layout.addWidget(self.btn_add)

        self.setLayout(layout)
        self.load_data()

    def load_data(self):
        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("SELECT member_id, name, phone, join_date, due_date FROM members")
        members = cursor.fetchall()
        conn.close()

        self.table.setRowCount(len(members))
        for row_idx, row_data in enumerate(members):
            for col_idx, cell_data in enumerate(row_data):
                self.table.setItem(row_idx, col_idx, QTableWidgetItem(str(cell_data)))

            btn_edit = QPushButton()
            btn_edit.setIcon(QIcon("assets/edit.png"))
            btn_edit.clicked.connect(lambda _, r=row_idx: self.edit_member(r))
            self.table.setCellWidget(row_idx, 5, btn_edit)

            btn_delete = QPushButton()
            btn_delete.setIcon(QIcon("assets/delete.png"))
            btn_delete.clicked.connect(lambda _, r=row_idx: self.delete_member(r))
            self.table.setCellWidget(row_idx, 6, btn_delete)

    def add_member(self):
        dialog = AddMemberDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_data()

    def edit_member(self, row):
        member_id = int(self.table.item(row, 0).text())
        name = self.table.item(row, 1).text()
        phone = self.table.item(row, 2).text()
        due_date = self.table.item(row, 4).text()

        dialog = EditMemberDialog(member_id, name, phone, due_date, self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_data()

    def delete_member(self, row):
        member_id = int(self.table.item(row, 0).text())

        reply = QMessageBox.question(
            self, "Konfirmasi",
            "Apakah kamu yakin ingin menghapus member ini BESERTA semua data absensi dan wajahnya?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.No:
            return

        conn = connect_db()
        cursor = conn.cursor()
        try:
            cursor.execute("DELETE FROM face_encodings WHERE member_id = %s", (member_id,))
            cursor.execute("DELETE FROM attendance WHERE member_id = %s", (member_id,))
            cursor.execute("DELETE FROM members WHERE member_id = %s", (member_id,))
            conn.commit()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menghapus: {e}")
        finally:
            conn.close()
            self.load_data()

    def filter_table(self):
        query = self.search_input.text().lower()
        for row in range(self.table.rowCount()):
            match = False
            for col in range(1, 5):
                item = self.table.item(row, col)
                if item and query in item.text().lower():
                    match = True
                    break
            self.table.setRowHidden(row, not match)

class AddMemberDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tambah Member")
        self.setGeometry(400, 250, 400, 350)

        layout = QVBoxLayout()

        self.label_name = QLabel("Nama:")
        self.input_name = QLineEdit()
        layout.addWidget(self.label_name)
        layout.addWidget(self.input_name)

        self.label_phone = QLabel("Telepon:")
        self.input_phone = QLineEdit()
        layout.addWidget(self.label_phone)
        layout.addWidget(self.input_phone)

        self.label_due_date = QLabel("Due Date:")
        self.input_due_date = QDateEdit()
        self.input_due_date.setCalendarPopup(True)
        self.input_due_date.setDate(QDate.currentDate().addDays(7))
        layout.addWidget(self.label_due_date)
        layout.addWidget(self.input_due_date)

        self.btn_save = QPushButton("Simpan Data")
        self.btn_save.setStyleSheet("background-color: #28a745; color: white; padding: 8px; border-radius: 5px;")
        self.btn_save.clicked.connect(self.save_member)
        layout.addWidget(self.btn_save)

        self.setLayout(layout)

    def save_member(self):
        name = self.input_name.text()
        phone = self.input_phone.text()
        due_date = self.input_due_date.date().toString("yyyy-MM-dd")

        if not name or not phone:
            QMessageBox.warning(self, "Validasi", "Nama dan Telepon wajib diisi.")
            return

        encodings, captured_faces = self.register_face(name)
        if not encodings:
            QMessageBox.warning(self, "Gagal", "Tidak ada wajah yang terekam. Registrasi dibatalkan.")
            return

        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO members (name, phone, join_date, due_date) VALUES (%s, %s, CURDATE(), %s)",
            (name, phone, due_date)
        )
        self.member_id = cursor.lastrowid

        for encoding in encodings:
            encoding_array = np.array(encoding, dtype=np.float64)
            cursor.execute(
                "INSERT INTO face_encodings (member_id, encoding) VALUES (%s, %s)",
                (self.member_id, np.array(encoding).tobytes())
            )

        conn.commit()
        conn.close()

        os.makedirs("dataset", exist_ok=True)
        for i, img in enumerate(captured_faces):
            filename = f"{name.replace(' ', '_')}_{self.member_id:03}_{i+1:02}.jpg"
            cv2.imwrite(os.path.join("dataset", filename), img)

        QMessageBox.information(self, "Sukses", "Member dan data wajah berhasil disimpan!")
        self.parent().load_data()
        self.accept()

    # def register_face(self, name):
    #     cap = cv2.VideoCapture(0)
    #     encodings = []
    #     face_images = []
    #     capture_count = 0
    #     target_capture = 30

    #     progress_bar = QProgressBar()
    #     progress_bar.setMaximum(target_capture)
    #     progress_bar.setStyleSheet("QProgressBar {margin: 10px; height: 20px;}")
    #     self.layout().addWidget(progress_bar)

    #     instruction = "Hadapkan wajah ke depan."
    #     tts = gTTS(text=instruction, lang='id')
    #     file_path = "instruksi_depan.mp3"
    #     tts.save(file_path)
    #     playsound(file_path)
    #     os.remove(file_path)

    #     while capture_count < target_capture:
    #         ret, frame = cap.read()
    #         if not ret:
    #             continue

    #         rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    #         face_locations = face_recognition.face_locations(rgb_frame)
    #         face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

    #         if face_encodings and face_locations:
    #             encoding = face_encodings[0]
    #             top, right, bottom, left = face_locations[0]

    #             if len(encodings) == 0 or all(np.linalg.norm(encoding - e) > 0.05 for e in encodings):
    #                 encodings.append(encoding)
    #                 face_image = frame[top:bottom, left:right]
    #                 resized = cv2.resize(face_image, (128, 128))
    #                 face_images.append(resized)
    #                 capture_count += 1
    #                 progress_bar.setValue(capture_count)
    #                 print(f"[{capture_count}] Wajah disimpan.")
    #                 time.sleep(0.3)  

    #         cv2.putText(frame, f"Ambil Wajah {capture_count}/{target_capture}", (10, 30),
    #                     cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
    #         cv2.imshow("Registrasi Wajah", frame)
    #         if cv2.waitKey(1) & 0xFF == ord('q'):
    #             break

    #     cap.release()
    #     cv2.destroyAllWindows()
    #     return encodings, face_images

    def register_face(self, name):
        cap = cv2.VideoCapture(0)
        encodings = []
        face_images = []
        captured = False

        instruction = "Hadapkan wajah ke depan."
        tts = gTTS(text=instruction, lang='id')
        file_path = "instruksi_depan.mp3"
        tts.save(file_path)
        playsound(file_path)
        os.remove(file_path)

        while not captured:
            ret, frame = cap.read()
            if not ret:
                continue

            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_frame)
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)

            if face_encodings and face_locations:
                encoding = face_encodings[0]
                top, right, bottom, left = face_locations[0]

                # simpan encoding
                encodings.append(encoding)

                # simpan crop wajah untuk ditampilkan atau dicek
                face_image = frame[top:bottom, left:right]
                resized = cv2.resize(face_image, (128, 128))
                face_images.append(resized)

                captured = True
                print("[OK] 1 wajah berhasil ditangkap.")
                cv2.imshow("Registrasi Wajah", frame)
                cv2.waitKey(1000)  # tampilkan 1 detik

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()
        return encodings, face_images

class EditMemberDialog(QDialog):
    def __init__(self, member_id, name, phone, due_date, parent=None):
        super().__init__(parent)
        self.member_id = member_id
        self.setWindowTitle("Edit Member")
        self.setGeometry(350, 250, 350, 250)

        layout = QVBoxLayout()

        self.label_name = QLabel("Nama:")
        self.input_name = QLineEdit(name)
        layout.addWidget(self.label_name)
        layout.addWidget(self.input_name)

        self.label_phone = QLabel("Telepon:")
        self.input_phone = QLineEdit(phone)
        layout.addWidget(self.label_phone)
        layout.addWidget(self.input_phone)

        self.label_due_date = QLabel("Due Date:")
        self.input_due_date = QDateEdit()
        self.input_due_date.setCalendarPopup(True)
        self.input_due_date.setDate(QDate.fromString(due_date, "yyyy-MM-dd"))
        layout.addWidget(self.label_due_date)
        layout.addWidget(self.input_due_date)

        self.btn_save = QPushButton("Simpan Perubahan")
        self.btn_save.setStyleSheet("background-color: #28a745; color: white; padding: 8px; border-radius: 5px;")
        self.btn_save.clicked.connect(self.save_changes)
        layout.addWidget(self.btn_save)

        self.setLayout(layout)

    def save_changes(self):
        new_name = self.input_name.text()
        new_phone = self.input_phone.text()
        new_due_date = self.input_due_date.date().toString("yyyy-MM-dd")

        conn = connect_db()
        cursor = conn.cursor()
        cursor.execute("UPDATE members SET name = %s, phone = %s, due_date = %s WHERE member_id = %s",
                       (new_name, new_phone, new_due_date, self.member_id))
        conn.commit()
        conn.close()
        self.parent().load_data()
        self.accept()
        QMessageBox.information(self, "Sukses", "Data berhasil diperbarui!")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MemberWindow()
    window.show()
    sys.exit(app.exec())
