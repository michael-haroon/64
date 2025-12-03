import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export interface Block {
  type: string
  name: string
  description: string
  parameters: Record<string, any>
}

export interface BlockConfig {
  type: string
  parameters: Record<string, any>
}

export interface WorkflowRequest {
  blocks: BlockConfig[]
  name?: string
}

export interface IntermediateResult {
  block_index: number
  block_type: string
  block_name: string
  row_count: number
  columns: string[]
  sample_data: Record<string, any>[]
}

export interface JobResponse {
  job_id: string
  status: string
  progress: number
  current_block?: string
  current_block_index?: number
  total_blocks?: number
  blocks?: Array<{ type: string; parameters: Record<string, any> }>
  error?: string
  result_path?: string
  intermediate_results?: IntermediateResult[]
  created_at?: string
  started_at?: string
  completed_at?: string
  failed_at?: string
}

export const api = {
  async getBlocks(): Promise<{ blocks: Block[] }> {
    const response = await client.get('/api/blocks')
    return response.data
  },

  async executeWorkflow(request: WorkflowRequest): Promise<JobResponse> {
    const response = await client.post('/api/workflows/execute', request)
    return response.data
  },

  async getJobStatus(jobId: string): Promise<JobResponse> {
    const response = await client.get(`/api/jobs/${jobId}`)
    return response.data
  },

  async listJobs(): Promise<{ jobs: Array<{ job_id: string; name: string; status: string; progress: number; created_at: string }> }> {
    const response = await client.get('/api/jobs')
    return response.data
  },

  getJobResultUrl(jobId: string): string {
    return `${API_BASE_URL}/api/jobs/${jobId}/result`
  },
}

