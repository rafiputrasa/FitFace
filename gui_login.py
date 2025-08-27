import sys
import bcrypt
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
from database import connect_db
from gui_main import MainWindow  

class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Login Admin")
        self.setGeometry(400, 200, 350, 200)
        self.setStyleSheet("background-color: #F5F7FA;")

        layout = QVBoxLayout()

        self.label_title = QLabel("🔐 Admin Login")
        self.label_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #333;")
        layout.addWidget(self.label_title)

        self.input_username = QLineEdit()
        self.input_username.setPlaceholderText("Masukkan Username")
        layout.addWidget(self.input_username)

        self.input_password = QLineEdit()
        self.input_password.setPlaceholderText("Masukkan Password")
        self.input_password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.input_password)

        self.btn_login = QPushButton("Login")
        self.btn_login.setStyleSheet("background-color: #6C63FF; color: white; padding: 8px; border-radius: 5px;")
        self.btn_login.clicked.connect(self.handle_login)
        layout.addWidget(self.btn_login)

        self.setLayout(layout)

    def handle_login(self):
        username = self.input_username.text()
        password = self.input_password.text()

        conn = connect_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admin WHERE username = %s", (username,))
        admin = cursor.fetchone()
        conn.close()

        if admin and bcrypt.checkpw(password.encode(), admin["password"].encode()):
            QMessageBox.information(self, "Sukses", "Login Berhasil!")
            self.open_main_app()
        else:
            QMessageBox.warning(self, "Gagal", "Username atau Password Salah!")

    def open_main_app(self):
        self.main_window = MainWindow()
        self.main_window.show()
        self.close()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())
