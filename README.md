# Sixtyfour Workflow Engine

A simplified replica of Sixtyfour's Workflow Engine with both frontend and backend. This application allows users to configure and execute workflows made up of modular blocks for data processing and lead enrichment.

## Key Notes for Latest Version

- **Fast backend, slow API** - Demonstrates time spent on our end vs API latency
- **Docker-only execution** - Backend pathing assumes Docker environment
- **React-powered frontend** - Efficient state management with React Flow
- **Decoupled workflow execution** - Celery workers handle jobs independently from API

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
4. To rerun after first building:
```bash
docker compose up
```

## Usage

### Building a Workflow

1. Open the Workflow Builder tab
2. Click or drag on blocks in the sidebar to add them to the canvas
3. Connect blocks by dragging from the output handle (bottom) of one block to the input handle (top) of another
4. Click on a block to configure its parameters in the right panel
5. Click "Execute Workflow" to run the workflow

### Example Workflows

#### Basic Workflow
```
Read CSV → Enrich Lead → Save CSV
```

**Configuration:**
- Read CSV: `file_path` = `data.csv`
- Enrich Lead: `{"age": "The individual's age"}`
- Save CSV: `file_path` = `output.csv`

#### Filtered Workflow
```
Read CSV → Filter → Enrich Lead → Filter → Save CSV
```

**Configuration:**
- Read CSV: `file_path` = `data.csv`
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
- **FastAPI** for backend services in Python
- **Celery** for distributed task queue
- **Pydantic** for data validation, hygiene and typing
- **Redis** for message broker
- **Postgres** for database
- **Pandas** for CSV processing
- **SQLAlchemy** for ORM so Python can talk to Postgres easily
- **Data schemas** for easier filtering

### Frontend
- **Next 16**
- **TypeScript**
- **React** and React Flow for efficient state management
- **Tailwind CSS**

### Infrastructure
- **Docker** to mimic production
- **Flower** for monitoring Celery workers

### Testing
- **Backend** with pytest
- **Frontend** with Jest

## Performance

- **Non-blocking API calls** in `asyncio.gather()` for concurrent SixtyFour API requests
- **Horizontally scalable** by increasing number of Celery workers
- **Retry logic** for failed API calls
- **Timeout management** (15min timeout)
- **Celery decouples** the job from the backend via the Redis queue. Uses prefork concurrency model (different cores to optimize CPU-bound operations)
- **Database safety** - sanitized using Pydantic validation
- **CSV requirement** - Users can't run a job without loading a CSV first
- **Frontend and backend error raising** for edge cases and incompatible block orders
- **Cycle detection** to prevent waste of resources in the frontend
- **React for optimal state management**
- **Rate limiting** for backend calls

## Security

- **Server-to-server communication** - FastAPI backend and Next app frontend means backend calls are server-to-server, so the app can run without CORS config since it's not browser-to-server
- **Pydantic models validate data requests** - Ensures data hygiene and type safety
- **Environment variables** - Sensitive config stored in `.env` files
- **Non-root Docker user** - `celeryuser` in backend Dockerfile to take sudo privileges away
- **Safe filter evaluation** - Filter conditions evaluated in predetermined safety environment

## Tradeoffs

- **DataFrames loaded in memory** - Can cause problems at scale, but quick and easy for small scale
- **Boolean filtering only** - Hard to run reshaping commands like getting the first five rows
- **Polling vs streaming** - We poll backend instead of streaming. Slower but easier to implement. Polling is not scalable since it's demanding on API and energy consumption. Websockets would be more efficient and faster but more complicated
- **Simple workflow requirement** - Makes it easier to monitor jobs
  - Exactly one Read CSV block (must be starting block with no incoming edges)
  - Exactly one Save CSV block (must be ending block with no outgoing edges)
  - No tree structure
  - Single connected workflow graph - uses BFS to detect disconnected components
  - All required parameters provided
  - At least one block exists

**If I had more time or started over:** I'd get rid of the job monitor tab and just show intermediate steps in the actual blocks after they're done. When a job starts, each block gets a loading outline that turns green when done or red if fails, and you see intermediate steps by clicking on the block. This allows jobs to become as complex as the user wants.

## How to Scale

- **Stream data in chunks/batches** and better cache management for large DataFrames
- **Kubernetes** to scale containers
- **Distributed systems** with failsafes and more Celery workers
- **Batch API calls** with multiple keys (1,000 calls per minute per key)
- **Vectorized filtering** for better performance
- **Use Parquet instead of CSV** if holding data on servers
- **HTTPS instead of HTTP** with reverse proxy (e.g., Nginx/Traefik)
  - Reverse proxy sits in front of backend services and handles all incoming requests before they reach the app. Turns HTTPS to HTTP. Fixes CORS by handling browser-to-server communication properly.

## Notes on SixtyFour API

- **Inconsistent behavior** - With the same workflow, sometimes it will find someone's email other times not
  - Example: Elon Musk with company Tesla/SpaceX/X find email might return error probably because Tesla/SpaceX/X
- **Unexpected data formats** - When asking for industry in enrich lead, it might return it as a sentence, word, or abbreviation, leaving it to the user to specify when calling the API and filtering their DataFrame
- **Performance varies with data availability** - The more info there is on someone online, the longer it takes the API to return enrichment data for leads

## Implementation Details

### How to implement the enrich_company endpoint

- Similar to the enrich_lead endpoint: async, retry, error handling, lead building
- Add extra configs to the frontend so users can configure company enrichment
- Add the block to main.py
- Handle the params in the block backend
- Require non-empty DataFrame

### How to prevent incompatible blocks from being chained together

- **Frontend prevention**: Deterministically saying node A can't be connected or come before/after node B
  - Categorize blocks and say category M can't connect to B in a specific order
  - Must have a load CSV and it must come first
  - Most blocks are compatible - you can enrich lead then company, which makes sense
- **Backend**: If block A outputs or does not output anything, then block B checks if Block A's output is a compatible input

### How to scale the backend to process thousands of rows in a CSV

- Stream the rows in batches and cache them
- More Celery workers
- Distributed system
- For security: Use HTTPS with reverse proxy
- Kubernetes for autoscaling workers (K8 Horizontal Pod Autoscaler)
- Consider fault tolerance for long jobs that might fail on network timeout or shutdowns - know where it fails to go back to it
- Vectorized processing for the DataFrame rather than row by row

### React State Management

The frontend handles different data states effectively using React hooks:

- **React Flow** for workflow visualization
  - `nodes` and `edges` state for the workflow graph
  - Example validation: ensuring Read CSV is first block
- **State tracking**:
  - Selected nodes for configuration
  - Changes of nodes and edges
  - If workflow is executing
  - Workflow name
  - Available blocks to configure (those dragged out)
  - Selected job, list of jobs, if it's loading, time elapsed
  - Which params to show for selected config panel
- **React Hooks**:
  - `useState` for hooking into values, setting them, and their callback functions
  - `useEffect` for changing state of something given a change of a value
  - `useCallback` - memoized function for performance optimization rather than reloading components
  - `useRef` to change mutable value without re-rendering

### Making SixtyFour API Calls Faster

Since each SixtyFour API call takes a long time, we make it run faster by:

- Creating a coroutine for each lead (row) then asynchronously sending all to the API
- Using `asyncio.gather()` for parallel execution

### Backend Parallelization and Efficiency

The backend incorporates:

- **Parallelization** using Celery workers
- **Async job handling** in Next API calls between frontend and backend and in block functions for SixtyFour API calls
- **Efficient execution management** by queued jobs using Redis


### Workflow Execution Architecture

Workflow execution is decoupled from the API using Celery workers. This means:

- Jobs run independently without blocking the main API
- Background processing with real-time progress tracking
- Scalable by adding more Celery workers
- Fault tolerance through Redis message broker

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
