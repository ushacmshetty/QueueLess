
import sqlite3

DATABASE = "queueless.db"


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_db():
    connection = get_db_connection()

    # Users table
    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'customer'
        )
    """)

    # Appointments table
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

    # Queue table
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

    # Safely update existing databases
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

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_user_by_email(email):
    connection = get_db_connection()

    user = connection.execute("""
        SELECT * FROM users WHERE email = ?
    """, (email,)).fetchone()

    connection.close()
    return user



if __name__ == "__main__":
    initialize_db()
