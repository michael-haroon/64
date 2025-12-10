import os
import pytest
from fastapi.testclient import TestClient
from app.main import app, engine
from app.workflow_engine import WorkflowJob
from typing import Generator
from app.blocks import BlockType


@pytest.fixture(autouse=True, scope="session")
def set_test_env():
    os.environ["APP_ENV"] = "test"


@pytest.fixture(scope="module")
def test_client() -> Generator:
    """Create a test client for the FastAPI app."""
    with TestClient(app) as client:
        yield client

@pytest.fixture
def sample_simple_workflow() -> dict:
    """Sample workflow data for testing."""
    return {
        "name": "Test Workflow",
        "blocks": [
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.FILTER,
                "parameters": {
                    "condition": "df['Company/Organization'].str.startswith('A', na=False)"
                }
            }
        ]
    }

@pytest.fixture
def sample_job() -> WorkflowJob:
    """Create a sample job for testing."""
    return WorkflowJob(
        name="Test Workflow",
        blocks=[
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.FILTER,
                "parameters": {
                    "condition": "df['Name'].str.contains('CEO', na=False)"
                }
            }
        ]
    )

@pytest.fixture
def sample_enrichment_workflow() -> dict:
    """Sample enrichment workflow for testing."""
    return {
        "name": "Lead Enrichment Workflow",
        "blocks": [
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.ENRICH_LEAD,
                "parameters": {
                    "struct": {
                        "email": "The individual's email address",
                        "phone": "The individual's phone number",
                        "linkedin": "LinkedIn profile URL"
                    }
                }
            },
            {
                "type": BlockType.SAVE_CSV,
                "parameters": {
                    "file_path": "output/enriched_leads.csv"
                }
            }
        ]
    }

@pytest.fixture
def sample_email_finder_workflow() -> dict:
    """Sample email finder workflow for testing."""
    return {
        "name": "Email Finder Workflow",
        "blocks": [
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.FILTER,
                "parameters": {
                    "condition": "df['Profession'].str.contains('CEO', na=False)"
                }
            },
            {
                "type": BlockType.FIND_EMAIL,
                "parameters": {
                    "mode": "PROFESSIONAL"
                }
            },
            {
                "type": BlockType.SAVE_CSV,
                "parameters": {
                    "file_path": "output/ceo_emails.csv"
                }
            }
        ]
    }

@pytest.fixture
def sample_complex_workflow() -> dict:
    """Sample complex workflow with multiple steps for testing. Run this test RARELY!"""
    return {
        "name": "Complex Lead Processing Workflow",
        "blocks": [
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.FILTER,
                "parameters": {
                    "condition": "df['Company/Organization'].isin(['Apple', 'Microsoft', 'Google', 'Amazon'])"
                }
            },
            {
                "type": BlockType.ENRICH_LEAD,
                "parameters": {
                    "struct": {
                        "email": "Work email address",
                        "phone": "Direct phone number",
                        "linkedin": "LinkedIn profile URL",
                        "industry": "Industry sector"
                    },
                    "research_plan": "Find current contact information and professional details for tech company executives"
                }
            },
            {
                "type": BlockType.FILTER,
                "parameters": {
                    "condition": "~df['industry'].str.contains('tech', case=False, na=False)"
                }
            },
            {
                "type": BlockType.FIND_EMAIL,
                "parameters": {
                    "mode": "PROFESSIONAL"
                }
            },
            {
                "type": BlockType.SAVE_CSV,
                "parameters": {
                    "file_path": "test_data/tech_executives_enriched.csv"
                }
            }
        ]
    }

@pytest.fixture
def sample_enrichment_job() -> WorkflowJob:
    """Create a sample enrichment job for testing."""
    return WorkflowJob(
        name="Lead Enrichment Job",
        blocks=[
            {
                "type": BlockType.READ_CSV,
                "parameters": {
                    "file_path": "/app/data/test_data/test.csv"
                }
            },
            {
                "type": BlockType.ENRICH_LEAD,
                "parameters": {
                    "struct": {
                        "email": "The individual's email address",
                        "phone": "The individual's phone number"
                    }
                }
            }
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
