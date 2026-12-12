import mysql.connector

def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="bhkanu123",
        database="smartfind_ai"
    )