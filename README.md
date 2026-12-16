# Hospital Management System – DevOps Project

This project is a simple Hospital Management Web Application built using **FastAPI, SQLite, and Jinja2**. The main aim is to develop a working hospital management system while also showing how DevOps tools can be used throughout the software development process.

The project uses GitHub Issues and Projects to organise tasks, GitHub Actions for automated testing and deployment, Playwright for browser testing, GitHub Container Registry (GHCR) to store Docker images, and Prometheus with Grafana to monitor the application.

---

## 1. Requirements Analysis and Task Planning (LO1 & LO3)

### 1.1 Functional Requirements

The application will have the following features:

**FR-01: Login and User Sessions**

Users must log in with their username and password before they can access the system. Users who are not logged in cannot access protected pages.

**FR-02: User Roles and Permissions**

The system will have three different user roles, each with its own permissions:

- **Administrator:** Can manage doctors and other system users.
- **Receptionist:** Can register and update patients, as well as create, change, and cancel appointments. Receptionists cannot view or edit medical notes.
- **Doctor:** Can view their assigned appointments and patient details, add diagnoses and consultation notes, and download authorised medical records as CSV files.

**FR-03: Patient Management**

Receptionists can register new patients by entering their name, date of birth, contact details, and address. They can also search for patients, view their information, update contact details, and deactivate patient records.

Deactivated patients will remain in the database so that their previous appointments and records are not lost.

**FR-04: Doctor Management**

Administrators can add new doctors, update their information, and deactivate doctors who are no longer available. They can also search and filter doctors by their specialisation.

**FR-05: Appointment Management**

Receptionists can create, update, and cancel appointments. Each appointment can have one of three statuses: `scheduled`, `completed`, or `cancelled`.

The system will also check for scheduling conflicts. A doctor cannot have two appointments at the same date and time.

**FR-06: Medical Records and CSV Export**

Doctors can add medical records after a consultation. These records include the visit date, diagnosis, and consultation notes.

Doctors can also download authorised patient and appointment information in CSV format.

### 1.2 Non-Functional Requirements

Apart from the main features, the application must also meet the following requirements:

**NFR-01: Performance**

Normal requests should take less than 2 seconds to complete under the expected demonstration workload. Prometheus will be used to monitor response times.

**NFR-02: Availability and Recovery**

The application should restart automatically if the container or application stops unexpectedly. Docker restart policies and health checks will be used to help keep the service running.

**NFR-03: Security**

Passwords must be stored as hashed values using bcrypt rather than plain text. Users must only be able to access features allowed by their roles. Unauthorised requests should return a 401 or 403 response, or redirect the user to the login page.

**NFR-04: Maintenance and Monitoring**

All development work should be tracked through GitHub Issues, branches, and Pull Requests. Automated tests will check the application, while Prometheus and Grafana will be used to monitor its performance.

### 1.3 Task Planning and Definition of Done (LO3)

All project tasks will be managed using a GitHub Project board called **Hospital DevOps Kanban**.

The board will have the following stages:

`Backlog → Ready → In Progress → In Review → Done`

The main tasks are:

1. **#1 [DOC] Project Requirements and DevOps Reports**  
   Document the project requirements, development approach, and DevOps decisions in the README file. Submit the changes through a Pull Request.

2. **#2 [FEAT] Login and Role Management**  
   Implement login, bcrypt password hashing, session cookies, and role-based access. Test the main features using unit tests.

3. **#3 [FEAT] Patient Management**  
   Allow receptionists to add, search, update, and deactivate patient records without deleting their history.

4. **#4 [FEAT] Doctor Management**  
   Allow administrators to manage doctors, update their details, change their availability, and filter them by specialisation.

5. **#5 [FEAT] Appointment Management**  
   Add appointment creation, updates, and cancellation. Make sure the system prevents doctors from being double-booked.

6. **#6 [FEAT] Medical Records and CSV Export**  
   Allow doctors to add consultation notes and download authorised records as CSV files.

7. **#7 [DEVOPS] CI/CD and GHCR**  
   Configure GitHub Actions to run unit and Playwright tests on Pull Requests. After changes are merged into the main branch, build and publish the Docker image to GHCR.

8. **#8 [OPS] Monitoring and Observability**  
   Set up Prometheus to collect application metrics and Grafana to display them. The dashboard should help check whether response times stay below 2 seconds.

---

## 2. Branching Strategy Comparison and Selection (LO2)

There are different ways to organise branches when working on a software project. The three approaches considered for this project are Gitflow, Trunk-Based Development, and GitHub Flow.

| Area | Gitflow | Trunk-Based Development | GitHub Flow |
|---|---|---|---|
| Main branches | Uses main, develop, feature, release, and hotfix branches | Mainly uses one main branch | Uses main and short-lived feature branches |
| Releases | Usually follows planned release cycles | Supports frequent releases | Supports continuous delivery through Pull Requests |
| Complexity | More branches and more merging work | Simple, but requires good automated testing | Simple and easy to manage |
| CI/CD | Requires more complex pipeline rules | Works well with frequent integration | Pull Requests run tests, and merging into main triggers deployment |

### Why GitHub Flow Was Selected

GitHub Flow was chosen because it is simple and works well for a project of this size.

There are several reasons for this decision:

1. **Easy to track changes:** Each GitHub Issue is connected to a branch and Pull Request. This makes it easier to see what work is being done and who is responsible for it.

2. **Fewer merge problems:** Developers work on separate, short-lived branches and merge their changes into main when they are ready. This avoids having too many long-running branches.

3. **Works well with GitHub Actions:** Pull Requests can automatically start the testing process. When a Pull Request is merged into main, the deployment pipeline can build and publish the Docker image.

For this project, branches will follow a naming format such as `feat/2-authentication`, `feat/3-patient-management`, and `docs/1-project-requirements`.

---

## 3. Continuous Integration and Versioning Strategy (LO4)

### 3.1 Why Continuous Integration Is Important

Continuous Integration (CI) means regularly combining code changes and automatically testing them to make sure they work correctly.

Without CI, developers would have to test changes manually. This can lead to mistakes, problems being discovered late, and code working on one computer but failing on another.

For this project, GitHub Actions will be used with a self-hosted runner to automate the testing process.

The main benefits are:

- **Automatic testing:** Every Pull Request will run code checks, unit tests using pytest, and browser tests using Playwright.
- **Faster feedback:** Developers can quickly see whether their changes have passed or failed the tests.
- **Better teamwork:** Everyone follows the same testing process, making it easier to work together.
- **Fewer problems in the main branch:** Changes must pass the required checks before they are merged.

Test results, coverage reports, and Playwright reports can also be saved as GitHub Actions artifacts so they can be checked later.

### 3.2 Versioning Strategy

The project will use Semantic Versioning (SemVer 2.0.0). This is a common way of numbering software versions so that users and developers can understand what has changed.

The version number follows this format:

`MAJOR.MINOR.PATCH`

Each part has a different meaning:

- **MAJOR (v1.0.0):** Used when major changes are made that may break existing functionality, such as changes to the database structure or user permissions.
- **MINOR (v1.1.0):** Used when new features are added without breaking existing functionality.
- **PATCH (v1.1.1):** Used for smaller fixes, bug fixes, and security updates.

Docker images will also receive different tags when they are published to GitHub Container Registry.

For example:

- `ghcr.io/<owner>/hospital-management-devops:latest`
- `ghcr.io/<owner>/hospital-management-devops:sha-<short_sha>`

The `latest` tag will point to the most recently published image, while the SHA tag will identify the exact commit used to build that image.

When a version release is created, the image will also receive a version tag such as `v1.0.0`.

This makes it easier to identify, track, and use different versions of the application.

---

## 4. End-to-End Testing Tool Comparison (LO7)

End-to-end (E2E) testing checks whether the application works correctly from the user's point of view. It tests complete actions, such as logging in, registering a patient, and booking an appointment.

Two tools were considered for this project: Selenium WebDriver and Playwright.

| Area | Selenium WebDriver | Playwright |
|---|---|---|
| How it works | Communicates with browsers through the WebDriver protocol | Uses browser automation protocols and direct browser connections |
| Waiting for elements | Often requires explicit waits in tests | Has automatic waiting built in |
| Test execution | Can be slower because of repeated WebDriver commands | Generally provides fast test execution |
| Debugging | Supports screenshots and other debugging tools | Supports screenshots, videos, traces, and HTML reports |
| Browser setup | Often requires browser driver configuration | Provides browser installation through its own tools |

### Why Playwright Was Selected

Playwright was selected because it makes browser testing easier and helps reduce test failures caused by timing issues.

For example, when a receptionist submits an appointment form, Playwright can automatically wait for the page and relevant elements to become ready before continuing the test.

Other reasons for choosing Playwright include:

- It works well with Python.
- It supports automatic browser installation.
- It can run tests using Chromium.
- It provides screenshots, videos, and trace files to help investigate failed tests.
- Its test reports can be saved as GitHub Actions artifacts.

Playwright will be used to test important user actions, including login, patient registration, appointment scheduling, and appointment conflict prevention.

---

## 5. Monitoring and Observability (LO9)

Monitoring is important because it helps developers understand how the application is performing and whether any problems are occurring.

Three monitoring options were considered: the ELK Stack, Azure Application Insights, and Prometheus with Grafana.

| Tool | Advantages | Disadvantages |
|---|---|---|
| ELK Stack | Useful for collecting, searching, and analysing application logs | Requires more system resources and can be complicated to configure |
| Azure Application Insights | Provides application monitoring and detailed performance information | Depends on Azure services and may require a paid subscription |
| Prometheus and Grafana | Good for collecting performance metrics and displaying them in dashboards | Mainly focuses on metrics rather than searching through application logs |

### Why Prometheus and Grafana Were Selected

Prometheus and Grafana were selected because they provide the monitoring features needed for this project without requiring a large or complicated setup.

Prometheus will collect performance information from the FastAPI application, while Grafana will display this information in dashboards.

The application will use `prometheus-fastapi-instrumentator` to provide a `/metrics` endpoint.

The metrics will include:

- **HTTP request count:** Shows how many requests the application receives.
- **Request response times:** Measures how long the application takes to respond.
- **HTTP status codes:** Helps identify successful requests and errors.
- **Application performance:** Provides information such as process uptime and memory usage.

Grafana will use data from Prometheus to display useful information, including:

- Number of requests over time.
- Average and 95th percentile response times.
- HTTP error rates.
- Application and container availability.

The main goal is to make sure that normal requests take less than 2 seconds, as required by the performance requirement.

This setup will make it easier to identify performance issues and check whether the application is running as expected.