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
├── backend/           # FastAPI backend
│   ├── app/
│   │   ├── main.py           # FastAPI application
│   │   ├── blocks.py         # Block implementations
│   │   └── workflow_engine.py # Workflow execution engine
│   ├── sample_data.csv       # Sample CSV for testing
│   └── requirements.txt      # Python dependencies
└── frontend/          # React + TypeScript frontend
    ├── src/
    │   ├── components/       # React components
    │   ├── api/              # API client
    │   └── App.tsx           # Main app component
    └── package.json          # Node dependencies
```

## Setup Instructions

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment (recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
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

## API Endpoints

### Backend API

- `GET /api/blocks` - Get available block types
- `POST /api/workflows/execute` - Execute a workflow
- `GET /api/jobs/{job_id}` - Get job status
- `GET /api/jobs` - List all jobs
- `GET /api/jobs/{job_id}/result` - Download result CSV

## Technical Details

### Backend Architecture

- **FastAPI**: Modern async Python web framework
- **Pandas**: DataFrame operations for CSV processing
- **aiohttp**: Async HTTP client for parallel API calls
- **Async Execution**: Background task execution with progress tracking

### Frontend Architecture

- **React 18**: UI framework
- **TypeScript**: Type safety
- **React Flow**: Drag-and-drop workflow builder
- **Tailwind CSS**: Styling
- **Vite**: Build tool and dev server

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

