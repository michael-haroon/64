import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';
import { api } from '../client';
import axios from 'axios';

// Mock axios
vi.mock('axios');
const mockedAxios = axios as jest.Mocked<typeof axios>;

describe('API Client', () => {
  const mockBlocks = [
    {
      type: 'data_loader',
      name: 'Data Loader',
      description: 'Load data from a source',
      parameters: {
        source_type: { type: 'string', enum: ['csv', 'json', 'api'] },
        file_path: { type: 'string' }
      }
    }
  ];

  const mockJobResponse = {
    job_id: '123',
    status: 'pending',
    progress: 0,
    blocks: [],
    created_at: '2023-01-01T00:00:00Z'
  };

  beforeEach(() => {
    // Clear all mocks before each test
    vi.clearAllMocks();
  });

  // TODO
  
  // Example
  describe('getJobResultUrl', () => {
    it('should return the correct URL for job result', () => {
      const jobId = '123';
      const expectedUrl = `${process.env.VITE_API_URL || 'http://localhost:8000'}/api/jobs/${jobId}/result`;
      
      const result = api.getJobResultUrl(jobId);
      
      expect(result).toBe(expectedUrl);
    });
  });
});
