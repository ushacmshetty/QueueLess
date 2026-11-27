import os
import smtplib

from email.message import EmailMessage
from dotenv import load_dotenv
from datetime import date, datetime, timedelta

import json
import urllib.request
import urllib.error

load_dotenv()






from flask import (
    Flask, render_template, request,
    redirect, session, flash, jsonify
)

from werkzeug.security import (
    generate_password_hash, check_password_hash
)



from database import (
    initialize_db,
    add_user,
    get_user_by_email,
    get_db_connection
)

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "local-development-key"
)

from flask_wtf.csrf import CSRFProtect
csrf = CSRFProtect(app)

initialize_db()


def is_logged_in():
    return "user_id" in session


def is_admin():
    return is_logged_in() and session.get("role") == "admin"




def send_resend_email(customer_email, subject, message):

    api_key = os.environ.get("RESEND_API_KEY")

    if not api_key:
        print("Resend API key is missing.")
        return False

    email_data = {
        "from": "QueueLess <onboarding@resend.dev>",
        "to": ["usha.cmpro@gmail.com"],
        "subject": subject,
        "text": message
    }
    print("Testing email recipient:", email_data["to"])

    try:
        data = json.dumps(email_data).encode("utf-8")

        request = urllib.request.Request(
            "https://api.resend.com/emails",
            data=data,
            headers={
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "QueueLess-App/1.0"
},
            method="POST"
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            print("Email sent successfully through Resend!")
            return response.status in (200, 201, 202)

    except urllib.error.HTTPError as error:
        print("Resend error:", error.read().decode())
        return False

    except Exception as error:
        print("Email sending failed:", error)
        return False


def send_token_email(customer_name, customer_email, token_number):

    subject = "Your QueueLess Token Has Been Called"

    message = f"""
Hello {customer_name},

Your token {token_number} has been called.

Please proceed to the counter.

Thank you,
QueueLess Team
"""

    return send_resend_email(customer_email, subject, message)


def send_booking_confirmation_email(
    customer_name,
    customer_email,
    token_number,
    appointment_date,
    appointment_time
):

    subject = "QueueLess Appointment Confirmation"

    message = f"""
Hello {customer_name},

Your appointment has been booked successfully!

Token: {token_number}
Date: {appointment_date}
Time: {appointment_time}

Thank you,
QueueLess Team
"""

    return send_resend_email(customer_email, subject, message)




@app.route("/")
def home():
    return render_template("index.html")


# CUSTOMER REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect("/register")

        if len(password) < 6:
            flash("Password must contain at least 6 characters.")
            return redirect("/register")

        hashed_password = generate_password_hash(password)

        if add_user(name, email, hashed_password):
            flash("Registration successful! Please login.")
            return redirect("/login")

        flash("This email is already registered.")
        return redirect("/register")

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        user = get_user_by_email(email)

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                return redirect("/admin")

            return redirect("/dashboard")

        flash("Invalid email or password.")

    return render_template("login.html")


# CUSTOMER DASHBOARD
@app.route("/dashboard")
def dashboard():

    if not is_logged_in():
        return redirect("/login")

    if is_admin():
        return redirect("/admin")

    return render_template(
        "dashboard.html",
        user_name=session["user_name"]
    )



# BOOK APPOINTMENT

@app.route("/book", methods=["GET", "POST"])
def book_appointment():

    if not is_logged_in():
        return redirect("/login")

    if is_admin():
        return redirect("/admin")

    if request.method == "POST":

        appointment_date = request.form["appointment_date"]
        appointment_time = request.form["appointment_time"]

        try:
            selected_date = date.fromisoformat(appointment_date)

            if selected_date < date.today():
                flash("Please select today or a future date.")
                return redirect("/book")

            if not appointment_time:
                flash("Please select an appointment time.")
                return redirect("/book")

            if selected_date == date.today():
                current_time = datetime.now().strftime("%H:%M")

                if appointment_time <= current_time:
                    flash("Please select a future appointment time.")
                    return redirect("/book")

        except ValueError:
            flash("Invalid appointment date.")
            return redirect("/book")

        connection = get_db_connection()
        booked_appointment = None

        try:

            if connection.is_postgres:
                connection.execute("BEGIN")

                # Prevent simultaneous bookings from generating
                # duplicate tokens for the same date.
                connection.execute("""
                    SELECT pg_advisory_xact_lock(hashtext(?))
                """, (appointment_date,))

            else:
                connection.execute("BEGIN IMMEDIATE")

            # Check whether this time slot is already booked
            existing_booking = connection.execute("""
                SELECT a.id
                FROM appointments a
                JOIN queue q ON a.id = q.appointment_id
                WHERE a.appointment_date = ?
                AND a.appointment_time = ?
                AND q.status != 'Cancelled'
            """, (appointment_date, appointment_time)).fetchone()

            if existing_booking:
                connection.rollback()
                flash(
                    "Sorry! This time slot is already booked. "
                    "Please choose another time."
                )
                return redirect("/book")

            # Generate next token number
            result = connection.execute("""
                SELECT COALESCE(MAX(q.token_number), 0) + 1
                AS next_token
                FROM queue q
                JOIN appointments a
                ON q.appointment_id = a.id
                WHERE a.appointment_date = ?
            """, (appointment_date,)).fetchone()

            token_number = result["next_token"]

            # Save appointment and retrieve its ID
            cursor = connection.execute("""
                INSERT INTO appointments
                (user_id, appointment_date, appointment_time)
                VALUES (?, ?, ?)
                RETURNING id
            """, (
                session["user_id"],
                appointment_date,
                appointment_time
            ))

            appointment_id = cursor.fetchone()["id"]

            # Save queue token
            connection.execute("""
                INSERT INTO queue
                (appointment_id, token_number, status)
                VALUES (?, ?, 'Waiting')
            """, (appointment_id, token_number))

            # Get customer details
            customer = connection.execute("""
                SELECT name, email
                FROM users
                WHERE id = ?
            """, (session["user_id"],)).fetchone()

            booked_appointment = {
                "name": customer["name"],
                "email": customer["email"],
                "token": f"A-{token_number:03d}",
                "date": appointment_date,
                "time": appointment_time
            }

            connection.commit()

        except Exception as error:
            connection.rollback()
            print("Booking error:", error)
            flash("Booking failed. Please try again.")
            return redirect("/book")

        finally:
            connection.close()

        # Send confirmation email
        if booked_appointment:

            email_sent = send_booking_confirmation_email(
                booked_appointment["name"],
                booked_appointment["email"],
                booked_appointment["token"],
                booked_appointment["date"],
                booked_appointment["time"]
            )

            if email_sent:
                flash(
                    f"Appointment booked! Token: "
                    f"{booked_appointment['token']}. "
                    "Confirmation email sent!"
                )
            else:
                flash(
                    f"Appointment booked! Token: "
                    f"{booked_appointment['token']}. "
                    "But confirmation email could not be sent."
                )

        return redirect("/my-appointments")

    return render_template(
        "book.html",
        today=date.today().isoformat()
    )





@app.route("/reschedule-appointment/<int:appointment_id>", methods=["POST"])
def reschedule_appointment(appointment_id):

    if not is_logged_in() or is_admin():
        return redirect("/login")

    new_date = request.form.get("appointment_date")
    new_time = request.form.get("appointment_time")

    try:
        selected_date = date.fromisoformat(new_date)

        if selected_date < date.today():
            flash("Please select today or a future date.")
            return redirect("/my-appointments")

        if not new_time:
            flash("Please select an appointment time.")
            return redirect("/my-appointments")

        if selected_date == date.today():
            current_time = datetime.now().strftime("%H:%M")

            if new_time <= current_time:
                flash("Please select a future appointment time.")
                return redirect("/my-appointments")

    except (ValueError, TypeError):
        flash("Invalid appointment date.")
        return redirect("/my-appointments")

    connection = get_db_connection()
    updated_appointment = None

    try:

        if connection.is_postgres:
            connection.execute("BEGIN")
            connection.execute("""
                SELECT pg_advisory_xact_lock(hashtext(?))
            """, (new_date,))
        else:
            connection.execute("BEGIN IMMEDIATE")

        appointment = connection.execute("""
            SELECT
                a.id,
                a.appointment_date,
                q.token_number,
                q.status,
                u.name,
                u.email
            FROM appointments a
            JOIN queue q ON a.id = q.appointment_id
            JOIN users u ON a.user_id = u.id
            WHERE a.id = ?
            AND a.user_id = ?
        """, (
            appointment_id,
            session["user_id"]
        )).fetchone()

        if appointment is None:
            connection.rollback()
            flash("Appointment not found.")

        elif appointment["status"] != "Waiting":
            connection.rollback()
            flash("Only waiting appointments can be rescheduled.")

        else:

            # Check whether the new slot is already booked
            existing_booking = connection.execute("""
                SELECT a.id
                FROM appointments a
                JOIN queue q ON a.id = q.appointment_id
                WHERE a.appointment_date = ?
                AND a.appointment_time = ?
                AND q.status != 'Cancelled'
                AND a.id != ?
            """, (
                new_date,
                new_time,
                appointment_id
            )).fetchone()

            if existing_booking:
                connection.rollback()
                flash("This time slot is already booked. Choose another.")
            else:

                # Keep the token if the date is unchanged
                if new_date == appointment["appointment_date"]:
                    new_token = appointment["token_number"]

                else:
                    result = connection.execute("""
                        SELECT COALESCE(MAX(q.token_number), 0) + 1
                        AS next_token
                        FROM queue q
                        JOIN appointments a
                        ON q.appointment_id = a.id
                        WHERE a.appointment_date = ?
                    """, (new_date,)).fetchone()

                    new_token = result["next_token"]

                connection.execute("""
                    UPDATE appointments
                    SET appointment_date = ?,
                        appointment_time = ?
                    WHERE id = ?
                    AND user_id = ?
                """, (
                    new_date,
                    new_time,
                    appointment_id,
                    session["user_id"]
                ))

                connection.execute("""
                    UPDATE queue
                    SET token_number = ?
                    WHERE appointment_id = ?
                """, (new_token, appointment_id))

                updated_appointment = {
                    "name": appointment["name"],
                    "email": appointment["email"],
                    "token": f"A-{new_token:03d}",
                    "date": new_date,
                    "time": new_time
                }

                connection.commit()

    except Exception as error:
        connection.rollback()
        print("Rescheduling error:", error)
        flash("Unable to reschedule appointment.")

    finally:
        connection.close()

    if updated_appointment:

        email_sent = send_booking_confirmation_email(
            updated_appointment["name"],
            updated_appointment["email"],
            updated_appointment["token"],
            updated_appointment["date"],
            updated_appointment["time"]
        )

        if email_sent:
            flash(
                f"Appointment rescheduled successfully! "
                f"Your new token is {updated_appointment['token']}. "
                "Confirmation email sent!"
            )
        else:
            flash(
                f"Appointment rescheduled successfully! "
                f"Your new token is {updated_appointment['token']}. "
                "Email could not be sent."
            )

    return redirect("/my-appointments")





# CUSTOMER APPOINTMENTS
@app.route("/my-appointments")
def my_appointments():

    if not is_logged_in():
        return redirect("/login")

    if is_admin():
        return redirect("/admin")

    connection = get_db_connection()

    appointments = connection.execute("""
        SELECT
            a.id,
            a.appointment_date,
            a.appointment_time,
            q.token_number,
            q.status,

            CASE
                WHEN q.status = 'Waiting' THEN (
                    SELECT COUNT(*)
                    FROM queue q2
                    JOIN appointments a2
                    ON q2.appointment_id = a2.id
                    WHERE a2.appointment_date = a.appointment_date
                    AND q2.token_number < q.token_number
                    AND q2.status = 'Waiting'
                )
                ELSE 0
            END AS people_ahead

        FROM appointments a
        JOIN queue q ON a.id = q.appointment_id
        WHERE a.user_id = ?
        AND a.is_hidden = 0

        ORDER BY a.appointment_date DESC,
                 a.appointment_time DESC
    """, (session["user_id"],)).fetchall()

    connection.close()

    return render_template(
        "my_appointments.html",
        appointments=appointments
    )


# ADMIN DASHBOARD
@app.route("/admin")
def admin_dashboard():

    if not is_admin():
        return redirect("/login")

    connection = get_db_connection()

    appointments = connection.execute("""
        SELECT
            a.id,
            u.name,
            u.email,
            a.appointment_date,
            a.appointment_time,
            q.token_number,
            q.status

        FROM appointments a

        JOIN users u ON a.user_id = u.id

        JOIN queue q ON a.id = q.appointment_id
        WHERE q.status != 'Cancelled'

        ORDER BY
            a.appointment_date DESC,
            a.appointment_time ASC,
            q.token_number ASC
    """).fetchall()

    total = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status != 'Cancelled'
    """).fetchone()[0]

    waiting = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Waiting'
    """).fetchone()[0]

    serving = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Serving'
    """).fetchone()[0]

    completed = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Completed'
    """).fetchone()[0]

    connection.close()

    return render_template(
        "admin.html",
        appointments=appointments,
        total=total,
        waiting=waiting,
        serving=serving,
        completed=completed,
        admin_name=session["user_name"]
    )


# CALL NEXT CUSTOMER

@app.route("/admin/next", methods=["POST"])
def call_next():

    if not is_admin():
        return redirect("/login")

    connection = get_db_connection()
    called_customer = None

    try:

        today = date.today().isoformat()

        if connection.is_postgres:
            connection.execute("BEGIN")
            connection.execute("""
                SELECT pg_advisory_xact_lock(hashtext(?))
            """, ("call-next-" + today,))
        else:
            connection.execute("BEGIN IMMEDIATE")

        current = connection.execute("""
            SELECT q.id
            FROM queue q
            JOIN appointments a ON q.appointment_id = a.id
            WHERE a.appointment_date = ?
            AND q.status = 'Serving'
            LIMIT 1
        """, (today,)).fetchone()

        if current:
            flash("Complete the current appointment before calling next.")

        else:

            next_customer = connection.execute("""
                SELECT
                    q.id,
                    q.token_number,
                    u.name,
                    u.email
                FROM queue q
                JOIN appointments a ON q.appointment_id = a.id
                JOIN users u ON a.user_id = u.id
                WHERE a.appointment_date = ?
                AND q.status = 'Waiting'
                ORDER BY a.appointment_time ASC,
                         q.token_number ASC
                LIMIT 1
            """, (today,)).fetchone()

            if next_customer:

                connection.execute("""
                    UPDATE queue
                    SET status = 'Serving'
                    WHERE id = ?
                """, (next_customer["id"],))

                called_customer = {
                    "name": next_customer["name"],
                    "email": next_customer["email"],
                    "token": f"A-{next_customer['token_number']:03d}"
                }

            else:
                flash("No waiting appointments for today.")

        connection.commit()

    except Exception as error:
        connection.rollback()
        print("Queue update error:", error)
        flash("Unable to update the queue.")

    finally:
        connection.close()

    if called_customer:

        email_sent = send_token_email(
            called_customer["name"],
            called_customer["email"],
            called_customer["token"]
        )

        if email_sent:
            flash(
                f"{called_customer['token']} is now serving. "
                "Email notification sent!"
            )
        else:
            flash(
                f"{called_customer['token']} is now serving, "
                "but email notification could not be sent."
            )

    return redirect("/admin")



# COMPLETE APPOINTMENT
@app.route("/admin/complete/<int:appointment_id>", methods=["POST"])
def complete_appointment(appointment_id):

    if not is_admin():
        return redirect("/login")

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE queue
        SET status = 'Completed'
        WHERE appointment_id = ?
        AND status = 'Serving'
    """, (appointment_id,))

    connection.commit()
    connection.close()

    if result.rowcount:
        flash("Appointment marked as completed!")
    else:
        flash("Only a serving appointment can be completed.")

    return redirect("/admin")


# LIVE QUEUE API
@app.route("/api/my-queue")
def my_queue():

    if not is_logged_in() or is_admin():
        return jsonify({"error": "Unauthorized"}), 401

    connection = get_db_connection()

    appointments = connection.execute("""
        SELECT
            a.id,
            a.appointment_date,
            a.appointment_time,
            q.token_number,
            q.status,

            CASE
                WHEN q.status IN ('Waiting', 'Serving') THEN (
                    SELECT COUNT(*)
                    FROM queue q2
                    JOIN appointments a2
                    ON q2.appointment_id = a2.id
                    WHERE a2.appointment_date = a.appointment_date
                    AND q2.token_number < q.token_number
                    AND q2.status IN ('Waiting', 'Serving')
                )
                ELSE 0
            END AS people_ahead

        FROM appointments a
        JOIN queue q ON a.id = q.appointment_id
        WHERE a.user_id = ?
        AND q.status != 'Cancelled'

        ORDER BY a.appointment_date DESC,
                 a.appointment_time DESC
    """, (session["user_id"],)).fetchall()

    connection.close()

    result = []

    for appointment in appointments:
        result.append({
            "id": appointment["id"],
            "token": f"A-{appointment['token_number']:03d}",
            "date": appointment["appointment_date"],
            "time": appointment["appointment_time"],
            "status": appointment["status"],
            "people_ahead": appointment["people_ahead"],
            "estimated_minutes": appointment["people_ahead"] * 5
        })

    return jsonify(result)



# LIVE ADMIN DASHBOARD API
@app.route("/api/admin-dashboard")
def admin_dashboard_api():

    if not is_admin():
        return jsonify({"error": "Unauthorized"}), 401

    connection = get_db_connection()

    appointments = connection.execute("""
        SELECT
            a.id,
            u.name,
            u.email,
            a.appointment_date,
            a.appointment_time,
            q.token_number,
            q.status
        FROM appointments a
        JOIN users u ON a.user_id = u.id
        JOIN queue q ON a.id = q.appointment_id
        ORDER BY
            a.appointment_date DESC,
            a.appointment_time ASC,
            q.token_number ASC
    """).fetchall()

    total = connection.execute("""
        SELECT COUNT(*) FROM queue
    """).fetchone()[0]

    waiting = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Waiting'
    """).fetchone()[0]

    serving = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Serving'
    """).fetchone()[0]

    completed = connection.execute("""
        SELECT COUNT(*) FROM queue
        WHERE status = 'Completed'
    """).fetchone()[0]

    connection.close()

    appointment_list = []

    for appointment in appointments:
        appointment_list.append({
            "id": appointment["id"],
            "name": appointment["name"],
            "email": appointment["email"],
            "date": appointment["appointment_date"],
            "time": appointment["appointment_time"],
            "token": f"A-{appointment['token_number']:03d}",
            "status": appointment["status"]
           
        })

    return jsonify({
        "appointments": appointment_list,
        "total": total,
        "waiting": waiting,
        "serving": serving,
        "completed": completed
    })


# ADMIN ANALYTICS API
@app.route("/api/admin-analytics")
def admin_analytics():

    if not is_admin():
        return jsonify({"error": "Unauthorized"}), 403

    connection = get_db_connection()

    try:
        # Calculate the last 7 days
        today = date.today()
        start_date = today - timedelta(days=6)

        # Count appointments by status
        status_data = connection.execute("""
            SELECT q.status, COUNT(*) AS total
            FROM queue q
            GROUP BY q.status
        """).fetchall()

        status_counts = {
            "Waiting": 0,
            "Serving": 0,
            "Completed": 0,
            "Cancelled": 0
        }

        for row in status_data:
            status_counts[row["status"]] = row["total"]

        # Count bookings for each of the last 7 days
        daily_data = connection.execute("""
            SELECT a.appointment_date, COUNT(*) AS total
            FROM appointments a
            JOIN queue q ON a.id = q.appointment_id
            WHERE a.appointment_date BETWEEN ? AND ?
            GROUP BY a.appointment_date
        """, (start_date.isoformat(), today.isoformat())).fetchall()

        daily_counts = {
            row["appointment_date"]: row["total"]
            for row in daily_data
        }

        last_7_days = []

        for i in range(7):
            current_day = start_date + timedelta(days=i)

            last_7_days.append({
                "date": current_day.isoformat(),
                "total": daily_counts.get(current_day.isoformat(), 0)
            })




        # Analyze busiest appointment hours
        busy_data = connection.execute("""
            SELECT
                substr(a.appointment_time, 1, 2) AS hour,
                COUNT(*) AS total
            FROM appointments a
            JOIN queue q ON a.id = q.appointment_id
            WHERE q.status != 'Cancelled'
            GROUP BY hour
            ORDER BY hour
        """).fetchall()

        busy_hours = []

        for row in busy_data:
            hour = int(row["hour"])

            busy_hours.append({
                "hour": f"{hour:02d}:00",
                "total": row["total"]
            })


        # SMART INSIGHTS

        total_bookings = sum(
            item["total"] for item in busy_hours
        )

        busiest_hours = []
        less_busy_hours = []

        if busy_hours:

            highest_count = max(
                item["total"] for item in busy_hours
            )

            lowest_count = min(
                item["total"] for item in busy_hours
            )

            busiest_hours = [
                item["hour"]
                for item in busy_hours
                if item["total"] == highest_count
            ]

            less_busy_hours = [
                item["hour"]
                for item in busy_hours
                if item["total"] == lowest_count
            ]



        return jsonify({
        "status_counts": status_counts,
        "last_7_days": last_7_days,
        "busy_hours": busy_hours,

        "smart_insights": {
        "total_bookings": total_bookings,
        "busiest_hours": busiest_hours,
        "less_busy_hours": less_busy_hours
    }
})


    finally:
        connection.close()


# SMART APPOINTMENT SUGGESTIONS API
# SMART APPOINTMENT SUGGESTIONS API

@app.route("/api/suggested-times")
def suggested_times():

    if not is_logged_in():
        return jsonify({"error": "Please log in"}), 401

    selected_date = request.args.get("date")

    if not selected_date:
        return jsonify({"suggested_times": []})

    connection = None

    try:
        appointment_date = date.fromisoformat(selected_date)

        # Python weekday: Monday = 0, Sunday = 6
        weekday = appointment_date.weekday()

        connection = get_db_connection()

        if connection.is_postgres:

            # PostgreSQL: EXTRACT(DOW) uses Sunday = 0
            database_weekday = (weekday + 1) % 7

            weekday_condition = """
                EXTRACT(DOW FROM a.appointment_date::date) = ?
            """

        else:

            # SQLite: strftime('%w') uses Sunday = 0
            database_weekday = str((weekday + 1) % 7)

            weekday_condition = """
                strftime('%w', a.appointment_date) = ?
            """

        query = f"""
            SELECT
                substr(a.appointment_time, 1, 2) AS hour,
                COUNT(*) AS total
            FROM appointments a
            JOIN queue q ON a.id = q.appointment_id
            WHERE q.status != 'Cancelled'
            AND {weekday_condition}
            GROUP BY hour
            ORDER BY total ASC, hour ASC
            LIMIT 3
        """

        suggestions = connection.execute(
            query,
            (database_weekday,)
        ).fetchall()

        times = [
            row["hour"] + ":00"
            for row in suggestions
        ]

        return jsonify({"suggested_times": times})

    except ValueError:
        return jsonify({"error": "Invalid date"}), 400

    finally:
        if connection:
            connection.close()


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()
    return redirect("/")


# =========================================
# CUSTOMER APPOINTMENT CANCELLATION
# =========================================

@app.route("/cancel-appointment/<int:appointment_id>", methods=["POST"])
def cancel_appointment(appointment_id):

    if not is_logged_in() or is_admin():
        return redirect("/login")

    connection = get_db_connection()

    appointment = connection.execute("""
        SELECT a.id, q.status
        FROM appointments a
        JOIN queue q ON a.id = q.appointment_id
        WHERE a.id = ? AND a.user_id = ?
    """, (appointment_id, session["user_id"])).fetchone()

    if appointment is None:
        connection.close()
        flash("Appointment not found.")
        return redirect("/my-appointments")

    if appointment["status"] != "Waiting":
        connection.close()
        flash("Only waiting appointments can be cancelled.")
        return redirect("/my-appointments")

    connection.execute("""
        UPDATE queue
        SET status = 'Cancelled'
        WHERE appointment_id = ?
    """, (appointment_id,))

    connection.commit()
    connection.close()

    flash("Your appointment has been cancelled successfully!")

    return redirect("/my-appointments")


# =========================================
# HIDE COMPLETED APPOINTMENT
# =========================================

@app.route("/hide-appointment/<int:appointment_id>", methods=["POST"])
def hide_appointment(appointment_id):

    if not is_logged_in() or is_admin():
        return redirect("/login")

    connection = get_db_connection()

    appointment = connection.execute("""
        SELECT a.id, q.status
        FROM appointments a
        JOIN queue q ON a.id = q.appointment_id
        WHERE a.id = ? AND a.user_id = ?
    """, (appointment_id, session["user_id"])).fetchone()

    if appointment is None:
        connection.close()
        flash("Appointment not found.")
        return redirect("/my-appointments")

    if appointment["status"] not in ["Completed", "Cancelled"]:
      connection.close()
      flash("Only completed or cancelled appointments can be hidden.")
      return redirect("/my-appointments")

    connection.execute("""
        UPDATE appointments
        SET is_hidden = 1
        WHERE id = ? AND user_id = ?
    """, (appointment_id, session["user_id"]))

    connection.commit()
    connection.close()

    flash("Completed appointment removed from your history.")

    return redirect("/my-appointments")




if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )



