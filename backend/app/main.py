from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import uuid
from dotenv import load_dotenv
import time
from opentelemetry import trace

from app.workflow_engine import WorkflowEngine, WorkflowJob
from app.blocks import Block, BlockType
from app.celery_tasks import execute_workflow_task
from app.database import init_db, get_db
from app.models import Job, JobStep
from app.performance_monitor import perf_monitor
from app.telemetry import telemetry
from sqlalchemy.orm import Session

load_dotenv()

# Initialize OpenTelemetry before creating the FastAPI app
telemetry.setup_telemetry()

app = FastAPI(title="Sixtyfour Workflow Engine")

# NOTE: This is no longer needed because of our routing structure!
# React component (browser) -> client proxy/SDK (lib/api.ts) -> Next.js server (app/api.../route.ts) -> FastAPI server (backend)
##############################################################################################################################################
# # CORS middleware for frontend
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["http://localhost:3000", "http://localhost:5173"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# Initialize workflow engine
engine = WorkflowEngine()

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    init_db()

class WorkflowRequest(BaseModel):
    blocks: List[Dict[str, Any]]
    name: Optional[str] = "Untitled Workflow"

class IntermediateResult(BaseModel):
    block_index: int
    block_type: str
    block_name: str
    row_count: int
    columns: List[str]
    sample_data: List[Dict[str, Any]]
    parameters: Optional[Dict[str, Any]] = None
    csv_preview: Optional[str] = None

class JobStepDetail(BaseModel):
    id: str
    step_index: int
    block_type: str
    block_name: str
    parameters: Optional[Dict[str, Any]]
    status: str
    message: Optional[str]
    started_at: Optional[str]
    completed_at: Optional[str]
    row_count: Optional[int]
    columns: Optional[List[str]]
    sample_data: Optional[List[Dict[str, Any]]]
    csv_preview: Optional[str]
    error: Optional[str]

class JobResponse(BaseModel):
    job_id: str
    status: str
    progress: float
    current_block: Optional[str] = None
    current_block_index: Optional[int] = None
    total_blocks: Optional[int] = None
    blocks: Optional[List[Dict[str, Any]]] = None  # All blocks in the workflow
    error: Optional[str] = None
    result_path: Optional[str] = None
    intermediate_results: Optional[List[IntermediateResult]] = None
    steps: Optional[List[JobStepDetail]] = None  # Detailed step information
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    failed_at: Optional[str] = None

@app.get("/")
async def root():
    return {"message": "Sixtyfour Workflow Engine API"}

@app.get("/api/performance-stats")
async def get_performance_stats():
    """Get performance statistics to compare code vs API performance"""
    return {
        "performance_stats": perf_monitor.get_stats(),
        "timestamp": time.time()
    }

@app.get("/api/blocks")
async def get_blocks():
    """Get available block types and their schemas"""
    return {
        "blocks": [
            {
                "type": BlockType.READ_CSV,
                "name": "Read CSV",
                "description": "Load a CSV file into the workflow",
                "parameters": {
                    "file_path": {"type": "string", "required": True, "description": "CSV file (eg. data.csv). It MUST contain a 'name' column!\n\nWe use the path `sixtyfour/data' on the host to map to the container."}
                }
            },
            {
                "type": BlockType.ENRICH_LEAD,
                "name": "Enrich Lead",
                "description": "Enrich lead data using Sixtyfour API",
                "parameters": {
                    "struct": {"type": "object", "required": False, "description": "Fields to collect (e.g., {\"email\": \"The individual's email\", \"phone\": \"The individual's phone number\"}). If not provided, defaults to common fields. MUST BE JSON!"},
                    "research_plan": {"type": "string", "required": False, "description": "Optional research plan to guide enrichment"}
                }
            },
            {
                "type": BlockType.FIND_EMAIL,
                "name": "Find Email",
                "description": "Find email addresses using Sixtyfour API",
                "parameters": {
                    "mode": {"type": "string", "required": False, "description": "Email discovery mode: 'PROFESSIONAL' (default) for company emails, 'PERSONAL' for personal emails"}
                }
            },
            {
                "type": BlockType.FILTER,
                "name": "Filter",
                "description": "Filter rows based on conditions",
                "parameters": {
                    "condition": {"type": "string", "required": False, "description": "Filter condition using pandas.DataFrame filtering (e.g., \"df['name'].str.contains('64')\")."}
                }
            },
            {
                "type": BlockType.SAVE_CSV,
                "name": "Save CSV",
                "description": "Save the dataframe to a CSV file",
                "parameters": {
                    "file_path": {"type": "string", "required": False, "description": "Output file path"}
                }
            },
            ### TODO: implement enrich_company block
            # {
            #     "type": "enrich_company",
            #     "name": "Enrich Company (THIS BLOCK'S BACKEND IS NOT IMPLEMENTED YET!)",
            #     "description": "Enrich company data using Sixtyfour API",
            #     "parameters": {
            #         "struct": {"type": "object", "required": False, "description": "Fields to collect (e.g., {\"num_employees\": \"How many people work there? Give an estimation if the exact value is not known\"}). MUST BE JSON!"},
            #         "research_plan": {"type": "string", "required": False, "description": "Optional research plan to guide enrichment"}
            #     }
            # },
        ]
    }

@app.post("/api/workflows/execute", response_model=JobResponse)
async def execute_workflow(request: WorkflowRequest):
    """Execute a workflow with comprehensive performance tracking"""
    async with telemetry.trace_async("workflow.execute", {
        "workflow.name": request.name,
        "workflow.blocks_count": len(request.blocks),
        "workflow.block_types": [block.get("type") for block in request.blocks]
    }) as span:
        start_time_ns = time.perf_counter_ns()
        
        try:
            job_id = str(uuid.uuid4())
            
            # Track submission timing
            submission_time_us = (time.perf_counter_ns() - start_time_ns) / 1000
            
            # Submit to Celery instead of BackgroundTasks
            task = execute_workflow_task.delay(
                job_id=job_id,
                blocks=request.blocks,
                name=request.name
            )
            
            total_time_us = (time.perf_counter_ns() - start_time_ns) / 1000
            
            # Log performance metrics
            telemetry.log_performance(
                operation="workflow_submit",
                duration_us=total_time_us,
                additional_attrs={
                    "submission_time_us": submission_time_us,
                    "celery_submit_time_us": (total_time_us - submission_time_us),
                    "job_id": job_id,
                    "blocks_count": len(request.blocks)
                }
            )
            
            return JobResponse(
                job_id=job_id,
                status="pending",
                progress=0.0,
                current_block=None,
                current_block_index=None,
                total_blocks=len(request.blocks),
                blocks=request.blocks,
                intermediate_results=None,
                created_at=None,
                started_at=None,
                completed_at=None,
                failed_at=None
            )
        except Exception as e:
            # Record error in span
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/jobs/{job_id}", response_model=JobResponse)
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """Get job status and progress from Celery with detailed step information"""
    # Get Celery task status
    task = execute_workflow_task.AsyncResult(job_id)
    
    # Get job record from database
    job = db.query(Job).filter(Job.task_id == job_id).first()
    
    # Get job steps from database
    steps = db.query(JobStep).filter(JobStep.task_id == job_id).order_by(JobStep.step_index).all()
    step_details = []
    for step in steps:
        step_detail = JobStepDetail(
            id=step.id,
            step_index=step.step_index,
            block_type=step.block_type,
            block_name=step.block_name,
            parameters=step.parameters,
            status=step.status,
            message=step.message,
            started_at=step.started_at.isoformat() if step.started_at else None,
            completed_at=step.completed_at.isoformat() if step.completed_at else None,
            row_count=step.row_count,
            columns=step.columns,
            sample_data=step.sample_data,
            csv_preview=step.csv_preview,
            error=step.error
        )
        step_details.append(step_detail)
    
    # Normalize status to consistent values
    status_map = {
        'SUCCESS': 'completed',
        'FAILURE': 'failed', 
        'STARTED': 'running',
        'PENDING': 'pending'
    }
    normalized_status = status_map.get(job.status, job.status.lower()) if job else 'pending'
    
    # Use database job info if available, otherwise fall back to Celery
    if job:
        return JobResponse(
            job_id=job_id,
            status=normalized_status,
            progress=job.progress,
            current_block=job.current_block,
            current_block_index=job.current_block_index,
            total_blocks=job.total_blocks,
            blocks=job.blocks,
            error=job.error,
            result_path=job.result_path,
            intermediate_results=job.last_meta.get('intermediate_results') if job.last_meta else None,
            steps=step_details,
            created_at=job.created_at.isoformat() if job.created_at else None,
            started_at=job.started_at.isoformat() if job.started_at else None,
            completed_at=job.completed_at.isoformat() if job.completed_at else None,
            failed_at=job.failed_at.isoformat() if job.failed_at else None
        )
    
    # Fallback to Celery-only status if no database record
    elif task.state == 'PENDING':
        return JobResponse(
            job_id=job_id,
            status="pending",
            progress=0.0,
            current_block=None,
            current_block_index=None,
            total_blocks=None,
            blocks=None,
            error=None,
            result_path=None,
            intermediate_results=None,
            steps=[],
            created_at=None,
            started_at=None,
            completed_at=None,
            failed_at=None
        )
    elif task.state == 'PROGRESS':
        meta = task.info or {}
        return JobResponse(
            job_id=job_id,
            status="running",
            progress=meta.get('progress', 0.0),
            current_block=meta.get('current_block'),
            current_block_index=meta.get('current_block_index'),
            total_blocks=meta.get('total_blocks'),
            blocks=None,
            error=None,
            result_path=meta.get('result_path'),
            intermediate_results=meta.get('intermediate_results'),
            steps=[],  # No database steps available
            created_at=None,
            started_at=None,
            completed_at=None,
            failed_at=None
        )
    elif task.state == 'SUCCESS':
        result = task.result or {}
        return JobResponse(
            job_id=job_id,
            status="completed",
            progress=100.0,
            current_block=None,
            current_block_index=None,
            total_blocks=result.get('total_blocks'),
            blocks=None,
            error=None,
            result_path=result.get('result_path'),
            intermediate_results=result.get('intermediate_results'),
            steps=[],  # No database steps available
            created_at=None,
            started_at=None,
            completed_at=result.get('completed_at'),
            failed_at=None
        )
    elif task.state == 'FAILURE':
        # Handle exception object or metadata
        error_message = 'Unknown error'
        if isinstance(task.info, dict):
            meta = task.info
            error_message = meta.get('error', 'Unknown error')
        else:
            # task.info is the exception object itself
            error_message = str(task.info) if task.info else 'Unknown error'
        
        return JobResponse(
            job_id=job_id,
            status="failed",
            progress=0.0,
            current_block=None,
            current_block_index=None,
            total_blocks=None,
            blocks=None,
            error=error_message,
            result_path=None,
            intermediate_results=None,
            steps=[],  # No database steps available
            created_at=None,
            started_at=None,
            completed_at=None,
            failed_at=None
        )
    else:
        raise HTTPException(status_code=404, detail="Job not found")

@app.get("/api/jobs/{job_id}/result")
async def get_job_result(job_id: str):
    """Download the result CSV file"""
    job = engine.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if not job.result_path or not os.path.exists(job.result_path):
        raise HTTPException(status_code=404, detail="Result file not found")
    
    return FileResponse(
        job.result_path,
        media_type="text/csv",
        filename=os.path.basename(job.result_path)
    )

@app.get("/api/jobs")
async def list_jobs(db: Session = Depends(get_db)):
    """List all jobs from database with their current status"""
    jobs = db.query(Job).order_by(Job.created_at.desc()).all()
    
    # Normalize status to consistent values
    status_map = {
        'SUCCESS': 'completed',
        'FAILURE': 'failed', 
        'STARTED': 'running',
        'PENDING': 'pending'
    }
    
    job_list = []
    for job in jobs:
        normalized_status = status_map.get(job.status, job.status.lower())
        job_summary = {
            "job_id": job.task_id,
            "name": job.name,
            "status": normalized_status,
            "progress": job.progress,
            "current_block": job.current_block,
            "current_block_index": job.current_block_index,
            "total_blocks": job.total_blocks,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "failed_at": job.failed_at.isoformat() if job.failed_at else None,
            "result_path": job.result_path,
            "error": job.error
        }
        job_list.append(job_summary)
    
    return {
        "jobs": job_list,
        "total": len(job_list)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

