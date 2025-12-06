import { NextRequest, NextResponse } from 'next/server';
import { JobsListResponse } from '@/lib/types';
import { workflowEngine } from '@/lib/workflow-engine';

export async function GET() {
  try {
    const jobs = workflowEngine.listJobs();

    const response: JobsListResponse = {
      jobs: jobs.map(job => ({
        job_id: job.job_id,
        name: job.name,
        status: job.status,
        progress: job.progress,
        created_at: job.created_at.toISOString()
      }))
    };

    return NextResponse.json(response);
  } catch (error) {
    console.error('Error listing jobs:', error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : 'Unknown error' },
      { status: 500 }
    );
  }
}
