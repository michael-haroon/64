export interface WorkflowRequest {
  blocks: BlockConfig[];
  name?: string;
}

export interface BlockConfig {
  type: string;
  parameters: Record<string, any>;
}

export interface IntermediateResult {
  block_index: number;
  block_type: string;
  block_name: string;
  row_count: number;
  columns: string[];
  sample_data: Record<string, any>[];
}

export interface JobStepDetail {
  id: string;
  step_index: number;
  block_type: string;
  block_name: string;
  parameters?: Record<string, any>;
  status: string;
  message?: string;
  started_at?: string;
  completed_at?: string;
  row_count?: number;
  columns?: string[];
  sample_data?: Record<string, any>[];
  csv_preview?: string;
  error?: string;
}

export interface JobResponse {
  job_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  current_block?: string;
  current_block_index?: number;
  total_blocks?: number;
  blocks?: BlockConfig[];
  error?: string;
  result_path?: string;
  intermediate_results?: IntermediateResult[];
  steps?: JobStepDetail[];
  created_at?: string;
  started_at?: string;
  completed_at?: string;
  failed_at?: string;
}

export interface BlockInfo {
  type: string;
  name: string;
  description: string;
  parameters: Record<string, {
    type: string;
    required: boolean;
    description: string;
  }>;
}

export interface BlocksResponse {
  blocks: BlockInfo[];
}

export interface JobsListResponse {
  jobs: {
    job_id: string;
    name: string;
    status: string;
    progress: number;
    created_at?: string;
  }[];
}

export type BlockType = 'read_csv' | 'enrich_lead' | 'enrich_company' | 'find_email' | 'filter' | 'save_csv';
