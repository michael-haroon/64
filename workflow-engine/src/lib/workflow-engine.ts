import { v4 as uuidv4 } from 'uuid';
import { BlockConfig, JobResponse, IntermediateResult } from './types';
import { createBlock } from './blocks';

export class WorkflowJob {
  job_id: string;
  name: string;
  blocks: BlockConfig[];
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  current_block?: string;
  current_block_index?: number;
  error?: string;
  result_path?: string;
  created_at: Date;
  started_at?: Date;
  completed_at?: Date;
  failed_at?: Date;
  df?: any; // DataFrame equivalent
  intermediate_results: IntermediateResult[];

  constructor(blocks: BlockConfig[], name: string = "Untitled Workflow") {
    this.job_id = uuidv4();
    this.name = name;
    this.blocks = blocks;
    this.status = 'pending';
    this.progress = 0.0;
    this.current_block = undefined;
    this.current_block_index = undefined;
    this.error = undefined;
    this.result_path = undefined;
    this.created_at = new Date();
    this.started_at = undefined;
    this.completed_at = undefined;
    this.failed_at = undefined;
    this.df = undefined;
    this.intermediate_results = [];
  }
}

export class WorkflowEngine {
  private jobs: Map<string, WorkflowJob> = new Map();

  async createJob(blocks: BlockConfig[], name: string = "Untitled Workflow"): Promise<WorkflowJob> {
    const job = new WorkflowJob(blocks, name);
    this.jobs.set(job.job_id, job);
    return job;
  }

  getJob(jobId: string): WorkflowJob | undefined {
    return this.jobs.get(jobId);
  }

  listJobs(): WorkflowJob[] {
    return Array.from(this.jobs.values());
  }

  async executeJob(jobId: string): Promise<void> {
    const job = this.jobs.get(jobId);
    if (!job) return;

    try {
      job.status = 'running';
      job.started_at = new Date();
      job.progress = 0.0;
      job.error = undefined;

      let df: any = null;
      const totalBlocks = job.blocks.length;

      for (let idx = 0; idx < job.blocks.length; idx++) {
        const blockConfig = job.blocks[idx];
        const blockType = blockConfig.type || 'unknown';
        job.current_block = blockType;
        job.current_block_index = idx;
        job.progress = (idx / totalBlocks) * 100;

        // Create and execute block
        const block = createBlock(blockConfig);
        df = await block.execute(df);
        job.df = df;

        // Store intermediate result
        const sampleData = [];
        if (df && df.length > 0) {
          // Get sample data (first 10 rows)
          const sampleRows = df.slice(0, 10);
          for (const row of sampleRows) {
            const cleanRow: Record<string, any> = {};
            for (const [key, value] of Object.entries(row)) {
              // Handle NaN/Infinity values
              if (typeof value === 'number' && (isNaN(value) || !isFinite(value))) {
                cleanRow[key] = null;
              } else if (value === null || value === undefined) {
                cleanRow[key] = null;
              } else {
                cleanRow[key] = value;
              }
            }
            sampleData.push(cleanRow);
          }
        }

        const intermediateResult: IntermediateResult = {
          block_index: idx,
          block_type: blockType,
          block_name: blockConfig.type || 'unknown',
          row_count: df ? df.length : 0,
          columns: df && df.length > 0 ? Object.keys(df[0]) : [],
          sample_data: sampleData
        };
        job.intermediate_results.push(intermediateResult);

        // Update progress
        job.progress = ((idx + 1) / totalBlocks) * 100;
      }

      // If the last block was Save CSV, get the result path
      if (job.blocks.length > 0 && job.blocks[job.blocks.length - 1].type === 'save_csv') {
        job.result_path = job.blocks[job.blocks.length - 1].parameters?.file_path;
      }

      job.status = 'completed';
      job.progress = 100.0;
      job.completed_at = new Date();
      job.current_block = undefined;
      job.current_block_index = undefined;

    } catch (error) {
      job.status = 'failed';
      job.error = error instanceof Error ? error.message : String(error);
      job.failed_at = new Date();
      job.current_block = undefined;
      job.current_block_index = undefined;
    }
  }
}

// Singleton instance
export const workflowEngine = new WorkflowEngine();
