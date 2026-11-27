
import os
import sqlite3

import psycopg2
from psycopg2.extras import DictCursor

from dotenv import load_dotenv

load_dotenv()


# If DATABASE_URL exists, use Supabase PostgreSQL.
# Otherwise, use the local SQLite database.
DATABASE_URL = os.environ.get("DATABASE_URL")
DATABASE = "queueless.db"


class DBConnection:

    def __init__(self, connection, is_postgres=False):
        self.connection = connection
        self.is_postgres = is_postgres

    def execute(self, query, params=()):

        if self.is_postgres:
            # PostgreSQL uses %s instead of ?
            query = query.replace("?", "%s")

            # PostgreSQL does not support BEGIN IMMEDIATE.
            if query.strip().upper() == "BEGIN IMMEDIATE":
                query = "BEGIN"

        cursor = self.connection.cursor()
        cursor.execute(query, params)

        return cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def get_db_connection():

    if DATABASE_URL:
        connection = psycopg2.connect(
            DATABASE_URL,
            cursor_factory=DictCursor
        )

        return DBConnection(connection, is_postgres=True)

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    return DBConnection(connection)


def initialize_db():

    connection = get_db_connection()

    if connection.is_postgres:

        # PostgreSQL tables for Supabase
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT DEFAULT 'customer'
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                appointment_date TEXT NOT NULL,
                appointment_time TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_hidden INTEGER DEFAULT 0
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                id SERIAL PRIMARY KEY,
                appointment_id INTEGER NOT NULL
                    REFERENCES appointments(id),
                token_number INTEGER NOT NULL,
                status TEXT DEFAULT 'Waiting'
            )
        """)

        # Safely add the column if an older table exists.
        connection.execute("""
            ALTER TABLE appointments
            ADD COLUMN IF NOT EXISTS is_hidden INTEGER DEFAULT 0
        """)

    else:

        # Existing local SQLite tables
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT DEFAULT 'customer'
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                appointment_date TEXT NOT NULL,
                appointment_time TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_hidden INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                appointment_id INTEGER NOT NULL,
                token_number INTEGER NOT NULL,
                status TEXT DEFAULT 'Waiting',
                FOREIGN KEY (appointment_id)
                    REFERENCES appointments(id)
            )
        """)

        columns = connection.execute(
            "PRAGMA table_info(appointments)"
        ).fetchall()

        column_names = [column["name"] for column in columns]

        if "is_hidden" not in column_names:
            connection.execute("""
                ALTER TABLE appointments
                ADD COLUMN is_hidden INTEGER DEFAULT 0
            """)

            print("is_hidden column added successfully!")

    connection.commit()
    connection.close()

    print("QueueLess database created successfully!")


def add_user(name, email, password):

    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO users (name, email, password)
            VALUES (?, ?, ?)
        """, (name, email, password))

        connection.commit()
        return True

    except (sqlite3.IntegrityError, psycopg2.IntegrityError):
        connection.rollback()
        return False

    finally:
        connection.close()


def get_user_by_email(email):

    connection = get_db_connection()

    try:
        user = connection.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        return user

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_db()
