import os
import pytest
from fastapi.testclient import TestClient
from app.main import app, engine
from app.workflow_engine import WorkflowJob
from typing import Generator

@pytest.fixture(scope="module")
def test_client() -> Generator:
    """Create a test client for the FastAPI app."""
    with TestClient(app) as client:
        yield client

@pytest.fixture
def sample_workflow() -> dict:
    """Sample workflow data for testing."""
    return {
        "name": "Test Workflow",
        "blocks": [
            {
                "type": "data_loader",
                "parameters": {
                    "source_type": "csv",
                    "file_path": "tests/test_data/sample.csv"
                }
            },
            {
                "type": "filter",
                "parameters": {
                    "column": "value",
                    "operator": "greater_than",
                    "value": 10
                }
            }
        ]
    }

@pytest.fixture
def sample_job() -> WorkflowJob:
    """Create a sample job for testing."""
    return WorkflowJob(
        workflow_name="Test Workflow",
        blocks=[
            {"type": "data_loader", "parameters": {"source_type": "csv"}},
            {"type": "filter", "parameters": {"column": "value", "operator": "gt", "value": 10}}
        ]
    )

@pytest.fixture(autouse=True)
def cleanup_jobs():
    """Clean up jobs before and after each test."""
    # Clear any existing jobs before test
    engine.jobs.clear()
    yield
    # Clean up after test if needed
    engine.jobs.clear()
