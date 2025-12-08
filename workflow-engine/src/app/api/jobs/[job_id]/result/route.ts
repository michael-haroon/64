import { NextRequest, NextResponse } from 'next/server';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ job_id: string }> }
) {
  try {
    const { job_id } = await params;
    
    // Proxy to the FastAPI backend
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/jobs/${job_id}/result`);

    if (!response.ok) {
      if (response.status === 404) {
        return NextResponse.json(
          { error: 'Result file not found' },
          { status: 404 }
        );
      }
      const errorData = await response.text();
      throw new Error(`Backend error: ${response.status} - ${errorData}`);
    }

    // Get the file content from the backend response
    const fileContent = await response.arrayBuffer();
    const filename = response.headers.get('content-disposition')?.split('filename=')[1]?.replace(/"/g, '') || 'result.csv';

    return new NextResponse(fileContent, {
      headers: {
        'Content-Type': response.headers.get('content-type') || 'text/csv',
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
