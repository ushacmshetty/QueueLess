# QueueLess – Smart Appointment & Queue Management System

QueueLess is a web-based appointment and queue management system designed to simplify appointment booking and reduce manual queue management. Customers can book appointments, track their queue position in real time, and receive email notifications. Administrators can manage appointments and monitor booking trends through an analytics dashboard.

## Features

### Customer Features

- User registration and secure login
- Book appointments with automatic token generation
- View appointment history
- Cancel and reschedule waiting appointments
- Track live queue position
- Receive email confirmations and token-called notifications
- Get smart appointment time suggestions based on historical booking patterns

### Admin Features

- Dedicated admin dashboard
- View and manage customer appointments
- Call the next customer and complete appointments
- Search and filter appointments by name, email, date, token, and status
- View appointment details
- Real-time dashboard updates
- Analytics charts for appointment statuses, daily bookings, and busy hours
- Smart insights into booking patterns

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, Flask
- **Database:** SQLite
- **Charts:** Chart.js
- **Email:** Gmail SMTP
- **Security:** Password hashing and CSRF protection
- **Version Control:** Git and GitHub

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/ushacmshetty/QueueLess.git
cd QueueLess
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
EMAIL_ADDRESS=your_email@gmail.com
EMAIL_PASSWORD=your_gmail_app_password
```

Use a Gmail App Password. Never commit your `.env` file.

### 5. Initialize the database

Run the database initialization process provided by the project.

### 6. Start the application

```bash
python app.py
```

Open your browser at:

`http://127.0.0.1:5000`

## Project Structure

```text
QueueLess/
│
├── app.py
├── database.py
├── create_admin.py
├── requirements.txt
├── .gitignore
├── README.md
│
├── templates/
│   ├── admin.html
│   ├── book.html
│   ├── dashboard.html
│   ├── index.html
│   ├── login.html
│   ├── my_appointments.html
│   └── register.html
│
└── static/
    ├── css/
    │   └── style.css
    └── js/
        └── script.js
```

## Future Improvements

- Online deployment
- Automated appointment reminders
- Advanced queue-time prediction
- Improved mobile experience
- Automated testing

## Author

**Usha C M**

BCA Graduate | Aspiring Web Developer

GitHub: [https://github.com/ushacmshetty](https://github.com/ushacmshetty)

---

*QueueLess was developed as a practical project to explore full-stack web development, database management, real-time updates, and user-focused application design.*
