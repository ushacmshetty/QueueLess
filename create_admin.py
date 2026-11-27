
from database import (
    initialize_db,
    get_db_connection,
    get_user_by_email,
    add_user
)
from werkzeug.security import generate_password_hash
from getpass import getpass

initialize_db()

print("\n===== QueueLess Admin Account Setup =====\n")

name = input("Enter admin name: ").strip()
email = input("Enter admin email: ").strip().lower()
password = getpass("Enter admin password: ")

if not name or not email or len(password) < 8:
    print("Please provide all details. Password must be at least 8 characters.")
else:
    existing_user = get_user_by_email(email)

    if existing_user:
        print("This email already exists. Use a different email.")
    else:
        hashed_password = generate_password_hash(password)

        if add_user(name, email, hashed_password):
            connection = get_db_connection()

            connection.execute("""
                UPDATE users
                SET role = 'admin'
                WHERE email = ?
            """, (email,))

            connection.commit()
            connection.close()

            print("\nAdmin account created successfully!")
        else:
            print("Unable to create admin account.")
