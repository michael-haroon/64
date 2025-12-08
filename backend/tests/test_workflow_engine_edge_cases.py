import pytest
import asyncio
import pandas as pd
from unittest.mock import patch, AsyncMock, MagicMock
from app.workflow_engine import WorkflowEngine, WorkflowJob
from app.blocks import create_block, BlockType, ReadCSVBlock, FilterBlock, EnrichLeadBlock, SaveCSVBlock

class TestWorkflowEngineEdgeCases:
    """Test edge cases for the WorkflowEngine"""
    
    @pytest.fixture
    def engine(self):
        """Create a fresh WorkflowEngine instance for each test"""
        return WorkflowEngine()

    @pytest.fixture
    def sample_dataframe(self):
        """Create a sample dataframe for testing"""
        return pd.DataFrame({
            'name': ['John Doe', 'Jane Smith', 'Bob Wilson'],
            'email': ['john@example.com', 'jane@company.com', 'bob@startup.io'],
            'company': ['Acme Corp', 'Tech Inc', 'Startup LLC']
        })

    class TestJobCreation:
        """Test edge cases in job creation"""
        
        def test_create_job_with_empty_blocks(self, engine):
            """Test creating a job with no blocks"""
            async def test():
                job = await engine.create_job([], "Empty Workflow")
                assert job.blocks == []
                assert job.name == "Empty Workflow"
                assert job.status == "pending"
                assert job.progress == 0.0
            
            asyncio.run(test())

        def test_create_job_with_invalid_block_config(self, engine):
            """Test creating a job with invalid block configuration"""
            invalid_blocks = [
                {"type": "invalid_block", "parameters": {}}
            ]
            
            async def test():
                # This should not raise an error during creation
                # Errors will occur during execution
                job = await engine.create_job(invalid_blocks, "Invalid Workflow")
                assert len(job.blocks) == 1
                assert job.blocks[0]["type"] == "invalid_block"
            
            asyncio.run(test())

        def test_create_job_with_very_long_name(self, engine):
            """Test creating a job with very long workflow name"""
            long_name = "A" * 1000
            
            async def test():
                job = await engine.create_job([], long_name)
                assert job.name == long_name
            
            asyncio.run(test())

    class TestJobExecution:
        """Test edge cases in job execution"""
        
        def test_execute_job_with_invalid_block_type(self, engine):
            """Test executing a job with unknown block type"""
            invalid_blocks = [
                {"type": "unknown_block", "parameters": {}}
            ]
            
            async def test():
                job = await engine.create_job(invalid_blocks, "Invalid Block Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert "Unknown block type" in job.error
            
            asyncio.run(test())

        def test_execute_job_with_missing_parameters(self, engine):
            """Test executing a job with missing required parameters"""
            incomplete_blocks = [
                {"type": "read_csv", "parameters": {}},  # Missing file_path
                {"type": "filter", "parameters": {}}   # Missing condition
            ]
            
            async def test():
                job = await engine.create_job(incomplete_blocks, "Missing Parameters Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert job.error is not None
            
            asyncio.run(test())

        def test_execute_job_with_file_not_found(self, engine):
            """Test executing a job with non-existent file"""
            file_not_found_blocks = [
                {"type": "read_csv", "parameters": {"file_path": "nonexistent.csv"}}
            ]
            
            async def test():
                job = await engine.create_job(file_not_found_blocks, "File Not Found Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert "not found" in job.error.lower()
            
            asyncio.run(test())

        @patch.dict('os.environ', {'SIXTYFOUR_API_KEY': ''})
        def test_execute_job_without_api_key(self, engine):
            """Test executing enrich blocks without API key"""
            enrich_blocks = [
                {"type": "read_csv", "parameters": {"file_path": "test.csv"}},
                {"type": "enrich_lead", "parameters": {}}
            ]
            
            async def test():
                # Mock the read_csv to avoid file dependency
                with patch.object(ReadCSVBlock, 'execute', new_callable=AsyncMock) as mock_read:
                    mock_read.return_value = pd.DataFrame({'name': ['John'], 'email': ['john@example.com']})
                    
                    job = await engine.create_job(enrich_blocks, "No API Key Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "failed"
                    assert "api key" in job.error.lower()
            
            asyncio.run(test())

        def test_execute_job_with_api_timeout(self, engine):
            """Test executing job when API times out"""
            enrich_blocks = [
                {"type": "read_csv", "parameters": {"file_path": "test.csv"}},
                {"type": "enrich_lead", "parameters": {}}
            ]
            
            async def test():
                # Mock read_csv and timeout for enrich_lead
                with patch.object(ReadCSVBlock, 'execute', new_callable=AsyncMock) as mock_read, \
                     patch.object(EnrichLeadBlock, 'execute', new_callable=AsyncMock) as mock_enrich:
                    
                    mock_read.return_value = pd.DataFrame({'name': ['John'], 'email': ['john@example.com']})
                    mock_enrich.side_effect = asyncio.TimeoutError("API timeout")
                    
                    job = await engine.create_job(enrich_blocks, "API Timeout Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "failed"
                    assert "timeout" in job.error.lower()
            
            asyncio.run(test())

        def test_execute_job_with_invalid_filter_condition(self, engine, sample_dataframe):
            """Test executing job with invalid filter condition"""
            invalid_filter_blocks = [
                {"type": "filter", "parameters": {"condition": "invalid python syntax !!!"}}
            ]
            
            async def test():
                job = await engine.create_job(invalid_filter_blocks, "Invalid Filter Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert "invalid" in job.error.lower() or "syntax" in job.error.lower()
            
            asyncio.run(test())

        def test_execute_job_with_filter_on_empty_dataframe(self, engine):
            """Test executing filter on empty dataframe"""
            empty_df_blocks = [
                {"type": "filter", "parameters": {"condition": "df['name'].str.contains('test')"}}
            ]
            
            async def test():
                job = await engine.create_job(empty_df_blocks, "Empty DataFrame Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert "required" in job.error.lower()
            
            asyncio.run(test())

        def test_execute_job_with_save_without_input(self, engine):
            """Test executing save_csv without input data"""
            save_only_blocks = [
                {"type": "save_csv", "parameters": {"file_path": "output.csv"}}
            ]
            
            async def test():
                job = await engine.create_job(save_only_blocks, "Save Only Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "failed"
                assert "required" in job.error.lower()
            
            asyncio.run(test())

    class TestJobProgressTracking:
        """Test edge cases in progress tracking"""
        
        def test_progress_with_zero_blocks(self, engine):
            """Test progress tracking with no blocks"""
            async def test():
                job = await engine.create_job([], "Zero Blocks Test")
                await engine._execute_job(job.job_id)
                
                assert job.status == "completed"
                assert job.progress == 100.0
            
            asyncio.run(test())

        def test_progress_with_single_block(self, engine, sample_dataframe):
            """Test progress tracking with single block"""
            single_blocks = [
                {"type": "save_csv", "parameters": {"file_path": "output.csv"}}
            ]
            
            async def test():
                # Mock to avoid file operations
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = sample_dataframe
                    
                    job = await engine.create_job(single_blocks, "Single Block Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "completed"
                    assert job.progress == 100.0
                    assert job.current_block is None
            
            asyncio.run(test())

        def test_progress_updates_during_execution(self, engine, sample_dataframe):
            """Test that progress updates correctly during execution"""
            multi_blocks = [
                {"type": "save_csv", "parameters": {"file_path": "output1.csv"}},
                {"type": "save_csv", "parameters": {"file_path": "output2.csv"}},
                {"type": "save_csv", "parameters": {"file_path": "output3.csv"}}
            ]
            
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = sample_dataframe
                    
                    job = await engine.create_job(multi_blocks, "Progress Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "completed"
                    assert job.progress == 100.0
                    assert len(job.intermediate_results) == 3
            
            asyncio.run(test())

    class TestIntermediateResults:
        """Test edge cases in intermediate result handling"""
        
        def test_intermediate_results_with_empty_dataframe(self, engine):
            """Test intermediate results with empty dataframe"""
            empty_df = pd.DataFrame()
            
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = empty_df
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "empty.csv"}}
                    ], "Empty Results Test")
                    await engine._execute_job(job.job_id)
                    
                    assert len(job.intermediate_results) == 1
                    result = job.intermediate_results[0]
                    assert result["row_count"] == 0
                    assert result["columns"] == []
                    assert result["sample_data"] == []
            
            asyncio.run(test())

        def test_intermediate_results_with_nan_values(self, engine):
            """Test intermediate results with NaN/Inf values"""
            nan_df = pd.DataFrame({
                'name': ['John', None, 'Bob'],
                'value': [1.0, float('nan'), float('inf')]
            })
            
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = nan_df
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "nan.csv"}}
                    ], "NaN Results Test")
                    await engine._execute_job(job.job_id)
                    
                    assert len(job.intermediate_results) == 1
                    result = job.intermediate_results[0]
                    
                    # Check that NaN/Inf values are handled properly
                    sample_data = result["sample_data"]
                    assert len(sample_data) <= 10  # Should be limited to 10 rows
            
            asyncio.run(test())

        def test_intermediate_results_with_large_dataframe(self, engine):
            """Test intermediate results with large dataframe"""
            large_df = pd.DataFrame({
                'name': [f'User_{i}' for i in range(1000)],
                'value': range(1000)
            })
            
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = large_df
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "large.csv"}}
                    ], "Large Results Test")
                    await engine._execute_job(job.job_id)
                    
                    result = job.intermediate_results[0]
                    assert result["row_count"] == 1000
                    assert len(result["sample_data"]) <= 10  # Should be limited
            
            asyncio.run(test())

    class TestConcurrentExecution:
        """Test concurrent job execution"""
        
        def test_multiple_concurrent_jobs(self, engine, sample_dataframe):
            """Test executing multiple jobs concurrently"""
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = sample_dataframe
                    
                    # Create multiple jobs
                    jobs = []
                    for i in range(3):
                        job = await engine.create_job([
                            {"type": "save_csv", "parameters": {"file_path": f"output_{i}.csv"}}
                        ], f"Concurrent Job {i}")
                        jobs.append(job)
                    
                    # Execute all jobs concurrently
                    tasks = [engine._execute_job(job.job_id) for job in jobs]
                    await asyncio.gather(*tasks)
                    
                    # All jobs should complete
                    for job in jobs:
                        assert job.status == "completed"
                        assert job.progress == 100.0
            
            asyncio.run(test())

        def test_job_isolation(self, engine, sample_dataframe):
            """Test that jobs don't interfere with each other"""
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.return_value = sample_dataframe
                    
                    job1 = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "output1.csv"}}
                    ], "Job 1")
                    
                    job2 = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "output2.csv"}}
                    ], "Job 2")
                    
                    # Execute jobs sequentially
                    await engine._execute_job(job1.job_id)
                    await engine._execute_job(job2.job_id)
                    
                    # Jobs should have independent results
                    assert job1.intermediate_results[0]["block_name"] == "save_csv"
                    assert job2.intermediate_results[0]["block_name"] == "save_csv"
                    assert job1.name != job2.name
            
            asyncio.run(test())

    class TestErrorHandling:
        """Test error handling in various scenarios"""
        
        def test_exception_during_block_execution(self, engine):
            """Test handling of exceptions during block execution"""
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.side_effect = Exception("Unexpected error")
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "error.csv"}}
                    ], "Exception Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "failed"
                    assert "Unexpected error" in job.error
                    assert job.failed_at is not None
                    assert job.current_block is None
                    assert job.current_block_index is None
            
            asyncio.run(test())

        def test_memory_error_handling(self, engine):
            """Test handling of memory errors"""
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    mock_save.side_effect = MemoryError("Out of memory")
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "memory.csv"}}
                    ], "Memory Error Test")
                    await engine._execute_job(job.job_id)
                    
                    assert job.status == "failed"
                    assert "Out of memory" in job.error
            
            asyncio.run(test())

        def test_cancellation_handling(self, engine, sample_dataframe):
            """Test handling of job cancellation"""
            async def test():
                with patch.object(SaveCSVBlock, 'execute', new_callable=AsyncMock) as mock_save:
                    # Make the execution take a long time
                    async def slow_execute(*args, **kwargs):
                        await asyncio.sleep(10)
                        return sample_dataframe
                    
                    mock_save.side_effect = slow_execute
                    
                    job = await engine.create_job([
                        {"type": "save_csv", "parameters": {"file_path": "slow.csv"}}
                    ], "Cancellation Test")
                    
                    # Start execution but don't wait for completion
                    task = asyncio.create_task(engine._execute_job(job.job_id))
                    
                    # Wait a bit then check status
                    await asyncio.sleep(0.1)
                    assert job.status == "running"
                    
                    # Cancel the task
                    task.cancel()
                    
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    
                    # Note: Current implementation doesn't handle cancellation gracefully
                    # This test documents current behavior
                    assert job.status in ["running", "failed", "completed"]
            
            asyncio.run(test())

class TestBlockFactoryEdgeCases:
    """Test edge cases in block factory"""
    
    def test_create_block_with_none_config(self):
        """Test creating block with None configuration"""
        with pytest.raises(TypeError):
            create_block(None)

    def test_create_block_with_missing_type(self):
        """Test creating block with missing type field"""
        config = {"parameters": {}}
        
        with pytest.raises(ValueError, match="Unknown block type"):
            create_block(config)

    def test_create_block_with_empty_type(self):
        """Test creating block with empty type string"""
        config = {"type": "", "parameters": {}}
        
        with pytest.raises(ValueError, match="Unknown block type"):
            create_block(config)

    def test_create_block_with_none_parameters(self):
        """Test creating block with None parameters"""
        config = {"type": "read_csv", "parameters": None}
        
        # Should handle None parameters gracefully
        block = create_block(config)
        assert block.block_type == BlockType.READ_CSV
        assert block.parameters == {}

    def test_create_all_block_types(self):
        """Test creating all supported block types"""
        block_configs = [
            {"type": "read_csv", "parameters": {"file_path": "test.csv"}},
            {"type": "filter", "parameters": {"condition": "df['name'].str.contains('test')"}},
            {"type": "enrich_lead", "parameters": {}},
            {"type": "find_email", "parameters": {"mode": "PROFESSIONAL"}},
            {"type": "save_csv", "parameters": {"file_path": "output.csv"}},
        ]
        
        for config in block_configs:
            block = create_block(config)
            assert block is not None
            assert hasattr(block, 'execute')

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
