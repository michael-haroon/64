import { NextResponse } from 'next/server';

export async function GET() {
  return NextResponse.json({
    message: 'Sixtyfour Workflow Engine API'
  });
}
