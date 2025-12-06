import { NextRequest, NextResponse } from 'next/server';
import { WorkflowRequest, JobResponse } from '@/lib/types';
import { workflowEngine } from '@/lib/workflow-engine';

export async function POST(request: NextRequest) {
  try {
    const body: WorkflowRequest = await request.json();
    const { blocks, name } = body;

    if (!blocks || !Array.isArray(blocks)) {
      return NextResponse.json(
        { error: 'blocks array is required' },
        { status: 400 }
      );
    }

    // Create job
    const job = await workflowEngine.createJob(blocks, name);

    // Start execution in background
    // In Next.js, we don't have background tasks like FastAPI,
    // so we'll execute it asynchronously but still wait for completion
    // For true background processing, you might want to use a queue system
    workflowEngine.executeJob(job.job_id).catch(console.error);

    const response: JobResponse = {
      job_id: job.job_id,
      status: job.status,
      progress: job.progress,
      current_block: job.current_block,
      current_block_index: job.current_block_index,
      total_blocks: job.blocks ? job.blocks.length : undefined,
      blocks: job.blocks,
      intermediate_results: undefined,
      created_at: job.created_at.toISOString(),
      started_at: job.started_at?.toISOString(),
      completed_at: job.completed_at?.toISOString(),
      failed_at: job.failed_at?.toISOString()
    };

    return NextResponse.json(response);
  } catch (error) {
    console.error('Error executing workflow:', error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : 'Unknown error' },
      { status: 400 }
    );
  }
}
