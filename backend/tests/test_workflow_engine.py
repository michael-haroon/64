import pytest
import time
from app.workflow_engine import WorkflowEngine, WorkflowJob

class MockBlock:
    """Mock block for testing."""
    def __init__(self, block_type):
        self.type = block_type
        self.processed = False
    
    def process(self, data=None):
        """Mock process method that returns sample data."""
        self.processed = True
        if self.type == "data_loader":
            return [{"id": 1, "value": 15}, {"id": 2, "value": 5}]
        elif self.type == "filter":
            return [item for item in data if item["value"] > 10]
        return data or []

def test_workflow_job_initialization():
    #TODO
    return


def test_workflow_engine_get_nonexistent_job():
    """Test getting a job that doesn't exist."""
    engine = WorkflowEngine()
    
    with pytest.raises(KeyError):
        engine.get_job("nonexistent_id")


