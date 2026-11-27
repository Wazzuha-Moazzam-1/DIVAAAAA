# EXAM//SYS

**A secure, fair and failure-resilient examination platform for Technoverse 5.0 Web-e-Thon.**

EXAM//SYS is a full-stack Django application for creating, conducting, monitoring, grading and verifying online examinations. It gives administrators, examiners and candidates separate role-based workspaces while keeping authorization, timing and grading decisions on the server.

The project was designed for the competition's 10-hour development window and 15-minute live demonstration. It combines the complete examination lifecycle with privacy-conscious integrity signals, fair randomized papers, offline answer recovery and independently verifiable result reports.

## What the system provides

| Area | Capabilities |
|---|---|
| **Administration** | Manage users, roles, account status and platform access through a protected administrator workspace. |
| **Examination management** | Create exams with instructions, schedules, duration, total marks and marking rules; move them through draft, published, ongoing and completed states. |
| **Question bank** | Reuse Easy, Medium and Hard single-answer, multiple-select and written-response questions. Support all-or-nothing or partial-credit multiple-select marking. |
| **Candidate management** | Enroll candidates and show each candidate their upcoming, available and completed examinations with a clear access state. |
| **Exam delivery** | Server-controlled timer, question navigation, answered/unanswered/review states, autosave, review page, digital scratchpad and retained display preferences. |
| **Reliability** | Network status feedback, ordered offline answer queue, reconnect synchronization, idempotent answer saves and refresh-safe progress. |
| **Monitoring** | Live attempt progress, announcements, incident records and consent-based advisory proctoring events. |
| **Evaluation** | Automatic objective grading, bounded manual grading for written answers, examiner review and controlled result publication. |
| **Analytics** | Score summaries, distributions, skip rates, correct rates, commonly selected wrong answers and observed question difficulty. |
| **Reports** | Candidate and examination PDF reports generated from real submission data, with QR and manual public verification. |
| **Data tools** | Previewed, validated and atomic candidate/question imports from CSV, JSON and structured PDF, DOC or DOCX files. |
| **Examiner sandbox** | Take a private candidate-style preview without changing real attempts, grades, reports or analytics. |

## Roles and access

- **Administrator:** manages accounts, roles and platform access.
- **Examiner:** owns examinations, question banks, enrollments, monitoring, grading, analytics and reports.
- **Candidate:** accesses only assigned exams, saves answers, submits attempts and views only their own published results.

Permissions are checked on the backend for every protected workflow. Interface visibility is used for clarity, not as the security boundary.

## End-to-end examination flow

```mermaid
flowchart LR
    A[Administrator<br/>manages users and roles] --> E[Examiner creates<br/>question bank and exam]
    E --> P[Configure paper,<br/>enroll candidates and preview]
    P --> U[Publish exam]
    U --> C[Candidate starts<br/>within availability window]
    C --> W[Answer, autosave,<br/>review and submit]
    W --> G[Objective auto-grading<br/>and written grading]
    G --> R[Examiner reviews<br/>and publishes results]
    R --> V[Candidate views result<br/>and downloads verified PDF]
```

## Why EXAM//SYS is innovative

### Fair randomization without unequal papers

Simple random selection can give one candidate an easier paper or a different total. EXAM//SYS randomizes from an examiner-approved, difficulty-labelled pool while requiring every generated paper to reach the configured mark total. It stores a cryptographically strong draw seed and snapshots the selected prompts, marks and choices into the attempt.

This gives candidates meaningful variation while preserving the same mark budget. Reopening an attempt returns the original snapshot, so question-bank edits cannot alter a paper already in progress.

### Failure-resilient exams without extra time

The candidate workspace distinguishes **Saved**, **Saving**, **Offline (will retry)** and **Unstable** states. Unsent answers are queued in the browser with increasing sequence numbers and replayed in order after reconnection. The server accepts only newer sequences and remains the authority for the deadline.

```mermaid
flowchart TD
    A[Candidate changes an answer] --> B[Show Saving]
    B --> C{Server reachable?}
    C -- Yes --> D[Validate and save transactionally]
    D --> E[Show Saved]
    C -- No --> F[Queue answer with sequence number]
    F --> G[Show Offline: will retry]
    G --> H[Connection returns]
    H --> I[Replay queued answers in order]
    I --> J{Before server deadline?}
    J -- Yes --> D
    J -- No --> K[Server finalizes with answers received on time]
```

The timer is calculated from server timestamps. A refresh, reconnect or device-clock change cannot reset it, and repeated submissions return the same finalized attempt.

### Privacy-conscious integrity review

Monitoring starts only after candidate consent. The local agent can produce advisory gaze, no-face, multiple-face, phone, identity and bounded screen-evidence signals. Browser visibility can also create a consent-gated flag. A one-time per-attempt token authenticates the agent; only its SHA-256 hash is stored, and the token stops being valid when the attempt ends.

Evidence is stored outside public static/media paths. The system rejects raw biometric payloads and raw Bluetooth addresses, accepts only hashed device identifiers for device baselines, and limits evidence uploads by type and size. Candidates cannot read proctoring events. The owning examiner must accept or dismiss each flag with a written note, user identity and timestamp.

```mermaid
flowchart LR
    C[Candidate reads notice<br/>and gives consent] --> T[One-time attempt token<br/>stored only as a hash]
    T --> A[Local agent and<br/>browser indicators]
    A --> F[Advisory flag with<br/>minimal metadata]
    F --> S[Private evidence store]
    S --> E[Owning examiner reviews]
    E --> D[Accept or dismiss<br/>with required note]
    D --> X[Audited decision]
    F -. never changes .-> M[Exam score]
```

Monitoring indicators are evidence for human review, not conclusive proof of misconduct. They never change marks or publish a result automatically.

### Verifiable reports with minimal disclosure

Every issued report receives an unguessable public ID, a QR code and a SHA-256 hash of canonical report data. A verifier can scan the QR code or enter the ID manually. The public page reveals only the report status, exam title, issue date, masked candidate name, score and total.

If marks change, the earlier report is marked as superseded. Verification requests are rate-limited, and the public endpoint does not expose email addresses, answers, internal identifiers or other candidates.

### Human-centred accessibility and control

Candidates can retain font size, high-contrast mode, layout position and density preferences across attempts. The workspace uses text and labels as well as color to distinguish question states, keeps save status in an ARIA live region and provides a private autosaved scratchpad that is never graded.

## Architecture

EXAM//SYS uses a Django 5.1 monolith with server-rendered templates and focused vanilla JavaScript. MySQL stores application data. A separate local Python package handles optional device-side monitoring and sends only authenticated advisory events to Django.

```mermaid
flowchart LR
    B[Browser<br/>Django templates + JavaScript] --> V[Django views<br/>authorization and validation]
    V --> S[Domain services<br/>timing, snapshots, grading, reports]
    S --> DB[(MySQL)]
    A[Local proctor agent] --> API[Token-authenticated<br/>proctoring API]
    API --> DB
    S --> PDF[ReportLab PDF<br/>and QR generation]
```

### Important data-integrity choices

- Attempt start, answer save, expiry and finalization run through transactional service functions.
- Server time determines availability and the exclusive answer deadline.
- Attempt questions snapshot prompts, marks, types and choices.
- Answer sequence numbers make reconnect replay safe and idempotent.
- Objective scoring reads the attempt snapshot rather than the editable question bank.
- Written marks are validated against each question's assigned maximum.
- Result publication waits for the examination window to close and written grading to finish.
- Sandbox attempts are excluded from real attempt queries, monitoring, analytics, results and reports.

## Engineering challenges and how we solved them

| Development challenge | Resolution |
|---|---|
| **Keeping time trustworthy across refreshes and device-clock changes** | The server calculates `expires_at` from the start time, exam duration and examination window. Every save and submit checks that server deadline. |
| **Preventing reconnects from overwriting newer answers** | Each browser save carries an increasing sequence number. Transactional saves ignore duplicate or stale replays. |
| **Randomizing papers without changing their value** | Publication validates that the chosen pool can produce the exact configured total. Each attempt receives a stored seeded draw and an immutable question snapshot. |
| **Protecting active attempts from later question edits** | Prompts, question type, marks and choices are copied into `AttemptQuestion`; grading uses the snapshot. |
| **Separating examiner previews from real statistics** | Sandbox attempts use an explicit flag and a default manager that excludes them from operational result queries. |
| **Combining monitoring with candidate privacy** | Consent, short-lived hashed tokens, strict event schemas, private evidence storage, upload limits and mandatory human decisions minimize collection and prevent automated accusations. |
| **Making public reports useful without leaking records** | QR verification returns a deliberately small data set, checks a canonical data hash and tracks valid, revoked and superseded states. |
| **Importing varied datasets safely** | Imports are parsed into a preview, report row-level errors and commit inside one transaction only after confirmation. |
| **Keeping a hackathon build easy to demonstrate** | Fictional seed data, repeatable setup commands, simulated monitoring events and role-specific navigation support a focused live walkthrough. |

## Technology and dependencies

### Web application

- Python 3.10+
- Django 5.1
- MySQL or MariaDB through `mysqlclient`
- ReportLab for PDF generation
- `qrcode` for verification QR codes
- `pypdf` and `python-docx` for structured document imports
- `google-genai` for the optional post-exam review integration
- HTML, CSS and vanilla JavaScript

### Local proctoring agent

- OpenCV and MediaPipe for local face/gaze observations
- Ultralytics YOLOv8n for phone detection
- MSS for a bounded screen ring buffer
- NumPy for image processing
- A standard-library simulated mode for demonstrations without detector dependencies

## Project structure

```text
accounts/                 Custom user model, role-aware authentication and profiles
examinations/             Exams, questions, attempts, grading, analytics and reports
  management/commands/    Fictional demonstration data
  templates/              Examiner and candidate workspaces
proctoring/                Consent, advisory events, private clips and review decisions
proctor_agent/             Standalone local detector and simulated agent
exam_platform/             Django settings, middleware, root URLs, WSGI and ASGI
static/                    Shared design system and browser reliability scripts
templates/                 Global, authentication and administration templates
.kiro/specs/               Requirements, design and implementation artifacts
```

Business rules live in service modules, while views handle authorization, forms and HTTP responses. The proctoring agent remains a separate package so device dependencies do not enlarge the deployed web application.

## Local setup

### Prerequisites

- Python 3.10 or newer
- MySQL 8+ or a compatible MariaDB installation
- A Python virtual environment
- MySQL client development tools if your operating system requires them for `mysqlclient`

### 1. Create and activate the environment

Run these commands from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2. Create the database

The following SQL is a development example. Replace the password before use:

```sql
CREATE DATABASE exam_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'exam_user'@'localhost' IDENTIFIED BY 'replace-with-a-strong-password';
GRANT ALL PRIVILEGES ON exam_platform.* TO 'exam_user'@'localhost';
FLUSH PRIVILEGES;
```

### 3. Configure environment variables

Copy the supplied template and update the values:

```powershell
Copy-Item .env.example .env
```

The application loads `.env` for local development without replacing variables already supplied by the process. Important values are:

```dotenv
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_TIME_ZONE=Asia/Karachi
MYSQL_DATABASE=exam_platform
MYSQL_USER=exam_user
MYSQL_PASSWORD=replace-with-a-strong-password
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
PROCTOR_EVIDENCE_ROOT=private_proctor_evidence
PROCTOR_EVIDENCE_RETENTION_DAYS=30
```

Never commit `.env`, database credentials, agent tokens or API keys.

### 4. Prepare and run the application

```powershell
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open `http://127.0.0.1:8000/` and choose the appropriate role when signing in.

## Fictional demonstration accounts

All seeded accounts use the development-only password `DemoPass!2026`.

| Role | Username |
|---|---|
| Administrator | `admin_demo` |
| Examiner | `examiner_ayesha` |
| Examiner | `examiner_bilal` |
| Candidate | `candidate_fatima` |
| Candidate | `candidate_hassan` |
| Candidate | `candidate_mariam` |
| Candidate | `candidate_omer` |
| Candidate | `candidate_sara` |

`python manage.py seed_demo` is repeatable. It refreshes these fictional users and six Easy, Medium and Hard sample questions without deleting unrelated records.


