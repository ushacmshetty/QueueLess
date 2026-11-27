
/* =========================================
   QUEUELESS - LIVE DASHBOARD SYSTEM
   Customer + Admin automatic updates
========================================= */

// =========================================
// CUSTOMER NOTIFICATION TRACKING
// =========================================

let customerPreviousStatuses = new Map();
let customerStatusesInitialized = false;

// Show notification when admin calls customer's token
function showCustomerNotification(appointment) {

    const notification = document.getElementById("queue-notification");
    const message = document.getElementById("notification-message");

    if (!notification || !message) return;

    message.textContent =
        `Your token ${appointment.token} is now being served. Please proceed to the counter.`;

    notification.style.display = "block";

    notification.scrollIntoView({
        behavior: "smooth",
        block: "center"
    });
}


// =========================================
// CUSTOMER LIVE QUEUE TRACKING
// =========================================

async function updateQueue() {

    try {

        const response = await fetch("/api/my-queue", {
            method: "GET",
            headers: {
                "Accept": "application/json"
            },
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Unable to fetch customer queue");
        }

        const appointments = await response.json();

        // Read the original statuses displayed by Flask
        // before the first live update.
        if (!customerStatusesInitialized) {

            appointments.forEach(function(appointment) {

                const statusElement = document.getElementById(
                    `status-${appointment.id}`
                );

                if (statusElement) {
                    customerPreviousStatuses.set(
                        appointment.id,
                        statusElement.textContent.trim()
                    );
                }

            });

            customerStatusesInitialized = true;
        }

        appointments.forEach(function(appointment) {

            const statusElement = document.getElementById(
                `status-${appointment.id}`
            );

            const positionElement = document.getElementById(
                `position-${appointment.id}`
            );

            const tokenElement = document.getElementById(
                `token-${appointment.id}`
            );

            const card = document.getElementById(
                `appointment-${appointment.id}`
            );

            // Check whether admin has called this token
            const previousStatus =
                customerPreviousStatuses.get(appointment.id);

            if (
                previousStatus === "Waiting" &&
                appointment.status === "Serving"
            ) {
                showCustomerNotification(appointment);
            }

            // Save current status for the next update
            customerPreviousStatuses.set(
                appointment.id,
                appointment.status
            );

            // Update status
            if (statusElement) {

                statusElement.textContent = appointment.status;

                statusElement.className =
                    "status-badge " + appointment.status.toLowerCase();
            }

            // Update queue position
            if (positionElement) {

                if (appointment.status === "Waiting") {

                    positionElement.textContent =
                        appointment.people_ahead + " people ahead of you";

                } else if (appointment.status === "Serving") {

                    positionElement.textContent =
                        "🎉 Your turn is being served!";

                } else if (appointment.status === "Completed") {

                    positionElement.textContent =
                        "✅ Your appointment is completed.";

                } else if (appointment.status === "Cancelled") {

                    positionElement.textContent =
                        "❌ This appointment was cancelled.";
                }
            }

            // Update estimated waiting time
            if (card && appointment.status === "Waiting") {

                let waitElement = document.getElementById(
                    `wait-time-${appointment.id}`
                );

                // Create waiting-time section if it doesn't exist
                if (!waitElement) {

                    waitElement = document.createElement("div");

                    waitElement.className = "estimated-wait";
                    waitElement.id = `wait-time-${appointment.id}`;

                    const heading = document.createElement("span");
                    heading.textContent = "⏱️ Estimated Waiting Time";

                    const estimate = document.createElement("strong");
                    estimate.id =
                        `estimated-minutes-${appointment.id}`;

                    const note = document.createElement("small");

                    note.textContent =
                        "Based on approximately 5 minutes per customer. Actual waiting time may vary.";

                    waitElement.appendChild(heading);
                    waitElement.appendChild(estimate);
                    waitElement.appendChild(note);

                    card.appendChild(waitElement);
                }

                const estimateElement = document.getElementById(
                    `estimated-minutes-${appointment.id}`
                );

                if (estimateElement) {

                    estimateElement.textContent =
                        "~" + appointment.estimated_minutes + " minutes";
                }
            }

            // Hide waiting-time section when no longer waiting
            else {

                const waitElement = document.getElementById(
                    `wait-time-${appointment.id}`
                );

                if (waitElement) {
                    waitElement.remove();
                }
            }

            // Update token number
            if (tokenElement) {
                tokenElement.textContent = appointment.token;
            }

        });

    } catch (error) {

        console.error("Customer live tracking error:", error);
    }
}


// =========================================
// HELPER: CREATE TABLE CELL
// =========================================

function createCell(value) {

    const cell = document.createElement("td");

    cell.textContent = value;

    return cell;
}

// =========================================
// APPOINTMENT DETAILS POPUP
// =========================================

function openAppointmentDetails(button) {

    document.getElementById("detail-name").textContent =
        button.dataset.name;

    document.getElementById("detail-email").textContent =
        button.dataset.email;

    document.getElementById("detail-token").textContent =
        button.dataset.token;

    document.getElementById("detail-date").textContent =
        button.dataset.date;

    document.getElementById("detail-time").textContent =
        button.dataset.time;

    document.getElementById("detail-status").textContent =
        button.dataset.status;

    document.getElementById("appointment-details-modal").style.display =
        "flex";
}

function closeAppointmentDetails() {

    const modal = document.getElementById(
        "appointment-details-modal"
    );

    if (modal) {
        modal.style.display = "none";
    }
}

// =========================================
// ADMIN APPOINTMENT SEARCH AND FILTERS
// =========================================


function applyAppointmentFilters() {

    const searchInput = document.getElementById("appointment-search");
    const dateInput = document.getElementById("appointment-date-filter");
    const statusInput = document.getElementById("appointment-status-filter");
    const resultCount = document.getElementById("filter-result-count");
    const tableBody = document.getElementById("admin-appointments-body");

    if (!searchInput || !dateInput || !statusInput || !tableBody) {
        return;
    }

    const searchValue = searchInput.value.toLowerCase().trim();
    const selectedDate = dateInput.value.trim();
    const selectedStatus = statusInput.value.trim().toLowerCase();

    const rows = Array.from(tableBody.querySelectorAll("tr"))
        .filter(row => !row.classList.contains("filter-empty-row"));

    let visibleCount = 0;
    let totalAppointments = 0;

    rows.forEach(function(row) {

        if (row.cells.length < 7) {
            row.style.display = "none";
            return;
        }

        totalAppointments++;

        const token = row.cells[0].textContent.toLowerCase().trim();
        const name = row.cells[1].textContent.toLowerCase().trim();
        const email = row.cells[2].textContent.toLowerCase().trim();

        const appointmentDate = row.cells[3].textContent.trim();

        const statusElement = row.querySelector(".status-badge");

        const status = statusElement
            ? statusElement.textContent.trim().toLowerCase()
            : "";

        const matchesSearch =
            token.includes(searchValue) ||
            name.includes(searchValue) ||
            email.includes(searchValue);

        const matchesDate =
            selectedDate === "" || appointmentDate === selectedDate;

        const matchesStatus =
            selectedStatus === "" || status === selectedStatus;

        const shouldShow =
            matchesSearch && matchesDate && matchesStatus;

        row.style.display = shouldShow ? "" : "none";

        if (shouldShow) {
            visibleCount++;
        }

    });

    // Update result count
    if (resultCount) {
        resultCount.textContent =
            "Showing " + visibleCount + " of " + totalAppointments + " appointments";
    }

    // Show message when no appointments match
    let emptyRow = tableBody.querySelector(".filter-empty-row");

    if (visibleCount === 0 && totalAppointments > 0) {

        if (!emptyRow) {
            emptyRow = document.createElement("tr");
            emptyRow.className = "filter-empty-row";

            emptyRow.innerHTML = `
                <td colspan="7" class="empty-table">
                    No appointments match your filters.
                </td>
            `;

            tableBody.appendChild(emptyRow);
        }

        emptyRow.style.display = "";

    } else if (emptyRow) {
        emptyRow.style.display = "none";
    }
}


// =========================================
// ADMIN NEW APPOINTMENT NOTIFICATIONS
// =========================================

let knownAppointmentIds = new Set();

let notificationCount = 0;

let firstAdminLoad = true;


function checkNewAppointments(appointments) {

    const notificationList = document.getElementById(
        "notification-list"
    );

    const countElement = document.getElementById(
        "notification-count"
    );

    if (!notificationList || !countElement) return;

    if (firstAdminLoad) {

        appointments.forEach(function(appointment) {

            knownAppointmentIds.add(appointment.id);

        });

        firstAdminLoad = false;

        return;
    }

    appointments.forEach(function(appointment) {

        if (!knownAppointmentIds.has(appointment.id)) {

            knownAppointmentIds.add(appointment.id);

            notificationCount++;

            if (notificationCount === 1) {
                notificationList.replaceChildren();
            }

            const item = document.createElement("div");

            item.className = "notification-item";

            const title = document.createElement("strong");

            title.textContent = "🔔 New Appointment Booked!";

            const details = document.createElement("p");

            details.textContent =
                appointment.name + " booked token " +
                appointment.token;

            const date = document.createElement("small");

            date.textContent =
                appointment.date + " at " + appointment.time;

            item.appendChild(title);
            item.appendChild(details);
            item.appendChild(date);

            notificationList.prepend(item);
        }

    });

    countElement.textContent = notificationCount;
}


// =========================================
// ADMIN LIVE DASHBOARD
// =========================================

async function updateAdminDashboard() {

    try {

        const response = await fetch("/api/admin-dashboard", {
            method: "GET",
            headers: {
                "Accept": "application/json"
            },
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("Unable to fetch admin dashboard");
        }

        const data = await response.json();

        checkNewAppointments(data.appointments);

        // Update dashboard counts
        document.getElementById("admin-total").textContent =
            data.total;

        document.getElementById("admin-waiting").textContent =
            data.waiting;

        document.getElementById("admin-serving").textContent =
            data.serving;

        document.getElementById("admin-completed").textContent =
            data.completed;

        // Update appointment table
        const tableBody = document.getElementById(
            "admin-appointments-body"
        );

        if (!tableBody) return;

        tableBody.replaceChildren();

        if (data.appointments.length === 0) {

            const row = document.createElement("tr");

            const cell = document.createElement("td");

            cell.colSpan = 7;

            cell.className = "empty-table";

            cell.textContent = "No appointments found.";

            row.appendChild(cell);

            tableBody.appendChild(row);

        } else {

            data.appointments.forEach(function(appointment) {

                const row = document.createElement("tr");

                // Token
                const tokenCell = document.createElement("td");

                const tokenStrong = document.createElement("strong");

                tokenStrong.textContent = appointment.token;

                tokenCell.appendChild(tokenStrong);

                row.appendChild(tokenCell);

                // Customer details
                row.appendChild(createCell(appointment.name));

                row.appendChild(createCell(appointment.email));

                row.appendChild(createCell(appointment.date));

                row.appendChild(createCell(appointment.time));

                // Status badge
                const statusCell = document.createElement("td");

                const statusBadge = document.createElement("span");

                statusBadge.className =
                    "status-badge " + appointment.status.toLowerCase();

                statusBadge.textContent = appointment.status;

                statusCell.appendChild(statusBadge);

                row.appendChild(statusCell);

                // Action button
                
// Action buttons
const actionCell = document.createElement("td");

// View Details button
const viewButton = document.createElement("button");

viewButton.type = "button";
viewButton.className = "view-details-btn";
viewButton.textContent = "View Details";

viewButton.dataset.name = appointment.name;
viewButton.dataset.email = appointment.email;
viewButton.dataset.token = appointment.token;
viewButton.dataset.date = appointment.date;
viewButton.dataset.time = appointment.time;
viewButton.dataset.status = appointment.status;

actionCell.appendChild(viewButton);


// Complete button for Serving appointments
if (appointment.status === "Serving") {

    const form = document.createElement("form");

    form.method = "POST";
    form.action = "/admin/complete/" + appointment.id;

    // Add CSRF token
    const csrfInput = document.createElement("input");

    csrfInput.type = "hidden";
    csrfInput.name = "csrf_token";
    csrfInput.value = document.querySelector(
        'meta[name="csrf-token"]'
    ).content;

    form.appendChild(csrfInput);

    const button = document.createElement("button");

    button.type = "submit";
    button.className = "complete-btn";
    button.textContent = "Complete";

    form.appendChild(button);
    actionCell.appendChild(form);
}


row.appendChild(actionCell);


                tableBody.appendChild(row);

            });
        }

        // Update last refreshed time
                // Reapply search and filters after live table refresh
        applyAppointmentFilters();
        const updatedElement = document.getElementById("last-updated");

        if (updatedElement) {

            updatedElement.textContent =
                "Last updated: " + new Date().toLocaleTimeString();
        }

    } catch (error) {

        console.error("Admin live dashboard error:", error);
    }
}


// =========================================
// START AUTOMATIC UPDATES
// =========================================

document.addEventListener("DOMContentLoaded", function() {

    console.log("QueueLess live system loaded!");

    // Customer page
    if (window.location.pathname === "/my-appointments") {

        updateQueue();

        setInterval(updateQueue, 5000);
    }

    // Admin page
       // Admin page
    if (window.location.pathname === "/admin") {


                // Appointment details popup
        const tableBody = document.getElementById(
            "admin-appointments-body"
        );

        if (tableBody) {

            tableBody.addEventListener("click", function(event) {

                const button = event.target.closest(".view-details-btn");

                if (button) {
                    openAppointmentDetails(button);
                }

            });
        }

        // Close popup button
        const closeButton = document.getElementById(
            "close-details-modal"
        );

        if (closeButton) {
            closeButton.addEventListener(
                "click",
                closeAppointmentDetails
            );
        }

        // Close popup when clicking outside
        const modal = document.getElementById(
            "appointment-details-modal"
        );

        if (modal) {
            modal.addEventListener("click", function(event) {

                if (event.target === modal) {
                    closeAppointmentDetails();
                }

            });
        }

        // Close popup with Escape key
        document.addEventListener("keydown", function(event) {

            if (event.key === "Escape") {
                closeAppointmentDetails();
            }

        });
        // Search while typing
        const searchInput = document.getElementById("appointment-search");

        if (searchInput) {
            searchInput.addEventListener("input", applyAppointmentFilters);
        }

        // Filter by date
        const dateInput = document.getElementById("appointment-date-filter");

        if (dateInput) {
            dateInput.addEventListener("change", applyAppointmentFilters);
        }

        // Filter by status
        const statusInput = document.getElementById("appointment-status-filter");

        if (statusInput) {
            statusInput.addEventListener("change", applyAppointmentFilters);
        }

        // Clear all filters
        const clearButton = document.getElementById("clear-appointment-filters");

        if (clearButton) {
            clearButton.addEventListener("click", function() {

                searchInput.value = "";
                dateInput.value = "";
                statusInput.value = "";

                applyAppointmentFilters();
            });
        }

        updateAdminDashboard();

        setInterval(updateAdminDashboard, 5000);
    }

});


// ========================================
// QUEUELESS ANALYTICS DASHBOARD
// ========================================

let statusChartInstance = null;
let dailyChartInstance = null;

let busyHoursChartInstance = null;

async function loadAnalytics() {

    const statusCanvas = document.getElementById("statusChart");
    const dailyCanvas = document.getElementById("dailyBookingsChart");
    const busyCanvas = document.getElementById("busyHoursChart");

    // Run only on the admin dashboard
   if (!statusCanvas || !dailyCanvas || !busyCanvas) {
    return;
}

    try {

        const response = await fetch("/api/admin-analytics");

        if (!response.ok) {
            throw new Error("Unable to load analytics");
        }

        const data = await response.json();

        // APPOINTMENT STATUS CHART
        const statusLabels = Object.keys(data.status_counts);
        const statusValues = Object.values(data.status_counts);

        if (statusChartInstance) {

            statusChartInstance.data.labels = statusLabels;
            statusChartInstance.data.datasets[0].data = statusValues;
            statusChartInstance.update();

        } else {

            statusChartInstance = new Chart(statusCanvas, {
                type: "doughnut",

                data: {
                    labels: statusLabels,

                    datasets: [{
                        data: statusValues,
                        backgroundColor: [
                            "#f59e0b",
                            "#3b82f6",
                            "#22c55e",
                            "#ef4444"
                        ],
                        borderWidth: 0
                    }]
                },

                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: {
                            position: "bottom"
                        }
                    }
                }
            });

        }

        // DAILY BOOKINGS CHART
        const dailyLabels = data.last_7_days.map(item => item.date);
        const dailyValues = data.last_7_days.map(item => item.total);

        if (dailyChartInstance) {

            dailyChartInstance.data.labels = dailyLabels;
            dailyChartInstance.data.datasets[0].data = dailyValues;
            dailyChartInstance.update();

        } else {

            dailyChartInstance = new Chart(dailyCanvas, {

                type: "bar",

                data: {
                    labels: dailyLabels,

                    datasets: [{
                        label: "Appointments",
                        data: dailyValues,
                        backgroundColor: "#3b82f6",
                        borderRadius: 6
                    }]
                },

                options: {
                    responsive: true,
                    maintainAspectRatio: true,

                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                precision: 0
                            }
                        }
                    },

                    plugins: {
                        legend: {
                            display: false
                        }
                    }
                }

            });

        }


        // BUSY HOURS CHART
        const busyLabels = data.busy_hours.map(item => item.hour);
        const busyValues = data.busy_hours.map(item => item.total);

        if (busyHoursChartInstance) {

            busyHoursChartInstance.data.labels = busyLabels;
            busyHoursChartInstance.data.datasets[0].data = busyValues;
            busyHoursChartInstance.update();

        } else {

            busyHoursChartInstance = new Chart(busyCanvas, {

                type: "bar",

                data: {
                    labels: busyLabels,

                    datasets: [{
                        label: "Bookings",
                        data: busyValues,
                        backgroundColor: "#8b5cf6",
                        borderRadius: 6
                    }]
                },

                options: {
                    responsive: true,
                    maintainAspectRatio: true,

                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                precision: 0
                            }
                        }
                    },

                    plugins: {
                        legend: {
                            display: false
                        }
                    }
                }

            });

        }



        // SMART INSIGHTS
        const insights = data.smart_insights;

        document.getElementById("insight-total").textContent =
            insights.total_bookings;

        document.getElementById("insight-busy").textContent =
            insights.busiest_hours.length > 0
                ? insights.busiest_hours.join(", ")
                : "No data";

        document.getElementById("insight-quiet").textContent =
            insights.less_busy_hours.length > 0
                ? insights.less_busy_hours.join(", ")
                : "No data";

        const recommendation =
            document.getElementById("insight-recommendation");

        if (insights.total_bookings === 0) {

            recommendation.textContent =
                "Not enough booking data to generate insights yet.";

        } else {

            recommendation.textContent =
                "Your busiest recorded appointment hours are " +
                insights.busiest_hours.join(", ") +
                ". Consider these patterns when managing your queue.";
        }



    } catch (error) {

        console.error("Analytics Error:", error);

    }

}


// Load analytics when the page opens
document.addEventListener("DOMContentLoaded", function () {

    loadAnalytics();

    // Refresh analytics every 30 seconds
    setInterval(loadAnalytics, 30000);

});



// ========================================
// SMART APPOINTMENT TIME SUGGESTIONS
// ========================================

document.addEventListener("DOMContentLoaded", function () {

    const suggestionsContainer =
        document.getElementById("suggested-times");

    const appointmentTime =
        document.getElementById("appointment-time");

    const appointmentDate =
        document.getElementById("appointment-date");

    if (!suggestionsContainer || !appointmentTime || !appointmentDate) {
        return;
    }

    async function loadSuggestions() {

        const selectedDate = appointmentDate.value;

        if (!selectedDate) {
            suggestionsContainer.textContent =
                "Please select an appointment date first.";
            return;
        }

        suggestionsContainer.textContent = "Loading suggestions...";

        try {

            const response = await fetch(
                `/api/suggested-times?date=${selectedDate}`
            );

            if (!response.ok) {
                throw new Error("Unable to load suggestions");
            }

            const data = await response.json();

            suggestionsContainer.innerHTML = "";

            if (data.suggested_times.length === 0) {
                suggestionsContainer.textContent =
                    "Not enough booking history for this weekday.";
                return;
            }

            data.suggested_times.forEach(function (time) {

                const button = document.createElement("button");

                button.type = "button";
                button.className = "suggestion-btn";
                button.textContent = time;

                button.addEventListener("click", function () {

                    appointmentTime.value = time;

                    document.querySelectorAll(".suggestion-btn")
                        .forEach(btn => btn.classList.remove("active"));

                    button.classList.add("active");

                });

                suggestionsContainer.appendChild(button);

            });

        } catch (error) {

            console.error("Suggestion Error:", error);

            suggestionsContainer.textContent =
                "Unable to load suggestions right now.";

        }
    }

    appointmentDate.addEventListener("change", loadSuggestions);

    loadSuggestions();

});