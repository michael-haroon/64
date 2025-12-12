# Sixtyfour Workflow Engine

A simplified replica of Sixtyfour's Workflow Engine with both frontend and backend. This application allows users to configure and execute workflows made up of modular blocks for data processing and lead enrichment.

## Features

- **Drag-and-Drop Workflow Builder**: Intuitive UI for building workflows visually
- **Modular Blocks**: Chainable blocks for data processing
  - Read CSV
  - Enrich Lead (via Sixtyfour API)
  - Find Email (via Sixtyfour API)
  - Filter (pandas-like filtering)
  - Save CSV
- **Async Job Execution**: Background job processing with progress tracking
- **Parallel API Calls**: Efficient parallelization of Sixtyfour API requests
- **Real-time Progress Monitoring**: Track job execution status and progress

## Project Structure

```
sixtyfour/
├── backend/                    # FastAPI backend
│   ├── app/
│   │   ├── main.py            # FastAPI application
│   │   ├── blocks.py          # Block implementations
│   │   ├── workflow_engine.py # Workflow execution engine
│   │   ├── celery_app.py      # Celery configuration
│   │   ├── database.py        # Database setup
│   │   └── celery_tasks.py    # Background task definitions
│   ├── tests/                 # Backend tests
│   ├── requirements.txt       # Python dependencies
│   └── Dockerfile            # Backend Docker configuration
├── workflow-engine/           # Next.js frontend
│   ├── src/
│   │   ├── app/              # Next.js app router pages
│   │   ├── components/       # React components
│   │   └── __tests__/        # Frontend tests
│   ├── public/               # Static assets
│   ├── package.json          # Node dependencies
│   └── Dockerfile           # Frontend Docker configuration
├── monitoring/               # Monitoring stack (NOT ACTUALLY IMPLEMENTED!)
│   ├── grafana-dashboards/   # Grafana dashboard configurations
│   ├── grafana-provisioning/ # Grafana provisioning
│   ├── docker-compose.monitoring.yml
│   └── loki.yaml
├── data/                     # Data storage
│   └── test_data/           # Test data files
├── docker-compose.yml        # Main Docker Compose configuration
├── package.json             # Root package.json (testing deps)
└── README.md               # This file
```

## Setup Instructions

### Docker Setup
1. Open a terminal and navigate to the root directory of the project.
2. Run:
 ```bash
 docker compose up --build
 ```
3. Once done, run:
```bash
docker compose down
```

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment (recommended):
```bash
conda create 64 python=3.11
conda activate 64
```

3. Install dependencies:
```bash
conda install -r requirements.txt
```

4. Create a `.env` file in the `backend` directory:
```bash
cp .env.example .env
```

5. Edit `.env` and add your Sixtyfour API key:
```
SIXTYFOUR_API_KEY=your_api_key_here
SIXTYFOUR_API_BASE_URL=https://api.sixtyfour.ai
```

6. Start the backend server:
```bash
uvicorn app.main:app --reload --port 8000
```

The backend API will be available at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:3000`

## Usage

### Building a Workflow

1. Open the Workflow Builder tab
2. Click on blocks in the sidebar to add them to the canvas
3. Connect blocks by dragging from the output handle (bottom) of one block to the input handle (top) of another
4. Click on a block to configure its parameters in the right panel
5. Click "Execute Workflow" to run the workflow

### Example Workflows

#### Basic Workflow
```
Read CSV → Enrich Lead → Save CSV
```

**Configuration:**
- Read CSV: `file_path` = `backend/data.csv`
- Enrich Lead: (uses default struct, or specify custom struct as JSON object)
- Save CSV: `file_path` = `output.csv`

#### Filtered Workflow
```
Read CSV → Filter → Enrich Lead → Filter → Save CSV
```

**Configuration:**
- Read CSV: `file_path` = `backend/data.csv`
- Filter 1: `condition` = `df['company'].str.contains('Ariglad Inc')`
- Enrich Lead: `struct` = `{"educational_background": "Educational background including undergrad university", "undergrad_university": "Undergraduate university name"}`
- Filter 2: `condition` = `df['enriched_undergrad_university'].notna() & df['enriched_undergrad_university'].str.contains('America|US|United States', case=False, na=False)`
- Save CSV: `file_path` = `filtered_output.csv`

### Monitoring Jobs

1. Switch to the "Job Monitor" tab
2. View all jobs and their status
3. Click on a job to see detailed progress
4. Download result CSV files when jobs complete

<del>

## Monitoring & Observability

The application includes comprehensive monitoring and observability capabilities:

### OpenTelemetry Integration
- **Backend**: Full instrumentation for FastAPI, SQLAlchemy, Celery, and async operations
- **Frontend**: Browser tracing and performance monitoring
- **End-to-End Tracing**: Request propagation across frontend and backend services

### Monitoring Stack
- **Grafana**: Visualization dashboards for metrics and logs
- **Loki**: Centralized log aggregation
- **Flower**: Celery task monitoring and management (available at http://localhost:5555)

### Starting the Monitoring Stack
```bash
# Start monitoring services
docker-compose -f monitoring/docker-compose.monitoring.yml up -d
```

### Key Metrics Tracked
- API request latency and error rates
- Database query performance
- Celery task execution times and failures
- Frontend page load times and user interactions
- Resource utilization (CPU, memory)
</del>

## API Endpoints

### Backend API

- `GET /api/blocks` - Get available block types
- `POST /api/workflows/execute` - Execute a workflow
- `GET /api/jobs/{job_id}` - Get job status
- `GET /api/jobs` - List all jobs
- `GET /api/jobs/{job_id}/result` - Download result CSV

## Tech Stack

### Backend
- **FastAPI** (v0.104.1) - Modern async Python web framework
- **Python 3.x** - Core language
- **PostgreSQL** (v15) - Primary database with SQLAlchemy ORM
- **Redis** (v7) - Caching and message broker
- **Celery** (v5.3.4) - Distributed task queue for background jobs
- **Flower** (v2.0.1) - Celery monitoring and management
- **Pandas** (v2.1.3) - Data processing and CSV operations
- **aiohttp** (v3.9.1) - Async HTTP client for parallel API calls
- **Pydantic** (v2.5.0) - Data validation and settings management
- **Alembic** (v1.13.1) - Database migrations
- **pytest** (v8.3.4) - Testing framework
- **OpenTelemetry** - Observability and monitoring instrumentation

### Frontend
- **Next.js** (v16.0.7) - React framework with App Router
- **React** (v19.2.0) - UI library
- **TypeScript** (v5) - Type safety
- **Tailwind CSS** (v4) - Utility-first CSS framework
- **React Flow** (v11.11.4) - Drag-and-drop workflow builder
- **Radix UI** - Component primitives
- **Lucide React** - Icon library
- **React Hook Form** (v7.68.0) - Form management
- **Zod** (v4.1.13) - Schema validation
- **Axios** (v1.13.2) - HTTP client
- **Jest** - Testing framework
- **OpenTelemetry** - Frontend observability and tracing

### Infrastructure & DevOps
- **Docker & Docker Compose** - Containerization and orchestration
- **PostgreSQL** - Persistent data storage
- **Redis** - Caching and job queue
- **OpenTelemetry** - End-to-end observability stack
- **Grafana** - Monitoring dashboards (via monitoring stack)
- **Loki** - Log aggregation (via monitoring stack)

### External APIs
- **Sixtyfour API** - Lead enrichment and email finding services

### Performance Optimizations

- **Parallel API Calls**: All Sixtyfour API requests are made in parallel using `asyncio.gather()`
- **Async Job Execution**: Jobs run in background without blocking the API
- **Progress Tracking**: Real-time progress updates via polling

## Testing

Use the provided `data.csv` file in the backend directory for testing workflows. The file contains sample lead data with columns:
- `name`
- `company`
- `email`
- `company_location`
- `linkedin`

## Notes

- The backend uses local file storage (no database required)
- CSV files should use relative or absolute paths
- The filter block uses Python eval() - be careful with user input in production
- API keys are stored in environment variables for security
- The enrich-lead endpoint can take up to 10 minutes per request - the backend handles this with proper timeouts
- The find-email endpoint supports two modes: PROFESSIONAL (company emails, $0.05/request) and PERSONAL (personal emails, $0.20/request)
- The enrich-lead endpoint uses `x-api-key` header (not Authorization Bearer)
- The struct parameter for enrich-lead should be a JSON object defining which fields to collect

## Future Improvements

- Persistent storage for workflows and jobs
- Block validation and compatibility checking
- More block types (enrich_company, transformations, etc.)
- Workflow templates
- Export/import workflows
- Better error handling and retry logic
- Rate limiting for API calls
- User authentication and multi-tenancy

