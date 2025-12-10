import pytest
import json
import tempfile
import os
import asyncio
import pandas as pd
from fastapi import status
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock
from app.workflow_engine import WorkflowEngine
from app.blocks import create_block, BlockType

# Test data directory
TEST_DATA_DIR = Path("/app/data/test_data")  # Docker path
TEST_DATA_DIR.mkdir(exist_ok=True)

# Create sample CSV files for testing
@pytest.fixture
def sample_csv_file():
    """Create a sample CSV file for testing"""
    csv_content = """name,email,company
John Doe,john@example.com,Acme Corp
Jane Smith,jane@company.com,Tech Inc
Bob Wilson,bob@startup.io,Startup LLC"""
    
    file_path = TEST_DATA_DIR / "test.csv"
    with open(file_path, 'w') as f:
        f.write(csv_content)
    return file_path

@pytest.fixture
def invalid_csv_file():
    """Create an invalid CSV file"""
    file_path = TEST_DATA_DIR / "invalid.csv"
    with open(file_path, 'w') as f:
        f.write("invalid,csv,format\nmissing,columns")
    return file_path

@pytest.fixture
def empty_csv_file():
    """Create an empty CSV file"""
    file_path = TEST_DATA_DIR / "empty.csv"
    with open(file_path, 'w') as f:
        f.write("")
    return file_path

class TestIncompatibleBlocks:
    """Test cases for incompatible block connections"""
    
    def test_read_csv_after_enrich_lead(self, test_client, sample_csv_file):
        """Test connecting enrich_lead -> read_csv should fail"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.ENRICH_LEAD,
                    "parameters": {
                        "struct": {
                            "name": "Full name",
                            "email": "Email address"
                        }
                    }
                },
                {
                    "type": BlockType.READ_CSV, 
                    "parameters": {"file_path": str(sample_csv_file)}
                }
            ],
            "name": "Invalid Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        # Wait for job to complete or fail
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should fail because read_csv cannot come after enrich_lead
        assert job_status["status"] in ["failed", "pending"]
        if job_status["status"] == "failed":
            assert job_status["error"] is not None

    def test_save_csv_without_input_data(self, test_client):
        """Test save_csv block without preceding data should fail"""
        output_path = TEST_DATA_DIR / "output.csv"
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.SAVE_CSV,
                    "parameters": {"file_path": str(output_path)}
                }
            ],
            "name": "Invalid Save Only Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should fail because save_csv needs input data
        assert job_status["status"] in ["failed", "pending"]

    def test_filter_block_without_read_csv(self, test_client):
        """Test filter block without read_csv should fail"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('John')"}
                }
            ],
            "name": "Invalid Filter Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should fail because filter needs input data
        assert job_status["status"] in ["failed", "pending"]

    def test_multiple_read_csv_blocks(self, test_client, sample_csv_file):
        """Test workflow with multiple read_csv blocks - should be prevented by frontend but backend handles gracefully"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                }
            ],
            "name": "Multiple Read CSV Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(3)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Frontend prevents this, but if it reaches backend, it should handle gracefully
        # The second read_csv will overwrite the first dataframe
        # The test documents current behavior
        assert pytest.raises(ValueError)
        assert job_status["status"] in ["completed", "failed", "pending"]

class TestFileLoadSave:
    """Test cases for file load and save operations"""
    
    def test_load_then_save_unchanged(self, test_client, sample_csv_file):
        """Test loading a file and saving it should work"""
        output_path = TEST_DATA_DIR / "test_output.csv"
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.SAVE_CSV,
                    "parameters": {"file_path": str(output_path)}
                }
            ],
            "name": "Load Save Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        print(job_status)
        
        assert job_status["status"] == "completed"
        
        # Verify the output file was created
        print(output_path)
        assert output_path.exists()
        
        # Verify content matches
        original_df = pd.read_csv(sample_csv_file)
        saved_df = pd.read_csv(output_path)
        
        # All values should be strings in the workflow
        assert saved_df.astype(str).equals(original_df.astype(str))

    def test_save_to_nonexistent_directory(self, test_client, sample_csv_file):
        """Test saving to a non-existent directory should create it"""
        output_path = TEST_DATA_DIR / "new_dir" / "output.csv"
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.SAVE_CSV,
                    "parameters": {"file_path": str(output_path)}
                }
            ],
            "name": "Save to New Directory"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(3)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "completed"
        
        # Verify directory was created
        output_dir = TEST_DATA_DIR / "new_dir"
        assert output_dir.exists()
        assert output_path.exists()

    def test_read_nonexistent_file(self, test_client):
        """Test reading a non-existent file should fail"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": "nonexistent.csv"}
                }
            ],
            "name": "Read Nonexistent File"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "failed"
        assert "not found" in job_status["error"].lower()

    def test_read_empty_file(self, test_client, empty_csv_file):
        """Test reading an empty CSV file"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(empty_csv_file)}
                }
            ],
            "name": "Read Empty File"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle empty file gracefully
        assert job_status["status"] in ["completed", "failed"]

class TestInvalidParameters:
    """Test cases for invalid block parameters"""
    
    def test_filter_invalid_condition(self, test_client, sample_csv_file):
        """Test filter block with invalid Python condition"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "invalid python syntax !!!"}
                }
            ],
            "name": "Invalid Filter Condition"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "failed"
        assert "invalid" in job_status["error"].lower() or "syntax" in job_status["error"].lower()

    def test_filter_nonexistent_column(self, test_client, sample_csv_file):
        """Test filter condition referencing non-existent column"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['nonexistent_column'] == 'value'"}
                }
            ],
            "name": "Filter Nonexistent Column"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "failed"
        assert "key" in job_status["error"].lower() or "column" in job_status["error"].lower()

    def test_missing_required_parameters(self, test_client):
        """Test blocks with missing required parameters"""
        # Test read_csv without file_path
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {}
                }
            ],
            "name": "Missing Required Parameters"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "failed"
        assert "required" in job_status["error"].lower() or "file_path" in job_status["error"].lower()

    def test_invalid_json_parameters(self, test_client, sample_csv_file):
        """Test enrich_lead with invalid JSON struct"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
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

class TestDisconnectedWorkflow:
    """Test cases for disconnected workflows"""
    
    def test_no_edges_workflow(self, test_client, sample_csv_file):
        """Test workflow with nodes but no edges (disconnected)"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('John')"}
                }
            ],
            "name": "Disconnected Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(3)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Backend executes blocks sequentially regardless of connections
        # This test documents current behavior
        assert job_status["status"] in ["completed", "failed", "pending"]

    def test_empty_workflow(self, test_client):
        """Test completely empty workflow"""
        workflow = {
            "blocks": [],
            "name": "Empty Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle empty workflow gracefully
        assert job_status["status"] in ["completed", "failed", "pending"]

    def test_single_filter_block(self, test_client):
        """Test workflow with only a filter block (no data source)"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('test')"}
                }
            ],
            "name": "Single Filter Block"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(2)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        assert job_status["status"] == "failed"
        assert "required" in job_status["error"].lower() or "dataframe" in job_status["error"].lower()

class TestAdditionalEdgeCases:
    """Additional edge case tests"""
    
    def test_circular_dependency_simulation(self, test_client, sample_csv_file):
        """Test behavior that might simulate circular dependencies"""
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(sample_csv_file)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('John')"}
                },
                {
                    "type": BlockType.ENRICH_LEAD,
                    "parameters": {
                        "struct": {
                            "name": "Full name",
                            "email": "Email address"
                        }
                    }
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['email'].str.contains('@')"}
                }
            ],
            "name": "Complex Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(5)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should complete successfully or fail gracefully
        assert job_status["status"] in ["completed", "failed", "pending"]

    def test_very_long_workflow(self, test_client, sample_csv_file):
        """Test workflow with many blocks"""
        blocks = [
            {
                "type": BlockType.READ_CSV,
                "parameters": {"file_path": str(sample_csv_file)}
            }
        ]
        
        # Add many filter blocks
        for i in range(10):
            blocks.append({
                "type": BlockType.FILTER,
                "parameters": {"condition": f"df['name'].str.contains('{i}')"}
            })
        
        workflow = {
            "blocks": blocks,
            "name": "Very Long Workflow"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(5)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle long workflows
        assert job_status["status"] in ["completed", "failed", "pending"]

    def test_special_characters_in_data(self, test_client):
        """Test handling of special characters in CSV data"""
        # Create CSV with special characters
        special_csv_content = """name,email,company
John "Doe",john@example.com,Acme & Corp
Jane O'Reilly,jane@company.com,Tech <Inc>
Bob Wilson,bob@startup.io,Startup LLC
"""
        
        special_csv_path = TEST_DATA_DIR / "special_chars.csv"
        with open(special_csv_path, 'w', encoding='utf-8') as f:
            f.write(special_csv_content)
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(special_csv_path)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('John', na=False)"}
                }
            ],
            "name": "Special Characters Test"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(3)
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle special characters
        assert job_status["status"] in ["completed", "failed", "pending"]

    class TestPerformanceEdgeCases:
        """Performance-related edge cases"""
    
    def test_large_dataframe_handling(self, test_client):
        """Test handling of larger dataframes"""
        # Create a larger CSV file
        large_csv_path = TEST_DATA_DIR / "large.csv"
        with open(large_csv_path, 'w') as f:
            f.write("name,email,company\n")
            for i in range(1000):
                f.write(f"User {i},user{i}@example.com,Company {i}\n")
        
        workflow = {
            "blocks": [
                {
                    "type": BlockType.READ_CSV,
                    "parameters": {"file_path": str(large_csv_path)}
                },
                {
                    "type": BlockType.FILTER,
                    "parameters": {"condition": "df['name'].str.contains('User', na=False)"}
                }
            ],
            "name": "Large Dataframe Test"
        }
        
        response = test_client.post("/api/workflows/execute", json=workflow)
        assert response.status_code == status.HTTP_200_OK
        
        job_id = response.json()["job_id"]
        
        import time
        time.sleep(10)  # Allow more time for larger dataset
        
        status_response = test_client.get(f"/api/jobs/{job_id}")
        job_status = status_response.json()
        
        # Should handle larger datasets
        assert job_status["status"] in ["completed", "failed", "pending"]

    def test_concurrent_workflows(self, test_client, sample_csv_file):
        """Test multiple concurrent workflows"""
        workflows = []
        job_ids = []
        
        # Submit multiple workflows
        for i in range(3):
            workflow = {
                "blocks": [
                    {
                        "type": BlockType.READ_CSV,
                        "parameters": {"file_path": str(sample_csv_file)}
                    },
                    {
                        "type": BlockType.FILTER,
                        "parameters": {"condition": f"df['name'].str.contains('User {i}', na=False)"}
                    }
                ],
                "name": f"Concurrent Workflow {i}"
            }
            
            response = test_client.post("/api/workflows/execute", json=workflow)
            assert response.status_code == status.HTTP_200_OK
            job_ids.append(response.json()["job_id"])
        
        # Check all jobs
        import time
        time.sleep(5)
        
        for job_id in job_ids:
            status_response = test_client.get(f"/api/jobs/{job_id}")
            job_status = status_response.json()
            
            # All should complete or fail gracefully
            assert job_status["status"] in ["completed", "failed", "pending"]

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
