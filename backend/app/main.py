from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
from dotenv import load_dotenv

from app.workflow_engine import WorkflowEngine, WorkflowJob
from app.blocks import BlockType

load_dotenv()

app = FastAPI(title="Sixtyfour Workflow Engine")

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize workflow engine
engine = WorkflowEngine()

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
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    failed_at: Optional[str] = None

@app.get("/")
async def root():
    return {"message": "Sixtyfour Workflow Engine API"}

@app.get("/api/blocks")
async def get_blocks():
    """Get available block types and their schemas"""
    return {
        "blocks": [
            {
                "type": "read_csv",
                "name": "Read CSV",
                "description": "Load a CSV file into the workflow",
                "parameters": {
                    "file_path": {"type": "string", "required": True, "description": "Path to CSV file"}
                }
            },
            {
                "type": "enrich_lead",
                "name": "Enrich Lead",
                "description": "Enrich lead data using Sixtyfour API",
                "parameters": {
                    "struct": {"type": "object", "required": False, "description": "Fields to collect (e.g., {\"email\": \"The individual's email\", \"phone\": \"The individual's phone number\"}). If not provided, defaults to common fields. MUST BE JSON!"},
                    "research_plan": {"type": "string", "required": False, "description": "Optional research plan to guide enrichment"}
                }
            },
            {
                "type": "find_email",
                "name": "Find Email",
                "description": "Find email addresses using Sixtyfour API",
                "parameters": {
                    "mode": {"type": "string", "required": False, "description": "Email discovery mode: 'PROFESSIONAL' (default) for company emails, 'PERSONAL' for personal emails"}
                }
            },
            {
                "type": "filter",
                "name": "Filter",
                "description": "Filter rows based on conditions",
                "parameters": {
                    "condition": {"type": "string", "required": True, "description": "Filter condition (e.g., \"df['name'].str.contains('64')\")"}
                }
            },
            {
                "type": "save_csv",
                "name": "Save CSV",
                "description": "Save the dataframe to a CSV file",
                "parameters": {
                    "file_path": {"type": "string", "required": True, "description": "Output file path"}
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
async def execute_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """Execute a workflow"""
    try:
        job = await engine.create_job(request.blocks, request.name)
        # Start execution in background
        background_tasks.add_task(engine._execute_job, job.job_id)
        return JobResponse(
            job_id=job.job_id,
            status=job.status,
            progress=job.progress,
            current_block=job.current_block,
            current_block_index=job.current_block_index,
            total_blocks=len(job.blocks) if job.blocks else None,
            blocks=job.blocks,
            intermediate_results=None,
            created_at=job.created_at.isoformat() if job.created_at else None,
            started_at=job.started_at.isoformat() if job.started_at else None,
            completed_at=job.completed_at.isoformat() if job.completed_at else None,
            failed_at=job.failed_at.isoformat() if job.failed_at else None
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/jobs/{job_id}", response_model=JobResponse)
async def get_job_status(job_id: str):
    """Get job status and progress"""
    job = engine.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return JobResponse(
        job_id=job.job_id,
        status=job.status,
        progress=job.progress,
        current_block=job.current_block,
        current_block_index=job.current_block_index,
        total_blocks=len(job.blocks) if job.blocks else None,
        blocks=job.blocks,
        error=job.error,
        result_path=job.result_path,
        intermediate_results=[
            IntermediateResult(**result) for result in job.intermediate_results
        ] if job.intermediate_results else None,
        created_at=job.created_at.isoformat() if job.created_at else None,
        started_at=job.started_at.isoformat() if job.started_at else None,
        completed_at=job.completed_at.isoformat() if job.completed_at else None,
        failed_at=job.failed_at.isoformat() if job.failed_at else None
    )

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
async def list_jobs():
    """List all jobs"""
    jobs = engine.list_jobs()
    return {
        "jobs": [
            {
                "job_id": job.job_id,
                "name": job.name,
                "status": job.status,
                "progress": job.progress,
                "created_at": job.created_at.isoformat() if job.created_at else None
            }
            for job in jobs
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

