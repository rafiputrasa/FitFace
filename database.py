import mysql.connector
from mysql.connector import Error

DB_CONFIG = {
    "host": "localhost",
    "user": "root",  
    "password": "",  
    "database": "gym_db"
}

def connect_db():
    """Membuka koneksi ke database MySQL"""
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        if conn.is_connected():
            print("Berhasil terhubung ke database MySQL")
        return conn
    except Error as e:
        print(f"Error: {e}")
        return None
