# Employee Management System

A production-oriented RESTful backend API built with **Python**, **Django**, **Django REST Framework**, **Simple JWT**, and **drf-spectacular (OpenAPI / Swagger)** for managing employees, departments, daily attendance, and leave requests with role-based access control.

---

## 1. Project Overview

The Employee Management System provides a modular, database-backed REST API designed to handle core HR and workforce operations securely. Administrators can manage departments, onboard or update employee records, monitor attendance, and review leave requests, while employees can authenticate via JWT, manage permitted personal contact details, record attendance, view monthly attendance summaries, and submit or track leave requests.

---

## 2. Features

- **JWT Authentication & 3-Role RBAC**: Registration, login, access/refresh token pair, token rotation & logout blacklisting, password change, password hashing, and Django Group-based `Admin`, `HR`, and `Employee` roles (`IsAdmin`, `IsHR`, `IsAdminOrHR`, `IsOwnerOrAdminHR`).
- **Employee & Profile Management**: Full CRUD (`Employee` + `EmployeeProfile`), search by name/email/`employee_id`/`job_title`, filter by department/job title/employment status, pagination, email and `employee_id` uniqueness, positive salary validation, and strict protection of private employee fields.
- **Department Management**: CRUD, case-insensitive unique names, employee assignment, per-department employee listing, ORM headcount statistics (`/statistics/`), and protected deletion when employees are assigned.
- **Attendance Management**: Timezone-aware `/check-in/` and `/check-out/` workflows, working hours calculation, duplicate-date DB constraint (`UniqueConstraint`), filtering, and `/my-summary/`, `/monthly-report/`, and `/employee/<id>/summary/` endpoints.
- **Leave Management**: `Casual`, `Sick`, `Earned`, and `Unpaid` leave applications, date validation, overlap prevention, owner cancellation (`/cancel/`), HR/Admin review audit trail (`reviewed_by`, `review_comment`, `reviewed_at`), `/my-leaves/`, and `/summary/`.
- **Role-Specific Dashboards**: `/api/dashboard/admin/`, `/api/dashboard/hr/`, and `/api/dashboard/employee/` powered by single-query ORM aggregations.
- **Reporting & Data Export**: Paginated employee, department, attendance, monthly attendance, and leave reports plus CSV and Excel (`.xlsx` via `openpyxl`) exports.
- **Django Admin & OpenAPI Docs**: Customized Django Admin with fieldsets and filters, plus Swagger UI (`/api/docs/`), ReDoc (`/api/redoc/`), and OpenAPI 3 schema (`/api/schema/`).
- **Production Readiness**: Split `config/settings/{base,dev,prod}.py`, WhiteNoise static file serving, CORS/CSRF env configuration, `.env.example`, and `Procfile`.

---

## 3. Technology Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.13 |
| Web Framework | Django 5.2 |
| REST API | Django REST Framework 3.18 |
| Authentication | Simple JWT (`djangorestframework-simplejwt`) |
| Filtering & CORS | `django-filter`, `django-cors-headers` |
| Static Files (Prod) | `whitenoise` |
| Excel Export | `openpyxl` |
| API Documentation | `drf-spectacular` (Swagger UI & ReDoc) |
| Database | SQLite (`db.sqlite3` locally; PostgreSQL recommended for multi-worker production) |
| API Testing | Postman & Django `APITestCase` |
| Version Control | Git & GitHub |

---

## 4. Project Folder Structure

```text
EmployeeManagement/
├── config/
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── __init__.py
│   ├── asgi.py
│   ├── urls.py
│   └── wsgi.py
├── departments/
│   ├── migrations/
│   ├── admin.py
│   ├── models.py
│   ├── serializers.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── employees/
│   ├── management/
│   │   └── commands/
│   │       └── seed_data.py
│   ├── migrations/
│   ├── admin.py
│   ├── auth_serializers.py
│   ├── auth_urls.py
│   ├── auth_views.py
│   ├── dashboard_serializers.py
│   ├── dashboard_urls.py
│   ├── dashboard_views.py
│   ├── filters.py
│   ├── models.py
│   ├── permissions.py
│   ├── report_serializers.py
│   ├── report_urls.py
│   ├── report_views.py
│   ├── serializers.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── attendance/
│   ├── migrations/
│   ├── admin.py
│   ├── filters.py
│   ├── models.py
│   ├── serializers.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── leaves/
│   ├── migrations/
│   ├── admin.py
│   ├── filters.py
│   ├── models.py
│   ├── serializers.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── .env.example
├── .gitignore
├── manage.py
├── Procfile
├── README.md
├── requirements.txt
├── static/
│   ├── css/styles.css
│   └── js/
│       ├── api.js
│       ├── app.js
│       ├── ui.js
│       └── pages/
└── templates/
    └── index.html
```

---

## 5. Installation Instructions

Clone the repository and move into the project directory:

```bash
git clone <your-github-repo-url>
cd EmployeeManagement
```

---

## 6. Virtual Environment Setup

Create and activate a Python virtual environment, then install dependencies:

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 7. Database Migration Commands

Run Django migrations and optionally load synthetic sample data:

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py seed_data
```

Create a superuser manually if desired:

```bash
python manage.py createsuperuser
```

> **Seeded Local Demo Credentials** (when running `seed_data`):
> - Admin: `admin` / `AdminPass123!`
> - Sample Employee: `emp1` / `EmployeePass123!` (through `emp10`)

---

## 8. Run Server Instructions

Start the local development server:

```bash
python manage.py runserver
```

Useful local URLs:
- Web Application (Frontend UI): `http://127.0.0.1:8000/`
- Health Check: `http://127.0.0.1:8000/api/health/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- ReDoc: `http://127.0.0.1:8000/api/redoc/`
- OpenAPI Schema: `http://127.0.0.1:8000/api/schema/`
- Django Admin: `http://127.0.0.1:8000/admin/`

Run the automated test suite:

```bash
python manage.py test
```

---

## 9. API Endpoints

### Authentication & User Management
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register/` | Public | Register Employee-role user account & receive JWT tokens |
| `POST` | `/api/auth/login/` | Public | Authenticate and obtain JWT access & refresh tokens |
| `POST` | `/api/auth/token/refresh/` | Public | Refresh access token & rotate refresh token |
| `POST` | `/api/auth/logout/` | Authenticated | Blacklist refresh token |
| `GET` | `/api/auth/me/` | Authenticated | View current user profile & role (`admin`, `hr`, `employee`) |
| `POST` | `/api/auth/change-password/` | Authenticated | Validate current password and update to a new hashed password |
| `GET` / `POST` / `PATCH` / `DELETE` | `/api/auth/users/` | Admin only | Manage user accounts and assign roles (`admin`, `hr`, `employee`) |

### Authentication Workflow & Role-Based Access Control (RBAC)

1. **Roles (via Django Groups & Permissions):**
   - **Admin (`Admin`)**: Full system access, including creating/updating/deleting user accounts (`/api/auth/users/`) and managing all employees, departments, attendance, and leaves.
   - **HR (`HR`)**: Can view and manage employees, profiles, departments, attendance, and leave requests (including approvals/rejections), but cannot manage user/admin accounts (`/api/auth/users/` returns `403 Forbidden`).
   - **Employee (`Employee`)**: Can view and update permitted personal info (`phone_number`) on their own profile, view/mark their own attendance, and submit/view their own leave requests. Accessing another employee's record via URL ID returns `403 Forbidden`.
2. **JWT Lifetimes & Environment Variables:**
   - `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`
   - `JWT_ACCESS_TOKEN_MINUTES` (default `60`), `JWT_REFRESH_TOKEN_DAYS` (default `7`)
   - Refresh tokens rotate on `/api/auth/token/refresh/` and are blacklisted on `/api/auth/logout/`.

### Employees
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/employees/` | Admin / HR (all), Employee (self) | List employees with search, filter, pagination |
| `POST` | `/api/employees/` | Admin / HR | Create a new employee record |
| `GET` | `/api/employees/{id}/` | Admin / HR / Self | Retrieve employee details (`403` for other employees) |
| `PUT` | `/api/employees/{id}/` | Admin / HR / Self (permitted fields) | Full update |
| `PATCH` | `/api/employees/{id}/` | Admin / HR / Self (`phone_number`) | Partial update |
| `DELETE` | `/api/employees/{id}/` | Admin / HR | Delete employee record |
| `GET/PATCH` | `/api/employees/me/` | Authenticated | View or update own employee record |
| `GET/POST/PATCH` | `/api/employees/{id}/profile/` | Admin / HR / Self | View or manage `EmployeeProfile` |

### Departments
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/departments/` | Authenticated | List all departments with employee counts (search & pagination) |
| `POST` | `/api/departments/` | Admin / HR | Create a department |
| `GET` | `/api/departments/{id}/` | Authenticated | Retrieve department details & member summaries |
| `PUT` / `PATCH` | `/api/departments/{id}/` | Admin / HR | Update or partially update department details |
| `DELETE` | `/api/departments/{id}/` | Admin / HR | Delete department (blocked with `400` if employees assigned) |
| `GET` | `/api/departments/{id}/employees/` | Authenticated | List paginated employees belonging to department |
| `GET` | `/api/departments/{id}/statistics/` | Authenticated | Get total, Active, Inactive, and On Leave employee counts |
| `POST` | `/api/departments/{id}/assign-employee/` | Admin / HR | Assign an employee to department |

### Attendance
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `POST` | `/api/attendance/check-in/` | Authenticated Employee | Record daily check-in for linked employee (once per date) |
| `POST` | `/api/attendance/check-out/` | Authenticated Employee | Record check-out, validate sequence, and compute working hours |
| `GET` | `/api/attendance/` | Admin / HR (all), Employee (self) | List/filter attendance records (`employee`, `attendance_date`, `date_from`, `date_to`, `status`) |
| `GET` | `/api/attendance/{id}/` | Admin / HR / Self | Retrieve attendance entry (`403` for other employees) |
| `POST` | `/api/attendance/` | Admin / HR | Create or record attendance for any employee |
| `PATCH` | `/api/attendance/{id}/` | Admin / HR | Update attendance record and recalculate working hours |
| `DELETE` | `/api/attendance/{id}/` | Admin / HR | Delete attendance record |
| `GET` | `/api/attendance/my-summary/` | Authenticated Employee | Own monthly summary (`?year=2026&month=12`) |
| `GET` | `/api/attendance/monthly-report/` | Admin / HR | Monthly report across employees (`?year=2026&month=12`) |
| `GET` | `/api/attendance/employee/{employee_id}/summary/` | Admin / HR / Self | Monthly summary for a specific employee |

### Attendance Workflow & Rules
1. Employees log in and call `POST /api/attendance/check-in/` (server uses the authenticated user's linked employee profile and timezone-aware `localdate()`/`localtime()`, rejecting arbitrary employee IDs and duplicate daily entries).
2. At end of shift, employees call `POST /api/attendance/check-out/`, which requires an existing check-in, rejects `check_out <= check_in`, and automatically calculates `total_working_hours`.
3. HR and Admin can create, correct (`PATCH`), delete, and filter records, as well as view organization-wide monthly reports. Missing check-outs safely report `0.00` working hours.

### Leaves
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `POST` | `/api/leaves/` | Authenticated Employee (self) / HR / Admin | Apply for `Casual`, `Sick`, `Earned`, or `Unpaid` leave (`Pending`) |
| `GET` | `/api/leaves/` | Admin / HR (all), Employee (self) | List leave applications with search, filtering, and pagination |
| `GET` | `/api/leaves/{id}/` | Admin / HR / Self | Retrieve leave application details (`403` for other employees) |
| `PATCH` | `/api/leaves/{id}/` | Admin / HR | Approve or reject a `Pending` leave application with `review_comment` |
| `POST` | `/api/leaves/{id}/cancel/` | Owner Employee / HR / Admin | Cancel an eligible `Pending` leave application |
| `POST` | `/api/leaves/{id}/approve/` | Admin / HR | Approve pending leave application |
| `POST` | `/api/leaves/{id}/reject/` | Admin / HR | Reject pending leave application |
| `GET` | `/api/leaves/my-leaves/` | Authenticated Employee | View own leave application history |
| `GET` | `/api/leaves/summary/` | Admin / HR (all or `?employee=`), Employee (self) | Leave counts by status/type and total approved days |

### Leave Business Rules
- Employees can apply only for themselves and cannot approve/reject their own leave applications.
- Validates `start_date <= end_date` and prevents overlapping `Pending` or `Approved` applications.
- Already reviewed (`Approved`, `Rejected`) or `Cancelled` applications cannot be modified or re-reviewed.
- Records full review audit trail (`reviewed_by`, `review_comment`, `applied_at`, `reviewed_at`) without automatically altering attendance records.

### Dashboard & Analytics
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/dashboard/admin/` | Admin only | Organization-wide headcounts, today's attendance, pending leaves, department breakdown, recent registrations, and monthly attendance trends |
| `GET` | `/api/dashboard/hr/` | Admin / HR | Employee overview, department counts, today's attendance, pending leave approvals, recent applications, and monthly summaries |
| `GET` | `/api/dashboard/employee/` | Authenticated Employee | Own profile summary, today's attendance, monthly attendance summary, leave usage summary, and recent leave statuses |

### Reporting & Data Export (Admin / HR)
| Method | Endpoint | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api/reports/employees/` | Admin / HR | Employee directory & joining-date report (`department`, `employment_status`, `joining_date_from`, `joining_date_to`, `search`) |
| `GET` | `/api/reports/departments/` | Admin / HR | Department-wise employee report (`total_employees`, `active_employees`, `inactive_employees`, `on_leave_employees`) |
| `GET` | `/api/reports/attendance/` | Admin / HR | Daily attendance report (`date_from`, `date_to`, `department`, `employment_status`, `status`, `employee`) |
| `GET` | `/api/reports/attendance/monthly/` | Admin / HR | Monthly aggregated attendance report (`year`, `month`, `department`, `employment_status`) |
| `GET` | `/api/reports/leaves/` | Admin / HR | Leave application report (`date_from`, `date_to`, `department`, `employment_status`, `leave_type`, `status`) |
| `GET` | `/api/reports/export/employees/` | Admin / HR | Download employee directory as CSV (`?export_format=csv`) or Excel (`?export_format=xlsx`) |
| `GET` | `/api/reports/export/attendance/` | Admin / HR | Download attendance report as CSV (`?export_format=csv`) or Excel (`?export_format=xlsx`) |

#### Sample Report & Export Requests
```bash
# Filtered Employee Joining-Date Report
GET /api/reports/employees/?department=1&employment_status=Active&joining_date_from=2022-01-01&joining_date_to=2026-12-31

# Export Employees to Excel (.xlsx)
GET /api/reports/export/employees/?export_format=xlsx&department=1

# Export Attendance to CSV (.csv)
GET /api/reports/export/attendance/?export_format=csv&date_from=2026-12-01&date_to=2026-12-31
```

---

## 10. Postman Testing Instructions

1. Start the server with `python manage.py runserver`.
2. Open Postman and create an Environment with `base_url = http://127.0.0.1:8000` and an `access_token` variable.
3. Send `POST {{base_url}}/api/auth/login/` with admin or employee credentials (`admin` / `AdminPass123!` after `seed_data`).
4. Copy the `access` token into the **Authorization** tab as **Bearer Token** (`Bearer <access_token>`).
5. Test CRUD endpoints across `/api/departments/`, `/api/employees/`, `/api/attendance/`, and `/api/leaves/`.
6. Alternatively, import the live OpenAPI schema directly into Postman from `http://127.0.0.1:8000/api/schema/`.

---

## 11. Sample API Requests

### Register (`POST /api/auth/register/`)
```json
{
  "username": "jdoe",
  "email": "jdoe@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "password": "StrongPassword123!",
  "password_confirm": "StrongPassword123!"
}
```

### Login (`POST /api/auth/login/`)
```json
{
  "username": "admin",
  "password": "AdminPass123!"
}
```

### Change Password (`POST /api/auth/change-password/`)
```json
{
  "old_password": "StrongPassword123!",
  "new_password": "NewStrongPassword456!",
  "new_password_confirm": "NewStrongPassword456!"
}
```

### Create Department (`POST /api/departments/`)
```json
{
  "name": "Data Science",
  "description": "Analytics and machine learning engineering."
}
```

#### Sample Department Response (`201 Created` / `200 OK`)
```json
{
  "id": 5,
  "name": "Data Science",
  "description": "Analytics and machine learning engineering.",
  "employee_count": 0,
  "created_at": "2026-12-08T12:25:00Z",
  "updated_at": "2026-12-08T12:25:00Z"
}
```

#### Department Statistics Response (`GET /api/departments/1/statistics/`)
```json
{
  "id": 1,
  "department_name": "Engineering",
  "total_employees": 4,
  "active_employees": 4,
  "inactive_employees": 0,
  "on_leave_employees": 0
}
```

#### Department Error Responses
- Duplicate name (`400 Bad Request`): `{"name": ["A department with this name already exists."]}`
- Deleting non-empty department (`400 Bad Request`): `{"detail": "Cannot delete department with assigned employees. Reassign employees first."}`
- Invalid department ID (`404 Not Found`): `{"detail": "No Department matches the given query."}`

### Create Employee (`POST /api/employees/`)
```json
{
  "employee_id": "EMP011",
  "first_name": "Rahul",
  "last_name": "Kumar",
  "email": "rahul@example.com",
  "phone_number": "9876543210",
  "job_title": "Python Developer",
  "salary": "35000.00",
  "department": 1,
  "date_of_joining": "2026-01-10",
  "employment_status": "Active"
}
```

### Sample Employee Response (`200 OK` / `201 Created`)
```json
{
  "id": 11,
  "employee_id": "EMP011",
  "user": null,
  "first_name": "Rahul",
  "last_name": "Kumar",
  "full_name": "Rahul Kumar",
  "email": "rahul@example.com",
  "phone_number": "9876543210",
  "job_title": "Python Developer",
  "salary": "35000.00",
  "department": {
    "id": 1,
    "name": "Engineering"
  },
  "date_of_joining": "2026-01-10",
  "employment_status": "Active",
  "profile": null,
  "created_at": "2026-12-08T12:00:00Z",
  "updated_at": "2026-12-08T12:00:00Z"
}
```

### Full Update (`PUT /api/employees/11/`) & Partial Update (`PATCH /api/employees/11/`)
`PUT` requires all required fields; `PATCH` updates only supplied fields:
```json
{
  "job_title": "Senior Python Developer",
  "salary": "45000.00"
}
```

### Create Employee Profile (`POST /api/employees/1/profile/`)
```json
{
  "address": "420 Elm Street",
  "date_of_birth": "1994-05-15",
  "emergency_contact": "+1-555-9199"
}
```

### Employee Check-In (`POST /api/attendance/check-in/`)
```json
{
  "remarks": "Starting morning shift"
}
```

### Employee Check-Out (`POST /api/attendance/check-out/`)
```json
{
  "remarks": "Completed daily tasks"
}
```

### Create Attendance Record — HR/Admin (`POST /api/attendance/`)
```json
{
  "employee": 1,
  "attendance_date": "2026-12-08",
  "check_in": "09:05:00",
  "check_out": "17:35:00",
  "status": "Present",
  "remarks": "Regular workday"
}
```

### Submit Leave Application (`POST /api/leaves/`)
```json
{
  "leave_type": "Casual",
  "start_date": "2026-12-24",
  "end_date": "2026-12-26",
  "reason": "Holiday travel"
}
```

### Approve Leave Application (`PATCH /api/leaves/1/`)
```json
{
  "status": "Approved",
  "review_comment": "Approved by HR"
}
```

### Cancel Pending Leave (`POST /api/leaves/2/cancel/`)
Send an empty JSON body `{}` as the applicant employee while the leave is still `Pending`.

---

## 12. Database Design & SQL Reference

### Relational Schema
- **Department (1) -> (N) Employee** via `Employee.department` (`on_delete=models.PROTECT`)
- **Employee (1) <-> (1) EmployeeProfile** via `EmployeeProfile.employee` (`on_delete=models.CASCADE`)
- **Employee (1) -> (N) Attendance** via `Attendance.employee` (`on_delete=models.CASCADE`, `UniqueConstraint(employee, attendance_date)`)
- **Employee (1) -> (N) Leave** via `Leave.employee` (`on_delete=models.CASCADE`)
- **User / HR / Admin (1) -> (N) Leave** via `Leave.reviewed_by` (`on_delete=models.SET_NULL`)

### Example SQL Queries & Django ORM Equivalents

1. **SELECT** — Retrieve active employees:
```sql
SELECT employee_id, first_name, last_name, email, job_title, salary
FROM employees_employee
WHERE employment_status = 'Active';
```
*Django ORM:* `Employee.objects.filter(employment_status='Active').values('employee_id', 'first_name', 'last_name', 'email', 'job_title', 'salary')`

2. **INSERT** — Insert a new department:
```sql
INSERT INTO departments_department (name, description, created_at, updated_at)
VALUES ('Security', 'Application and cloud security', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
```
*Django ORM:* `Department.objects.create(name='Security', description='Application and cloud security')`

3. **UPDATE** — Approve a leave application:
```sql
UPDATE leaves_leave
SET status = 'Approved', reviewed_by_id = 1, updated_at = CURRENT_TIMESTAMP
WHERE id = 1;
```
*Django ORM:* `Leave.objects.filter(id=1).update(status='Approved', reviewed_by_id=1)`

4. **DELETE** — Delete an attendance record:
```sql
DELETE FROM attendance_attendance
WHERE id = 10;
```
*Django ORM:* `Attendance.objects.filter(id=10).delete()`

5. **INNER JOIN** — Fetch employees with their department name:
```sql
SELECT e.id, e.first_name, e.last_name, d.name AS department_name
FROM employees_employee e
INNER JOIN departments_department d ON e.department_id = d.id;
```
*Django ORM:* `Employee.objects.select_related('department').all()`

6. **GROUP BY & COUNT** — Count employees per department:
```sql
SELECT d.name, COUNT(e.id) AS employee_count
FROM departments_department d
LEFT JOIN employees_employee e ON e.department_id = d.id
GROUP BY d.id, d.name;
```
*Django ORM:* `Department.objects.annotate(employee_count=Count('employees'))`

7. **ORDER BY** — List employees ordered by salary descending:
```sql
SELECT id, first_name, last_name, salary
FROM employees_employee
ORDER BY salary DESC;
```
*Django ORM:* `Employee.objects.order_by('-salary')`

### How Django ORM Translates to SQL
Django's `QuerySet` is **lazy**: chaining `.filter()`, `.exclude()`, `.select_related()`, `.annotate()`, and `.order_by()` builds an abstract SQL query tree (`django.db.models.sql.Query`) without touching SQLite. Only when the `QuerySet` is evaluated (iterated, sliced, serialized, or called with `.count()` / `.exists()`) does Django's SQL compiler (`SQLCompiler`) generate parameterized SQL using `?` placeholders in SQLite to prevent SQL injection, execute it via the database cursor, and hydrate Python model instances.

---

## 13. Screenshots

Add screenshots of your local environment before pushing to GitHub:
- `docs/screenshots/swagger-ui.png` — Interactive Swagger UI (`/api/docs/`)
- `docs/screenshots/postman-tests.png` — Postman collection execution
- `docs/screenshots/django-admin.png` — Django Admin dashboard (`/admin/`)

---

## 14. Deployment Preparation (Render / Railway / VPS)

This project separates development (`config/settings/dev.py`) and hardened production (`config/settings/prod.py`) settings, selected automatically via `DJANGO_ENV=production`.

### Pre-Deployment Steps
1. Copy `.env.example` to `.env` locally (never commit `.env` or `db.sqlite3`).
2. Set required production environment variables on your hosting platform (e.g., Render, Railway, or an Ubuntu/Nginx VPS):
   - `DJANGO_ENV=production`
   - `DJANGO_SECRET_KEY=<50+ char cryptographically random secret>`
   - `DJANGO_ALLOWED_HOSTS=your-app.onrender.com`
   - `DJANGO_CORS_ALLOWED_ORIGINS=https://your-frontend.example.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-app.onrender.com`
3. Install `gunicorn` in Linux production environments (`pip install gunicorn`) and use the included `Procfile`:
   ```text
   web: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
   ```
4. Build and release commands:
   ```bash
   python manage.py collectstatic --noinput
   python manage.py migrate
   python manage.py check --deploy --fail-level WARNING
   ```

### SQLite Production Limitations & Database Persistence
- **Ephemeral filesystems:** PaaS platforms (like Render free tier or Heroku) wipe local files on redeploy/restart; if using SQLite, mount a persistent disk and point `DJANGO_SQLITE_PATH` to that mounted directory.
- **Write concurrency:** SQLite uses file-level locking and is not suited for high-concurrency or multi-instance horizontal scaling. For production deployments beyond a single low-traffic server, migrate `DATABASES` in `config/settings/prod.py` to **PostgreSQL**.

---

## 15. Known Limitations & Future Improvements

- **Leave Entitlement Quotas:** `GET /api/dashboard/employee/` returns `leave_balance: null` because an annual leave quota/accrual model is not yet implemented.
- **No Automated Absentee Cron:** Attendance records are not auto-marked `Absent` for missing check-ins unless an explicit scheduled job is configured.
- **Future Enhancements:** PostgreSQL via `DATABASE_URL`, annual leave balance accrual, email notifications via Celery/Redis, and GitHub Actions CI.
