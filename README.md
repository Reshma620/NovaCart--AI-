# NovaCart AI — E-commerce Business Intelligence

NovaCart AI is an AI-assisted Business Intelligence platform designed to help e-commerce businesses explore sales performance, understand customer behaviour, investigate returns, and make data-informed decisions.

## Key Features

- **Business Analytics Dashboard** — View key performance indicators, order metrics, customer activity, and revenue trends.
- **AI Business Assistant** — Ask business questions in natural language and receive data-backed answers from the database.
- **Return Investigation** — Explore recorded return reasons and identify products that may need further investigation.
- **REST API** — Access analytics and assistant functionality through a FastAPI backend.
- **Automated Tests** — Backend API tests using pytest.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, React, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | MySQL |
| Data Analysis | SQL, Python |
| Visualisation | Recharts |
| Testing | pytest, FastAPI TestClient |

## Architecture

```text
User
  |
  v
Next.js Dashboard
  |
  v
FastAPI Backend
  |
  v
MySQL Database
  |
  v
Analytics and Business Assistant Responses
```

## Current Dataset

The development database contains e-commerce orders, customers, products, returns, shipments, and reviews.

The current dataset includes approximately:
- 100,000 orders
- 1,000 customers
- 5,000 products

These are development-dataset figures, not live business results.

## Getting Started

### Prerequisites

- Python
- Node.js and npm
- MySQL Server
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Reshma620/NovaCart--AI-.git
cd NovaCart--AI-
```

Run the automated test suite locally using `python -m pytest`.

### 2. Set Up the Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If your repository does not contain `requirements.txt`, install the project's dependencies using its existing dependency list.

### 3. Configure the Database

Create/configure the MySQL database and ensure the required tables and data are available.

Set the database password in PowerShell without putting it in source code:

```powershell
$env:NOVACART_DB_PASSWORD = Read-Host "Enter MySQL root password"
```

The backend also supports these environment variables:

- `NOVACART_DB_HOST` — defaults to `127.0.0.1`
- `NOVACART_DB_PORT` — defaults to `3306`
- `NOVACART_DB_USER` — defaults to `root`
- `NOVACART_DB_NAME` — defaults to `novacart_db`

Keep credentials private. Never commit passwords or secret environment files.

If you use a `.env` file, keep it local and ensure it is excluded by `.gitignore`. Never commit database credentials or API keys.


### 4. Configure the AI Assistant

The AI Business Assistant uses the Gemini API.

Set your API key in the backend terminal before starting the server:

```powershell
$env:GEMINI_API_KEY = Read-Host "Enter Gemini API key"
$env:GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Keep the API key private. Do not commit it to Git or expose it in frontend code.

If the assistant reports a missing API key, configure the variable in the same terminal used to start the backend.



### 5. Start the Backend

From the repository root:

```powershell
python -m uvicorn python.api.main:app --reload
```

Backend: http://127.0.0.1:8000

Interactive API documentation: http://127.0.0.1:8000/docs

Health check: http://127.0.0.1:8000/health

### 6. Start the Frontend

Open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:3000

### 7. Run Automated Tests

From the repository root, with the virtual environment activated:

```powershell
python -m pytest
```

Latest local test run: **17 passed**.

## API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Check backend health |
| `GET /api/analytics/overview` | Retrieve overview metrics |
| `POST /api/assistant/ask` | Submit a natural-language business question |

For request schemas and additional available endpoints, open the interactive API documentation at `/docs`.

Example assistant request:

```json
{
  "question": "Why are returns happening?"
}
```

## Important Data Interpretation

NovaCart AI supports business investigation; its outputs should not automatically be interpreted as proven causes.

For example, an order associated with a return record does not necessarily prove an individual product was returned. Recorded refund amounts should not automatically be treated as confirmed financial losses.

## Project Goals

- Make business metrics easier to investigate.
- Connect dashboard insights with natural-language questions.
- Support evidence-based decision-making.
- Build a maintainable, testable analytics application.

## Future Improvements

- Expand business-question coverage and validation.
- Add deeper review and delivery-performance investigations.
- Improve automated testing and error handling.
- Develop additional interactive BI reports and ML-powered insights.

---

**NovaCart AI** — Turning e-commerce data into actionable business insights.


