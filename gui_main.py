from PyQt5.QtWidgets import (
    QMainWindow, QLabel, QVBoxLayout, QHBoxLayout, QWidget, QPushButton, QGridLayout, QFrame, QApplication
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt, QTimer
import mysql.connector
from datetime import date, timedelta, datetime
import sys

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dashboard Admin")
        self.setGeometry(100, 100, 1000, 600)
        self.setStyleSheet("background-color: #F5F7FA;")

        self.main_widget = QWidget()
        self.main_layout = QVBoxLayout()

        header = QLabel("👋 Selamat Datang di Sistem Absensi Gym")
        header.setFont(QFont("Arial", 20, QFont.Bold))
        header.setStyleSheet("color: #333; padding: 20px;")
        header.setAlignment(Qt.AlignCenter)
        self.main_layout.addWidget(header)

        self.member_card = self.create_stat_card("👥", "Member", "0")
        self.today_card = self.create_stat_card("📅", "Hadir Hari Ini", "0")
        self.monthly_card = self.create_stat_card("💪", "Sesi Bulan Ini", "0")

        stats_layout = QHBoxLayout()
        stats_layout.addWidget(self.member_card)
        stats_layout.addWidget(self.today_card)
        stats_layout.addWidget(self.monthly_card)
        self.main_layout.addLayout(stats_layout)

        menu_layout = QGridLayout()
        menu_layout.addWidget(self.create_menu_button("👥 Data Member", self.open_members), 0, 0)
        menu_layout.addWidget(self.create_menu_button("📸 Absensi", self.open_attendance), 0, 1)
        menu_layout.addWidget(self.create_menu_button("📊 Laporan", self.open_report), 0, 2)
        self.main_layout.addLayout(menu_layout)

        self.main_widget.setLayout(self.main_layout)
        self.setCentralWidget(self.main_widget)

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_dashboard_stats)
        self.timer.start(10000)  

        self.update_dashboard_stats()

    def create_stat_card(self, icon, label, value):
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: white;
                border-radius: 10px;
                padding: 15px;
                border: 1px solid #DDD;
            }
        """)
        layout = QVBoxLayout()
        title = QLabel(f"{icon} {label}")
        title.setFont(QFont("Arial", 12))
        stat = QLabel(value)
        stat.setFont(QFont("Arial", 18, QFont.Bold))
        stat.setAlignment(Qt.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(stat)
        card.setLayout(layout)

        card.stat_label = stat
        return card

    def create_menu_button(self, text, callback):
        btn = QPushButton(text)
        btn.setMinimumHeight(80)
        btn.setFont(QFont("Arial", 14))
        btn.setStyleSheet("""
            QPushButton {
                background-color: #6C63FF;
                color: white;
                border-radius: 10px;
            }
            QPushButton:hover {
                background-color: #5548e0;
            }
        """)
        btn.clicked.connect(callback)
        return btn

    def get_dashboard_stats(self):
        try:
            conn = mysql.connector.connect(
                host="localhost",
                user="root",
                password="",  
                database="gym_db"  
            )
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM members")
            total_members = cursor.fetchone()[0]

            today = date.today().strftime('%Y-%m-%d')
            cursor.execute("SELECT COUNT(*) FROM attendance WHERE DATE(attendance_time) = %s", (today,))
            today_attendance = cursor.fetchone()[0]

            current_day = datetime.today().strftime('%A') 

            first_day = date.today().replace(day=1)
            next_month = (first_day.replace(day=28) + timedelta(days=4)).replace(day=1)

            cursor.execute(
                "SELECT COUNT(*) FROM attendance WHERE attendance_time >= %s AND attendance_time < %s",
                (first_day.strftime("%Y-%m-%d"), next_month.strftime("%Y-%m-%d"))
            )
            monthly_sessions = cursor.fetchone()[0]

            current_month = datetime.today().strftime('%B') 

            conn.close()
            return total_members, today_attendance, monthly_sessions, current_day, current_month

        except mysql.connector.Error as err:
            print(f"❌ MySQL Error: {err}")
            return 0, 0, 0, "", ""

    def update_dashboard_stats(self):
        members, today, month, current_day, current_month = self.get_dashboard_stats()
        self.member_card.stat_label.setText(str(members))
        self.today_card.stat_label.setText(f"{today} ({current_day})")  
        self.monthly_card.stat_label.setText(f"{month} ({current_month})")  

    def open_members(self):
        from gui_members import MemberWindow
        self.member_window = MemberWindow()
        self.member_window.show()

    def open_attendance(self):
        from gui_attendance import AttendanceWindow
        self.attendance_window = AttendanceWindow()
        self.attendance_window.show()

    def open_report(self):
        from gui_report import ReportWindow
        self.report_window = ReportWindow()
        self.report_window.show()

if __name__ == "__main__":
    print("✅ Memulai aplikasi MainWindow...")
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
