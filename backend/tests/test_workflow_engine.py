import pytest
import asyncio
import pandas as pd
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
from app.workflow_engine import WorkflowEngine, WorkflowJob
from app.blocks import BlockType, create_block

# Test data directory
TEST_DATA_DIR = Path("/app/data/test_data")  # Docker path
TEST_DATA_DIR.mkdir(exist_ok=True)

@pytest.fixture
def sample_dataframe():
    """Create a sample dataframe for testing."""
    return pd.DataFrame({
        'name': ['John Doe', 'Jane Smith', 'Bob Johnson'],
        'email': ['john@example.com', 'jane@example.com', 'bob@example.com'],
        'company': ['Company A', 'Company B', 'Company C'],
        'title': ['CEO', 'CTO', 'Engineer']
    })

@pytest.fixture
def workflow_engine():
    """Create a WorkflowEngine instance for testing."""
    return WorkflowEngine()

@pytest.fixture
async def sample_job(workflow_engine):
    """Create a sample workflow job for testing."""
    blocks = [
        {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
        {"type": BlockType.FILTER, "parameters": {"condition": "df['name'].str.contains('John', na=False)"}}
    ]
    job = await workflow_engine.create_job(blocks, "Test Workflow")
    return job

class TestWorkflowJob:
    """Test WorkflowJob class functionality."""
    
    def test_workflow_job_creation(self):
        """Test creating a workflow job."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}
        ]
        
        job = WorkflowJob(
            name="Test Workflow",
            blocks=blocks
        )
        
        assert job.name == "Test Workflow"
        assert len(job.blocks) == 2
        assert job.status == "pending"
        assert job.progress == 0.0
        assert job.error is None
        assert job.intermediate_results == []
    
    def test_workflow_job_status_updates(self):
        """Test updating job status."""
        blocks = [{"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}]
        job = WorkflowJob(name="Test", blocks=blocks)
        
        # Test status update
        job.update_status("running", progress=50.0)
        assert job.status == "running"
        assert job.progress == 50.0
        
        # Test completion
        job.update_status("completed", progress=100.0)
        assert job.status == "completed"
        assert job.progress == 100.0
        
        # Test failure
        job.update_status("failed", error="Test error")
        assert job.status == "failed"
        assert job.error == "Test error"

class TestWorkflowEngine:
    """Test WorkflowEngine class functionality."""
    
    @pytest.mark.asyncio
    async def test_create_job(self, workflow_engine):
        """Test creating a new job."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Test Workflow")
        
        assert isinstance(job, WorkflowJob)
        assert job.name == "Test Workflow"
        assert len(job.blocks) == 1
        assert job.status == "pending"
        assert job.job_id in workflow_engine.jobs
    
    @pytest.mark.asyncio
    async def test_get_job(self, workflow_engine, sample_job):
        """Test retrieving a job by ID."""
        retrieved_job = workflow_engine.get_job(sample_job.job_id)
        
        assert retrieved_job is sample_job
        assert retrieved_job.job_id == sample_job.job_id
        assert retrieved_job.name == sample_job.name
    
    def test_get_nonexistent_job(self, workflow_engine):
        """Test getting a job that doesn't exist."""
        with pytest.raises(KeyError):
            workflow_engine.get_job("nonexistent_id")
    
    @pytest.mark.asyncio
    async def test_list_jobs(self, workflow_engine):
        """Test listing all jobs."""
        # Initially should be empty
        jobs = workflow_engine.list_jobs()
        assert len(jobs) == 0
        
        # Create some jobs
        blocks = [{"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}]
        
        job1 = await workflow_engine.create_job(blocks, "Job 1")
        job2 = await workflow_engine.create_job(blocks, "Job 2")
        
        jobs = workflow_engine.list_jobs()
        assert len(jobs) == 2
        job_ids = [job.job_id for job in jobs]
        assert job1.job_id in job_ids
        assert job2.job_id in job_ids
    
    @pytest.mark.asyncio
    async def test_execute_simple_workflow(self, workflow_engine, sample_dataframe):
        """Test executing a simple workflow with mocked blocks."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Simple Test")
        
        # Mock the block execution to avoid file operations
        with patch('app.blocks.ReadCSVBlock.execute', new_callable=AsyncMock) as mock_read, \
             patch('app.blocks.SaveCSVBlock.execute', new_callable=AsyncMock) as mock_save:
            
            mock_read.return_value = sample_dataframe
            mock_save.return_value = sample_dataframe
            
            await workflow_engine.execute_job(job.job_id)
            
            # Verify job completed successfully
            assert job.status == "completed"
            assert job.progress == 100.0
            assert job.error is None
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_filter(self, workflow_engine, sample_dataframe):
        """Test executing a workflow with a filter block."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
            {"type": BlockType.FILTER, "parameters": {"condition": "df['name'].str.contains('John', na=False)"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "filtered.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Filter Test")
        
        # Mock the block execution
        with patch('app.blocks.ReadCSVBlock.execute', new_callable=AsyncMock) as mock_read, \
             patch('app.blocks.FilterBlock.execute', new_callable=AsyncMock) as mock_filter, \
             patch('app.blocks.SaveCSVBlock.execute', new_callable=AsyncMock) as mock_save:
            
            mock_read.return_value = sample_dataframe
            mock_filter.return_value = sample_dataframe[sample_dataframe['name'].str.contains('John', na=False)]
            mock_save.return_value = sample_dataframe[sample_dataframe['name'].str.contains('John', na=False)]
            
            await workflow_engine.execute_job(job.job_id)
            
            assert job.status == "completed"
            assert job.progress == 100.0
            assert len(job.intermediate_results) == 3  # One for each block
    
    @pytest.mark.asyncio
    async def test_execute_workflow_with_error(self, workflow_engine):
        """Test executing a workflow that encounters an error."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "nonexistent.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Error Test")
        
        # Execute the job - should fail due to missing file
        await workflow_engine.execute_job(job.job_id)
        
        assert job.status == "failed"
        assert job.error is not None
        assert "not found" in job.error.lower()
    
    @pytest.mark.asyncio
    async def test_progress_tracking(self, workflow_engine, sample_dataframe):
        """Test that progress is tracked correctly during execution."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
            {"type": BlockType.FILTER, "parameters": {"condition": "df['name'].str.contains('test')"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Progress Test")
        
        with patch('app.blocks.ReadCSVBlock.execute', new_callable=AsyncMock) as mock_read, \
             patch('app.blocks.FilterBlock.execute', new_callable=AsyncMock) as mock_filter, \
             patch('app.blocks.SaveCSVBlock.execute', new_callable=AsyncMock) as mock_save:
            
            mock_read.return_value = sample_dataframe
            mock_filter.return_value = sample_dataframe
            mock_save.return_value = sample_dataframe
            
            await workflow_engine.execute_job(job.job_id)
            
            # Progress should be 100% when completed
            assert job.progress == 100.0
            assert len(job.intermediate_results) == 3
    
    @pytest.mark.asyncio
    async def test_intermediate_results(self, workflow_engine, sample_dataframe):
        """Test that intermediate results are stored correctly."""
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "test.csv"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "output.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Results Test")
        
        with patch('app.blocks.ReadCSVBlock.execute', new_callable=AsyncMock) as mock_read, \
             patch('app.blocks.SaveCSVBlock.execute', new_callable=AsyncMock) as mock_save:
            
            mock_read.return_value = sample_dataframe
            mock_save.return_value = sample_dataframe
            
            await workflow_engine.execute_job(job.job_id)
            
            # Check intermediate results
            assert len(job.intermediate_results) == 2
            
            # First result (read_csv)
            read_result = job.intermediate_results[0]
            assert read_result["block_name"] == "read_csv"
            assert read_result["row_count"] == len(sample_dataframe)
            assert "columns" in read_result
            assert "sample_data" in read_result
            
            # Second result (save_csv)
            save_result = job.intermediate_results[1]
            assert save_result["block_name"] == "save_csv"
            assert save_result["row_count"] == len(sample_dataframe)

class TestWorkflowEngineIntegration:
    """Integration tests for WorkflowEngine with real blocks."""
    
    @pytest.mark.asyncio
    async def test_real_csv_workflow(self, workflow_engine):
        """Test workflow execution with real CSV operations."""
        # Create a test CSV file
        test_csv_path = TEST_DATA_DIR / "integration_test.csv"
        test_data = pd.DataFrame({
            'name': ['Alice', 'Bob', 'Charlie'],
            'value': [10, 20, 30]
        })
        test_data.to_csv(test_csv_path, index=False)
        
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": "integration_test.csv"}},
            {"type": BlockType.FILTER, "parameters": {"condition": "df['value'] > 15"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": "filtered_integration_test.csv"}}
        ]
        
        job = await workflow_engine.create_job(blocks, "Real CSV Test")
        
        try:
            await workflow_engine.execute_job(job.job_id)
            
            assert job.status == "completed"
            assert job.progress == 100.0
            
            # Verify the filtered file was created
            output_path = TEST_DATA_DIR / "filtered_integration_test.csv"
            assert output_path.exists()
            
            # Check the filtered data
            filtered_data = pd.read_csv(output_path)
            assert len(filtered_data) == 2  # Bob and Charlie
            assert all(filtered_data['value'] > 15)
            
        finally:
            # Clean up test files
            if test_csv_path.exists():
                test_csv_path.unlink()
            output_path = TEST_DATA_DIR / "filtered_integration_test.csv"
            if output_path.exists():
                output_path.unlink()

if __name__ == "__main__":
    pytest.main([__file__, "-v"])


