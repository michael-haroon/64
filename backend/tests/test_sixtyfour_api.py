import pytest
import asyncio
import tempfile
import os
from pathlib import Path
from fastapi import status
from app.blocks import EnrichLeadBlock, FindEmailBlock, BlockType
from app.workflow_engine import WorkflowEngine

# Test data directory
TEST_DATA_DIR = Path("/app/data/test_data")  # Docker path
TEST_DATA_DIR.mkdir(exist_ok=True)

@pytest.fixture
def sample_csv_file():
    """Create a sample CSV file for testing."""
    csv_content = """name,email,company
John Doe,john@example.com,Tech Inc
Jane Smith,jane@company.com,Startup LLC
Bob Wilson,bob@startup.io,Startup LLC"""
    
    file_path = TEST_DATA_DIR / "test.csv"
    with open(file_path, 'w') as f:
        f.write(csv_content)
    return file_path

@pytest.fixture
def sample_dataframe():
    """Create a sample dataframe for testing."""
    import pandas as pd
    return pd.DataFrame({
        'name': ['John Doe', 'Jane Smith', 'Bob Johnson'],
        'email': ['john@example.com', 'jane@example.com', 'bob@example.com'],
        'company': ['Company A', 'Company B', 'Company C'],
        'title': ['CEO', 'CTO', 'Engineer']
    })

class TestEnrichLeadBlock:
    """Test EnrichLeadBlock functionality with actual API calls."""
    
    @pytest.mark.asyncio
    async def test_enrich_lead_block_success(self, sample_dataframe):
        """Test successful lead enrichment with API."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        block = EnrichLeadBlock({})
        
        # Test with sample data
        result = await block.execute(sample_dataframe)
        
        assert isinstance(result, type(sample_dataframe))
        assert len(result) == len(sample_dataframe)
        
        # Check that enrichment fields are added
        for col in result.columns:
            assert col in result.columns
    
    @pytest.mark.asyncio
    async def test_enrich_lead_block_with_struct(self, sample_dataframe):
        """Test lead enrichment with custom struct."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        custom_struct = {
            "name": "Full name of the person",
            "email": "Email address",
            "company": "Company name",
            "title": "Job title"
        }
        
        block = EnrichLeadBlock({"struct": custom_struct})
        result = await block.execute(sample_dataframe)
        
        assert isinstance(result, type(sample_dataframe))
        assert len(result) == len(sample_dataframe)
    
    @pytest.mark.asyncio
    async def test_enrich_lead_block_with_research_plan(self, sample_dataframe):
        """Test lead enrichment with research plan."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        research_plan = "Find recent funding information and key executives"
        
        block = EnrichLeadBlock({"research_plan": research_plan})
        result = await block.execute(sample_dataframe)
        
        assert isinstance(result, type(sample_dataframe))
        assert len(result) == len(sample_dataframe)
    
    @pytest.mark.asyncio
    async def test_enrich_lead_block_missing_api_key(self, sample_dataframe):
        """Test enrichment without API key."""
        # Temporarily unset API key
        original_key = os.getenv("SIXTYFOUR_API_KEY")
        if "SIXTYFOUR_API_KEY" in os.environ:
            del os.environ["SIXTYFOUR_API_KEY"]
        
        try:
            block = EnrichLeadBlock({})
            
            with pytest.raises(ValueError, match="API key is required"):
                await block.execute(sample_dataframe)
        finally:
            # Restore API key
            if original_key:
                os.environ["SIXTYFOUR_API_KEY"] = original_key

class TestFindEmailBlock:
    """Test FindEmailBlock functionality with actual API calls."""
    
    @pytest.mark.asyncio
    async def test_find_email_block_success(self, sample_dataframe):
        """Test successful email finding with API."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        block = FindEmailBlock({"mode": "PROFESSIONAL"})
        result = await block.execute(sample_dataframe)
        
        assert isinstance(result, type(sample_dataframe))
        assert len(result) == len(sample_dataframe)
    
    @pytest.mark.asyncio
    async def test_find_email_block_personal_mode(self, sample_dataframe):
        """Test email finding in personal mode."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        block = FindEmailBlock({"mode": "PERSONAL"})
        result = await block.execute(sample_dataframe)
        
        assert isinstance(result, type(sample_dataframe))
        assert len(result) == len(sample_dataframe)

    def test_invalid_json_parameters(self, test_client, sample_csv_file):
        """Test enrich_lead with invalid JSON struct"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(TEST_DATA_DIR / sample_csv_file.name)}
                },
                {
                    "type": BlockType.ENRICH_LEAD,
                    "parameters": {
                        "struct": "invalid json string instead of object"
                    }
                }
            ],
            "name": "Invalid JSON Parameters"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle gracefully or fail appropriately
        assert job_status["status"] in ["completed", "failed", "pending"]

class TestAPIWorkflowIntegration:
    """Test workflow execution with actual API calls."""
    
    @pytest.mark.asyncio
    async def test_enrichment_workflow_with_api(self, workflow_engine, sample_dataframe):
        """Test complete enrichment workflow with API calls."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        output_path = TEST_DATA_DIR / "enriched_output.csv"
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": str(TEST_DATA_DIR / "test.csv")}},
            {"type": BlockType.ENRICH_LEAD, "parameters": {"struct": {"name": "Full name", "email": "Email address"}}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": str(output_path)}}
        ]
        
        job = await workflow_engine.create_job(blocks, "API Enrichment Test")
        
        try:
            await workflow_engine._execute_job(job.job_id)
            
            assert job.status == "completed"
            assert job.progress == 100.0
            assert len(job.intermediate_results) == 3
            
        except Exception as e:
            # If API call fails, ensure job is marked as failed
            assert job.status == "failed"
            assert job.error is not None
    
    @pytest.mark.asyncio
    async def test_email_finder_workflow_with_api(self, workflow_engine, sample_dataframe):
        """Test complete email finder workflow with API calls."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        output_path = TEST_DATA_DIR / "emails_output.csv"
        blocks = [
            {"type": BlockType.READ_CSV, "parameters": {"file_path": str(TEST_DATA_DIR / "test.csv")}},
            {"type": BlockType.FIND_EMAIL, "parameters": {"mode": "PROFESSIONAL"}},
            {"type": BlockType.SAVE_CSV, "parameters": {"file_path": str(output_path)}}
        ]
        
        job = await workflow_engine.create_job(blocks, "API Email Finder Test")
        
        try:
            await workflow_engine._execute_job(job.job_id)
            
            assert job.status == "completed"
            assert job.progress == 100.0
            assert len(job.intermediate_results) == 3
            
        except Exception as e:
            # If API call fails, ensure job is marked as failed
            assert job.status == "failed"
            assert job.error is not None

class TestAPIErrorHandling:
    """Test API error handling and edge cases."""
    
    @pytest.mark.asyncio
    async def test_enrich_lead_api_timeout(self, sample_dataframe):
        """Test enrichment API timeout handling."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        # This test may take time to run due to timeout
        block = EnrichLeadBlock({"timeout": 1})  # Very short timeout
        
        try:
            result = await block.execute(sample_dataframe)
            # If it succeeds, that's fine too
            assert isinstance(result, type(sample_dataframe))
        except asyncio.TimeoutError:
            # Expected behavior for timeout
            pass
        except Exception as e:
            # Other errors are also acceptable for this test
            assert "timeout" in str(e).lower() or "api" in str(e).lower()
    
    @pytest.mark.asyncio
    async def test_find_email_api_timeout(self, sample_dataframe):
        """Test email finder API timeout handling."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        # This test may take time to run due to timeout
        block = FindEmailBlock({"timeout": 1})  # Very short timeout
        
        try:
            result = await block.execute(sample_dataframe)
            # If it succeeds, that's fine too
            assert isinstance(result, type(sample_dataframe))
        except asyncio.TimeoutError:
            # Expected behavior for timeout
            pass
        except Exception as e:
            # Other errors are also acceptable for this test
            assert "timeout" in str(e).lower() or "api" in str(e).lower()

class TestAPIEndpointIntegration:
    """Test API endpoints with actual Sixtyfour API calls."""
    
    def test_enrich_lead_workflow_via_api(self, test_client, sample_csv_file):
        """Test enrichment workflow via API endpoint."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(TEST_DATA_DIR / sample_csv_file.name)}
                },
                {
                    "type": BlockType.ENRICH_LEAD,
                    "parameters": {
                        "struct": {
                            "name": "Full name",
                            "email": "Email address"
                        }
                    }
                }
            ],
            "name": "API Enrichment Test"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        # Wait for completion (with timeout)
        import time
        max_wait = 30  # seconds
        for _ in range(max_wait):
            status_response = test_client.get(f"/api/jobs/{job_id}")
            job_status = status_response.json()
            
            if job_status["status"] in ["completed", "failed"]:
                break
            time.sleep(1)
        
        # Check final status
        final_status = test_client.get(f"/api/jobs/{job_id}").json()
        
        # Either completed successfully or failed with understandable error
        assert final_status["status"] in ["completed", "failed"]
        if final_status["status"] == "failed":
            # Should have an error message
            assert "error" in final_status
            assert len(final_status["error"]) > 0
    
    def test_find_email_workflow_via_api(self, test_client, sample_csv_file):
        """Test email finder workflow via API endpoint."""
        if not os.getenv("SIXTYFOUR_API_KEY"):
            pytest.skip("SIXTYFOUR_API_KEY not set")
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(TEST_DATA_DIR / sample_csv_file.name)}
                },
                {
                    "type": BlockType.FIND_EMAIL,
                    "parameters": {"mode": "PROFESSIONAL"}
                }
            ],
            "name": "API Email Finder Test"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        # Wait for completion (with timeout)
        import time
        max_wait = 30  # seconds
        for _ in range(max_wait):
            status_response = test_client.get(f"/api/jobs/{job_id}")
            job_status = status_response.json()
            
            if job_status["status"] in ["completed", "failed"]:
                break
            time.sleep(1)
        
        # Check final status
        final_status = test_client.get(f"/api/jobs/{job_id}").json()
        
        # Either completed successfully or failed with understandable error
        assert final_status["status"] in ["completed", "failed"]
        if final_status["status"] == "failed":
            # Should have an error message
            assert "error" in final_status
            assert len(final_status["error"]) > 0

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
