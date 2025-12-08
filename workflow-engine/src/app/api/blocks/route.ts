import { NextRequest, NextResponse } from 'next/server';

export async function GET() {
  try {
    // Proxy to the FastAPI backend
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/api/blocks`, {
      headers: {
        'Cache-Control': 'no-cache, no-store, must-revalidate',
        'Pragma': 'no-cache',
        'Expires': '0'
      }
    });

    if (!response.ok) {
      throw new Error(`Backend error: ${response.status}`);
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch (error) {
    console.error('Failed to fetch blocks from backend:', error);
    return NextResponse.json(
      { error: 'Failed to fetch blocks from backend' },
      { status: 500 }
    );
  }
}
