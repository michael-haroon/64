#!/usr/bin/env python3
"""
Simple test script to verify rate limiting is working
"""
import asyncio
import os
import aiohttp
import time
from typing import List

async def test_rate_limit_endpoint(session: aiohttp.ClientSession, url: str, request_count: int = 10) -> List[int]:
    """Test rate limiting on a specific endpoint"""
    status_codes = []
    
    for i in range(request_count):
        try:
            async with session.get(url) as response:
                status_codes.append(response.status)
                print(f"Request {i+1}: Status {response.status}")
                
                if response.status == 429:
                    # Rate limit hit, break the test
                    print("Rate limit hit!")
                    break
                    
        except Exception as e:
            print(f"Request {i+1}: Error - {e}")
            status_codes.append(500)
            
        # Small delay between requests
        await asyncio.sleep(0.1)
    
    return status_codes

async def main():
    """Main test function"""
    base_url = os.getenv("BACKEND_URL", "http://localhost:8000")
    
    print("Testing rate limiting implementation...")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Test blocks endpoint (60/minute limit)
        print("\n1. Testing /api/blocks endpoint (60/minute limit):")
        await test_rate_limit_endpoint(session, f"{base_url}/api/blocks", 70)
        
        # Test workflow execution endpoint (5/minute limit)
        print("\n2. Testing /api/workflows/execute endpoint (5/minute limit):")
        test_workflow = {
            "blocks": [
                {"type": "read_csv", "parameters": {"file_path": "test.csv"}},
                {"type": "save_csv", "parameters": {"file_path": "output.csv"}}
            ],
            "name": "Rate Limit Test"
        }
        
        for i in range(7):
            try:
                async with session.post(
                    f"{base_url}/api/workflows/execute",
                    json=test_workflow
                ) as response:
                    print(f"Workflow request {i+1}: Status {response.status}")
                    if response.status == 429:
                        print("Rate limit hit for workflow execution!")
                        break
            except Exception as e:
                print(f"Workflow request {i+1}: Error - {e}")
            
            await asyncio.sleep(0.5)
        
        # Test job monitoring endpoint (200/minute limit)
        print("\n3. Testing /api/jobs endpoint (200/minute limit):")
        await test_rate_limit_endpoint(session, f"{base_url}/api/jobs", 210)

if __name__ == "__main__":
    print("Rate Limiting Test Script")
    print(f"Make sure the backend is running on {os.getenv('BACKEND_URL', 'http://localhost:8000')}")
    print("Press Ctrl+C to exit\n")
    
    try:
        asyncio.run(main())
        print("\nRate limiting tests completed!")
    except KeyboardInterrupt:
        print("\nTests interrupted by user")
    except Exception as e:
        print(f"\nTest failed: {e}")
