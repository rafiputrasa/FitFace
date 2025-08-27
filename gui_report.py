
import sys
import mysql.connector
import datetime
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QTableWidget, 
    QTableWidgetItem, QFileDialog, QMessageBox, QComboBox, QLabel, QHBoxLayout, QLineEdit, QDateEdit, QHeaderView
)
from PyQt5.QtGui import QFont, QColor, QPalette
from PyQt5.QtCore import Qt, QDate, QTimer
from database import connect_db
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle
from reportlab.lib import colors
from twilio.rest import Client
from reportlab.lib.pagesizes import letter

class ReportWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Laporan Keanggotaan")
        self.setGeometry(300, 100, 1000, 700)

        layout = QVBoxLayout()

        title = QLabel("📋 Laporan Data Member")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        dropdown_layout = QHBoxLayout()
        self.report_type = QComboBox()
        self.report_type.addItems(["Absensi", "Status Pembayaran"])
        self.report_type.currentIndexChanged.connect(self.load_data)
        self.report_type.setFont(QFont("Arial", 12))
        dropdown_layout.addWidget(QLabel("Pilih Jenis Laporan: "))
        dropdown_layout.addWidget(self.report_type)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Cari Nama Member...")
        self.search_input.textChanged.connect(self.load_data)
        dropdown_layout.addWidget(self.search_input)

        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDate(QDate.currentDate().addMonths(-1))
        self.start_date.dateChanged.connect(self.load_data)

        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDate(QDate.currentDate())
        self.end_date.dateChanged.connect(self.load_data)

        dropdown_layout.addWidget(QLabel("Dari:"))
        dropdown_layout.addWidget(self.start_date)
        dropdown_layout.addWidget(QLabel("Sampai:"))
        dropdown_layout.addWidget(self.end_date)

        layout.addLayout(dropdown_layout)

        self.table = QTableWidget()
        self.table.setStyleSheet("QTableWidget { background-color: #f9f9f9; gridline-color: #d3d3d3; font-size: 12px; }")
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)

        button_layout = QHBoxLayout()
        self.btn_export_excel = QPushButton("\ud83d\udcc2 Ekspor ke Excel")
        self.btn_export_excel.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_export_excel.clicked.connect(self.export_to_excel)

        self.btn_export_pdf = QPushButton("\ud83d\udcc4 Ekspor ke PDF")
        self.btn_export_pdf.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
        self.btn_export_pdf.clicked.connect(self.export_to_pdf)

        button_layout.addWidget(self.btn_export_excel)
        button_layout.addWidget(self.btn_export_pdf)

        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Set timer to send WhatsApp notification automatically every day
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.send_whatsapp_notification)  # Connect to notification function
        self.timer.start(86400000)  # Set to 24 hours (86400000 milliseconds)

        QTimer.singleShot(100, lambda: self.report_type.setCurrentIndex(1))  
        QTimer.singleShot(200, lambda: self.report_type.setCurrentIndex(0))  

    def load_data(self):
        conn = connect_db()
        cursor = conn.cursor()

        search_text = self.search_input.text().lower()
        query_params = []

        if self.report_type.currentText() == "Absensi":
            sql = """
                SELECT a.member_id, m.name, a.attendance_time
                FROM attendance a 
                JOIN members m ON a.member_id = m.member_id
                WHERE 1=1
            """
            
            if search_text:
                sql += " AND LOWER(m.name) LIKE %s"
                query_params.append(f"%{search_text}%")

            sql += " AND DATE(a.attendance_time) BETWEEN %s AND %s"
            query_params.append(self.start_date.date().toString("yyyy-MM-dd"))
            query_params.append(self.end_date.date().toString("yyyy-MM-dd"))

            headers = ["Member ID", "Nama Member", "Waktu Absensi"]
        
        else:
            today = QDate.currentDate().toPyDate()
            upcoming_limit = today + pd.Timedelta(days=3)

            sql = """
                SELECT member_id, name, join_date, due_date
                FROM members
                WHERE 1=1
            """
            
            if search_text:
                sql += " AND LOWER(name) LIKE %s"
                query_params.append(f"%{search_text}%")

            headers = ["Member ID", "Nama Member", "Tanggal Bergabung", "Tanggal Jatuh Tempo"]

        cursor.execute(sql, query_params)
        records = cursor.fetchall()
        conn.close()

        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(records))

        today = QDate.currentDate().toPyDate()
        upcoming_limit = today + pd.Timedelta(days=3)

        for row_idx, row_data in enumerate(records):
            due_date_obj = None
            if self.report_type.currentText() == "Status Pembayaran":
                due_date_obj = row_data[3]  

            for col_idx, cell_data in enumerate(row_data):
                item = QTableWidgetItem(str(cell_data))
                item.setFont(QFont("Arial", 11))

                if self.report_type.currentText() == "Status Pembayaran" and col_idx == 3:
                    if due_date_obj:
                        if due_date_obj == today:
                            item.setBackground(QColor("#FFCDD2"))  
                            item.setToolTip("❗ Masa aktif habis hari ini")
                        elif today < due_date_obj <= upcoming_limit:
                            item.setBackground(QColor("#FFF9C4"))  
                            item.setToolTip("⚠️ Masa aktif akan habis dalam 3 hari")

                self.table.setItem(row_idx, col_idx, item)

            self.table.setColumnHidden(0, True)

    def export_to_excel(self):
        report_type = self.report_type.currentText().lower().replace(" ", "_")
        start_date = self.start_date.date().toString("dd-MMM-yyyy")
        end_date = self.end_date.date().toString("dd-MMM-yyyy")
        file_name = f"laporan_{report_type} {start_date} - {end_date}.xlsx"

        file_path, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan", file_name, "Excel Files (*.xlsx)")
        if file_path:
            df = pd.DataFrame(self.get_table_data()[1:], columns=self.get_table_data()[0])
            df.to_excel(file_path, index=False)
            QMessageBox.information(self, "Sukses", "Laporan berhasil diekspor ke Excel!")
            self.load_data()

    def export_to_pdf(self):
        report_type = self.report_type.currentText().lower().replace(" ", "_")
        start_date = self.start_date.date().toString("dd-MMM-yyyy")
        end_date = self.end_date.date().toString("dd-MMM-yyyy")
        file_name = f"laporan_{report_type} {start_date} - {end_date}.pdf"

        file_path, _ = QFileDialog.getSaveFileName(self, "Simpan Laporan", file_name, "PDF Files (*.pdf)")
        if file_path:
            doc = SimpleDocTemplate(file_path, pagesize=letter)
            data = self.get_table_data()

            table = Table(data)
            table.setStyle(TableStyle([  
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('SIZE', (0, 0), (-1, -1), 10),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige)
            ]))

            elements = [table]
            doc.build(elements)

            QMessageBox.information(self, "Sukses", "Laporan berhasil diekspor ke PDF!")
            self.load_data()

    def get_table_data(self):
        data = []
        headers = [self.table.horizontalHeaderItem(col).text() for col in range(self.table.columnCount()) if not self.table.isColumnHidden(col)]
        data.append(headers)
        for row in range(self.table.rowCount()):
            row_data = []
            for col in range(self.table.columnCount()):
                if not self.table.isColumnHidden(col):
                    item = self.table.item(row, col)
                    row_data.append(item.text() if item else "")
            data.append(row_data)
        return data

if __name__ == "__main__":
    app = QApplication(sys.argv)

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#ffffff"))
    app.setPalette(palette)

    window = ReportWindow()
    window.show()
    sys.exit(app.exec_())
