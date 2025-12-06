import { NextRequest, NextResponse } from 'next/server';
import { JobResponse } from '@/lib/types';
import { workflowEngine } from '@/lib/workflow-engine';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ job_id: string }> }
) {
  try {
    const { job_id } = await params;
    const job = workflowEngine.getJob(job_id);

    if (!job) {
      return NextResponse.json(
        { error: 'Job not found' },
        { status: 404 }
      );
    }

    const response: JobResponse = {
      job_id: job.job_id,
      status: job.status,
      progress: job.progress,
      current_block: job.current_block,
      current_block_index: job.current_block_index,
      total_blocks: job.blocks ? job.blocks.length : undefined,
      blocks: job.blocks,
      error: job.error,
      result_path: job.result_path,
      intermediate_results: job.intermediate_results,
      created_at: job.created_at.toISOString(),
      started_at: job.started_at?.toISOString(),
      completed_at: job.completed_at?.toISOString(),
      failed_at: job.failed_at?.toISOString()
    };

    return NextResponse.json(response);
  } catch (error) {
    console.error('Error getting job status:', error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : 'Unknown error' },
      { status: 500 }
    );
  }
}
