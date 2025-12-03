import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid
import math
import pandas as pd
from app.blocks import create_block, Block

class WorkflowJob:
    """Represents a workflow execution job"""
    
    def __init__(self, blocks: List[Dict[str, Any]], name: str = "Untitled Workflow"):
        self.job_id = str(uuid.uuid4())
        self.name = name
        self.blocks = blocks
        self.status = "pending"  # pending, running, completed, failed
        self.progress = 0.0
        self.current_block = None
        self.current_block_index = None  # Track which block is currently running
        self.error = None
        self.result_path = None
        self.created_at = datetime.now()
        self.started_at = None
        self.completed_at = None
        self.failed_at = None
        self.df = None  # Current dataframe state
        self.intermediate_results = []  # Store results after each block

class WorkflowEngine:
    """Manages workflow execution"""
    
    def __init__(self):
        self.jobs: Dict[str, WorkflowJob] = {}
    
    async def create_job(self, blocks: List[Dict[str, Any]], name: str = "Untitled Workflow") -> WorkflowJob:
        """Create a new workflow job"""
        job = WorkflowJob(blocks, name)
        self.jobs[job.job_id] = job
        return job
    
    def get_job(self, job_id: str) -> Optional[WorkflowJob]:
        """Get a job by ID"""
        return self.jobs.get(job_id)
    
    def list_jobs(self) -> List[WorkflowJob]:
        """List all jobs"""
        return list(self.jobs.values())
    
    
    async def _execute_job(self, job_id: str):
        """Execute a workflow job"""
        job = self.jobs.get(job_id)
        if not job:
            return
        
        try:
            job.status = "running"
            job.started_at = datetime.now()
            job.progress = 0.0
            job.error = None
            
            df = None
            total_blocks = len(job.blocks)
            
            for idx, block_config in enumerate(job.blocks):
                block_type = block_config.get("type", "unknown")
                job.current_block = block_type
                job.current_block_index = idx
                job.progress = (idx / total_blocks) * 100
                
                # Create and execute block
                block = create_block(block_config)
                df = await block.execute(df)
                job.df = df
                
                # Store intermediate result (convert to dict for JSON serialization)
                # Replace NaN/Inf values with None for JSON compatibility
                sample_data = []
                if df is not None and not df.empty:
                    # Get sample data and replace NaN/Inf with None
                    sample_df = df.head(10)
                    sample_dict = sample_df.to_dict('records')
                    # Convert any NaN/Inf values to None for JSON serialization
                    for record in sample_dict:
                        for key, value in record.items():
                            if isinstance(value, float):
                                if math.isnan(value) or math.isinf(value):
                                    record[key] = None
                            elif pd.isna(value):
                                record[key] = None
                    sample_data = sample_dict
                
                intermediate_result = {
                    "block_index": idx,
                    "block_type": block_type,
                    "block_name": block_config.get("type", "unknown"),
                    "row_count": len(df) if df is not None else 0,
                    "columns": list(df.columns) if df is not None and not df.empty else [],
                    "sample_data": sample_data
                }
                job.intermediate_results.append(intermediate_result)
                
                # Update progress
                job.progress = ((idx + 1) / total_blocks) * 100
            
            # If the last block was Save CSV, get the result path
            if job.blocks and job.blocks[-1].get("type") == "save_csv":
                job.result_path = job.blocks[-1].get("parameters", {}).get("file_path")
            
            job.status = "completed"
            job.progress = 100.0
            job.completed_at = datetime.now()
            job.current_block = None
            job.current_block_index = None
            
        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            job.failed_at = datetime.now()
            job.current_block = None
            job.current_block_index = None

