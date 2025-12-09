import pytest
import json
from fastapi import status
from pathlib import Path

# Test data directory
TEST_DATA_DIR = Path("/app/data/test_data")  # Docker path

# Create test data directory if it doesn't exist
TEST_DATA_DIR.mkdir(exist_ok=True)

def test_get_blocks(test_client):
    """Test getting available blocks."""
    response = test_client.get("/api/blocks")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "blocks" in data
    assert isinstance(data["blocks"], list)
    if len(data["blocks"]) > 0:
        block = data["blocks"][0]
        assert "type" in block
        assert "name" in block
        assert "description" in block
        assert "parameters" in block

def test_execute_workflow(test_client, sample_simple_workflow):
    """Test workflow execution."""
    response = test_client.post("/api/workflows/execute", json=sample_simple_workflow)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "job_id" in data
    assert "status" in data
    assert data["status"] in ["pending", "running"]
    assert "progress" in data
    assert isinstance(data["progress"], float)

def test_get_job_status(test_client, sample_simple_workflow):
    """Test getting job status."""
    # First create a job
    create_response = test_client.post("/api/workflows/execute", json=sample_simple_workflow)
    job_id = create_response.json()["job_id"]
    
    # Then get its status
    response = test_client.get(f"/api/jobs/{job_id}")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["job_id"] == job_id
    assert "status" in data
    assert "progress" in data

def test_list_jobs(test_client, sample_simple_workflow):
    """Test listing all jobs."""
    # Create a job
    create_response = test_client.post("/api/workflows/execute", json=sample_simple_workflow)
    job_id = create_response.json()["job_id"]
    
    # List jobs
    response = test_client.get("/api/jobs")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "jobs" in data
    assert isinstance(data["jobs"], list)
    assert any(job["job_id"] == job_id for job in data["jobs"])


# Add more test cases for error conditions, edge cases, etc.