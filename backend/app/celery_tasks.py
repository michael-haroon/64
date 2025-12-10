from celery import Task
from app.celery_app import celery_app
from app.workflow_engine import WorkflowEngine, WorkflowJob
from app.blocks import BlockType, create_block
from app.database import SessionLocal, init_db
from app.models import Job, JobStep
from typing import List, Dict, Any
import pandas as pd
import math
import asyncio
from datetime import datetime
import uuid
import json

class WorkflowTask(Task):
    """Custom task class for workflow execution"""
    
    def __init__(self):
        self.engine = WorkflowEngine()

@celery_app.task(bind=True, base=WorkflowTask)
def execute_workflow_task(self, job_id: str, blocks: List[Dict[str, Any]], name: str = "Untitled Workflow"):
    """Execute a workflow as a Celery task with detailed step tracking"""
    db = SessionLocal()
    try:
        # Initialize database if needed
        init_db()
        
        # Create job record in database
        job = Job(
            task_id=job_id,
            name=name,
            status="PENDING",
            progress=0.0,
            total_blocks=len(blocks),
            blocks=blocks,
            parameters=blocks  # Store blocks as parameters for reference
        )
        db.add(job)
        db.commit()
        
        # Update initial state
        self.update_state(
            state='STARTED',
            meta={
                'progress': 0,
                'current_block': None,
                'current_block_index': None,
                'total_blocks': len(blocks),
                'status': 'starting',
                'message': 'Initializing workflow execution'
            }
        )
        
        # Update job status
        job.status = "STARTED"
        job.started_at = datetime.now()
        db.commit()
        
        df = None
        total_blocks = len(blocks)
        intermediate_results = []
        read_csv_count = 0
        
        for idx, block_config in enumerate(blocks):
            block_type = block_config.get("type", "unknown")
            block_parameters = block_config.get("parameters", {})

            if block_type == BlockType.READ_CSV:
                read_csv_count += 1
            if read_csv_count > 1:
                raise ValueError("Only one 'Read CSV' block is allowed in the workflow")
            
            # Create job step record
            step = JobStep(
                task_id=job_id,
                step_index=idx,
                block_type=block_type,
                block_name=block_config.get("type", "unknown"),
                parameters=block_parameters,
                status="STARTED",
                message=f"Starting {block_type} execution"
            )
            db.add(step)
            db.commit()
            
            # Update progress with step details
            progress = (idx / total_blocks) * 100
            meta = {
                'progress': progress,
                'current_block': block_type,
                'current_block_index': idx,
                'total_blocks': total_blocks,
                'status': f'executing {block_type}',
                'message': f'Executing {block_type} with parameters: {json.dumps(block_parameters, indent=2)}',
                'step_parameters': block_parameters,
                'step_started': True
            }
            
            self.update_state(state='PROGRESS', meta=meta)
            
            # Update job record
            job.current_block = block_type
            job.current_block_index = idx
            job.progress = progress
            job.last_state = "PROGRESS"
            job.last_meta = meta
            db.commit()
            
            # Create and execute block
            block = create_block(block_config)
            
            # Run async block in sync context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                df = loop.run_until_complete(block.execute(df))
            finally:
                loop.close()
            
            # Generate CSV preview and sample data
            csv_preview = None
            sample_data = []
            row_count = 0
            columns = []
            
            if df is not None and not df.empty:
                # Generate CSV preview (first 5 rows)
                preview_df = df.head(5)
                csv_preview = preview_df.to_csv(index=False)
                
                # Generate sample data for JSON (first 100 rows for better visibility)
                sample_df = df.head(100)
                sample_dict = sample_df.to_dict('records')
                
                # Convert NaN/Inf values to None for JSON serialization
                for record in sample_dict:
                    for key, value in record.items():
                        if isinstance(value, float):
                            if math.isnan(value) or math.isinf(value):
                                record[key] = None
                        elif pd.isna(value):
                            record[key] = None
                sample_data = sample_dict
                
                row_count = len(df)
                columns = list(df.columns)
            
            # Update step with results
            step.status = "COMPLETED"
            step.row_count = row_count
            step.columns = columns
            step.sample_data = sample_data
            step.csv_preview = csv_preview
            step.completed_at = datetime.now()
            step.message = f"Completed {block_type} execution. Processed {row_count} rows."
            db.commit()
            
            # Store intermediate result for legacy compatibility
            intermediate_result = {
                "block_index": idx,
                "block_type": block_type,
                "block_name": block_config.get("type", "unknown"),
                "row_count": row_count,
                "columns": columns,
                "sample_data": sample_data,
                "parameters": block_parameters,
                "csv_preview": csv_preview
            }
            intermediate_results.append(intermediate_result)
            
            # Update job record with intermediate results progressively
            job.last_meta = job.last_meta or {}
            job.last_meta['intermediate_results'] = intermediate_results
            db.commit()
            
            # Update progress with step completion details
            progress = ((idx + 1) / total_blocks) * 100
            meta = {
                'progress': progress,
                'current_block': block_type,
                'current_block_index': idx,
                'total_blocks': total_blocks,
                'status': f'completed {block_type}',
                'message': f'Completed {block_type}. Processed {row_count} rows with columns: {", ".join(columns)}',
                'step_completed': True,
                'step_results': {
                    'row_count': row_count,
                    'columns': columns,
                    'sample_data': sample_data[:5],  # Limit for progress update
                    'csv_preview': csv_preview
                }
            }
            
            self.update_state(state='PROGRESS', meta=meta)
            
            # Update job record
            job.progress = progress
            job.last_meta = meta
            db.commit()
        
        # Get result path if last block was Save CSV
        result_path = None
        if blocks and blocks[-1].get("type") == "save_csv":
            result_path = blocks[-1].get("parameters", {}).get("file_path")
        
        # Final success update
        final_meta = {
            'progress': 100,
            'current_block': None,
            'current_block_index': None,
            'total_blocks': total_blocks,
            'status': 'completed',
            'message': 'Workflow execution completed successfully',
            'result_path': result_path,
            'intermediate_results': intermediate_results,
            'completed_at': datetime.now().isoformat(),
            'total_steps_completed': len(intermediate_results)
        }
        
        self.update_state(state='SUCCESS', meta=final_meta)
        
        # Update job record
        job.status = "SUCCESS"
        job.progress = 100.0
        job.current_block = None
        job.current_block_index = None
        job.result_path = result_path
        job.completed_at = datetime.now()
        job.last_state = "SUCCESS"
        job.last_meta = final_meta
        db.commit()
        
        return {
            'status': 'completed',
            'job_id': job_id,
            'result_path': result_path,
            'intermediate_results': intermediate_results,
            'completed_at': datetime.now().isoformat(),
            'total_steps': len(intermediate_results)
        }
        
    except Exception as e:
        # Update database only - let Celery handle the exception automatically
        if job:
            job.status = "FAILURE"
            job.error = str(e)
            job.failed_at = datetime.now()
            job.last_state = "FAILURE"
            job.last_meta = {
                'current_block': job.current_block,
                'current_block_index': job.current_block_index,
                'total_blocks': len(blocks),
                'error': str(e),
                'progress': job.progress
            }
            db.commit()
        
        # Update current step with error if exists
        if job and blocks and job.current_block_index is not None:
            current_step = db.query(JobStep).filter(
                JobStep.task_id == job_id,
                JobStep.step_index == job.current_block_index
            ).first()
            if current_step:
                current_step.status = "FAILED"
                current_step.error = str(e)
                current_step.completed_at = datetime.now()
                current_step.message = f"Failed during {current_step.block_type} execution: {str(e)}"
                db.commit()
        
        # Let Celery handle the exception itself - it will automatically store exc_type, exc_message, etc.
        raise
        
    finally:
        db.close()

@celery_app.task(bind=True)
def enrich_lead_task(self, lead_data: Dict[str, Any], struct: Dict[str, Any] = None, research_plan: str = None):
    """Enrich a single lead as a Celery task"""
    try:
        from app.blocks import EnrichLeadBlock
        
        self.update_state(
            state='PROGRESS',
            meta={'status': 'enriching lead', 'progress': 50}
        )
        
        # Create block with parameters
        parameters = {
            'struct': struct or {},
            'research_plan': research_plan
        }
        block = EnrichLeadBlock(parameters)
        
        # Create dataframe from lead data
        df = pd.DataFrame([lead_data])
        
        # Execute enrichment
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result_df = loop.run_until_complete(block.execute(df))
        finally:
            loop.close()
        
        # Return enriched data
        enriched_data = result_df.iloc[0].to_dict()
        
        self.update_state(
            state='SUCCESS',
            meta={
                'status': 'completed',
                'progress': 100,
                'result': enriched_data
            }
        )
        
        return enriched_data
        
    except Exception as e:
        self.update_state(
            state='FAILURE',
            meta={'status': 'failed', 'error': str(e)}
        )
        raise

@celery_app.task(bind=True)
def find_email_task(self, lead_data: Dict[str, Any], mode: str = "PROFESSIONAL"):
    """Find email for a single lead as a Celery task"""
    try:
        from app.blocks import FindEmailBlock
        
        self.update_state(
            state='PROGRESS',
            meta={'status': 'finding email', 'progress': 50}
        )
        
        # Create block with parameters
        parameters = {'mode': mode}
        block = FindEmailBlock(parameters)
        
        # Create dataframe from lead data
        df = pd.DataFrame([lead_data])
        
        # Execute email finding
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result_df = loop.run_until_complete(block.execute(df))
        finally:
            loop.close()
        
        # Return result
        result_data = result_df.iloc[0].to_dict()
        
        self.update_state(
            state='SUCCESS',
            meta={
                'status': 'completed',
                'progress': 100,
                'result': result_data
            }
        )
        
        return result_data
        
    except Exception as e:
        self.update_state(
            state='FAILURE',
            meta={'status': 'failed', 'error': str(e)}
        )
        raise
