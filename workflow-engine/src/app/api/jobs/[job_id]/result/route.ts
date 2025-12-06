import { NextRequest, NextResponse } from 'next/server';
import { workflowEngine } from '@/lib/workflow-engine';
import fs from 'fs/promises';
import path from 'path';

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

    if (!job.result_path) {
      return NextResponse.json(
        { error: 'Result file not found' },
        { status: 404 }
      );
    }

    try {
      await fs.access(job.result_path);
    } catch {
      return NextResponse.json(
        { error: 'Result file not found on disk' },
        { status: 404 }
      );
    }

    // Read the file and return it
    const fileContent = await fs.readFile(job.result_path);
    const filename = path.basename(job.result_path);

    return new NextResponse(fileContent, {
      headers: {
        'Content-Type': 'text/csv',
        'Content-Disposition': `attachment; filename="${filename}"`,
      },
    });
  } catch (error) {
    console.error('Error downloading result:', error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : 'Unknown error' },
      { status: 500 }
    );
  }
}
