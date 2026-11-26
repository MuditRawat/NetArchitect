# NetArchitect

**NetArchitect** is a Network Recommendation and Configuration Engine built for the **CIC-307 Computer Networks** academic mini-project.

The application assists network administrators and students in analyzing requirements, recommending network topologies and subnetting schemes, and generating configuration artifacts.

---

## Technology Stack

- **Frontend:**
  - React 19 + TypeScript
  - Vite 8
  - Tailwind CSS 4
  - Vitest (Testing)
- **Backend:**
  - Python 3.14
  - FastAPI
  - Pydantic v2
  - Pytest (Testing)
  - Uvicorn (ASGI Server)
- **Data Exchange:** REST API / JSON
- **Version Control:** Git

---

## Directory Structure

```text
NetArchitect/
├── backend/
│   ├── app/
│   │   ├── api/            # API routers and endpoint handlers
│   │   ├── core/           # Configs, security, shared utilities
│   │   ├── engines/        # Recommendation, topology, & routing logic
│   │   ├── generators/     # Config and export script generators
│   │   ├── models/         # Pydantic domain models and schemas
│   │   ├── services/       # Business logic orchestrators
│   │   └── main.py         # FastAPI application entry point
│   ├── tests/              # Backend pytest test suite
│   ├── .env.example        # Environment variable template
│   ├── pytest.ini          # Pytest configuration
│   └── requirements.txt    # Python dependencies
├── docs/                   # Project documentation and specifications
├── exports/                # Exported network configurations and topologies
├── frontend/
│   ├── src/
│   │   ├── api/            # API client and service connectors
│   │   ├── App.tsx         # Root UI component
│   │   ├── index.css       # Global styles (Tailwind CSS)
│   │   └── main.tsx        # React entry point
│   ├── .env.example        # Frontend environment variable template
│   ├── package.json        # Frontend scripts and dependencies
│   ├── tsconfig.json       # TypeScript configuration
│   └── vite.config.ts      # Vite & Vitest configuration
├── .gitignore              # Git ignore rules for Python & Node
└── README.md               # Project documentation
```

---

## Getting Started

### Prerequisites

- **Python:** 3.10+ (Tested on Python 3.14.7)
- **Node.js:** 20+ (Tested on Node.js v24.18.0 / npm 11.16.0)
- **Git**

> **Note for Windows PowerShell users:** If script execution (`npm.ps1`) is blocked by PowerShell policy, execute npm via `npm.cmd` (e.g. `npm.cmd run dev`), or enable local scripts with:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```

---

### Backend Setup

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   ```bash
   # Windows PowerShell / CMD
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment variables:
   ```bash
   copy .env.example .env
   ```
5. Start the backend server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   The backend API will be accessible at: `http://localhost:8000`
   Interactive OpenAPI docs: `http://localhost:8000/docs`
   Health check endpoint: `http://localhost:8000/api/health`

---

### Frontend Setup

1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   # or on Windows if PowerShell blocks ps1 scripts:
   npm.cmd install
   ```
3. Copy environment configuration:
   ```bash
   copy .env.example .env
   ```
4. Start the frontend development server:
   ```bash
   npm run dev
   # or:
   npm.cmd run dev
   ```
   The application will be accessible at: `http://localhost:5173`

---

## Running Tests

### Backend Tests (Pytest)
```bash
cd backend
.venv\Scripts\pytest -v
```

### Frontend Tests (Vitest)
```bash
cd frontend
npm.cmd test
```

### Frontend Production Build
```bash
cd frontend
npm.cmd run build
```
