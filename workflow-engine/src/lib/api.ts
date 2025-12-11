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

export interface JobStepDetail {
  id: string
  step_index: number
  block_type: string
  block_name: string
  parameters?: Record<string, any>
  status: string
  message?: string
  started_at?: string
  completed_at?: string
  row_count?: number
  columns?: string[]
  sample_data?: Record<string, any>[]
  csv_preview?: string
  error?: string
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
  steps?: JobStepDetail[]
  created_at?: string
  started_at?: string
  completed_at?: string
  failed_at?: string
}

export interface JobsListResponse {
  jobs: Array<{ job_id: string; name: string; status: string; progress: number; created_at: string }>
}

class ApiClient {
  private baseUrl: string

  constructor() {
    // Use relative URLs since we're proxying through Next.js API routes
    this.baseUrl = process.env.NODE_ENV === 'production' ? '' : process.env.WORKFLOW_ENGINE_BASE_URL || 'http://localhost:3000'
  }

  private async request<T>(endpoint: string, options?: RequestInit): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`
    const response = await fetch(url, {
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      ...options,
    })

    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(`API Error: ${response.status} - ${errorText}`)
    }

    return response.json()
  }

  async getBlocks(): Promise<{ blocks: Block[] }> {
    return this.request('/api/blocks', {
      headers: {
        'Cache-Control': 'no-cache, no-store, must-revalidate',
        'Pragma': 'no-cache',
        'Expires': '0'
      }
    })
  }

  async executeWorkflow(request: WorkflowRequest): Promise<JobResponse> {
    return this.request('/api/workflows/execute', {
      method: 'POST',
      body: JSON.stringify(request),
    })
  }

  async getJobStatus(jobId: string): Promise<JobResponse> {
    return this.request(`/api/jobs/${jobId}`)
  }

  async listJobs(): Promise<JobsListResponse> {
    return this.request('/api/jobs')
  }

  getJobResultUrl(jobId: string): string {
    return `${this.baseUrl}/api/jobs/${jobId}/result`
  }

  async downloadJobResult(jobId: string): Promise<Blob> {
    const url = `${this.baseUrl}/api/jobs/${jobId}/result`
    const response = await fetch(url)
    
    if (!response.ok) {
      const errorText = await response.text()
      throw new Error(`API Error: ${response.status} - ${errorText}`)
    }

    return response.blob()
  }

  async cancelJob(jobId: string): Promise<{ message: string; job_id: string }> {
    return this.request(`/api/jobs/${jobId}`, {
      method: 'DELETE',
    })
  }
}

export const api = new ApiClient()
