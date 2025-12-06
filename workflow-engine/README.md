# Sixtyfour Workflow Engine

A Next.js application for building and executing data workflows with modular blocks. This app migrated from a React-Vite frontend and FastAPI backend to a unified Next.js application.

## Features

- **Workflow Builder**: Visual workflow builder using ReactFlow
- **Job Monitor**: Real-time monitoring of workflow executions
- **Modular Blocks**: 
  - Read CSV files
  - Enrich lead data using Sixtyfour API
  - Find email addresses
  - Filter data
  - Save results to CSV

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm, yarn, pnpm, or bun

### Environment Setup

Create a `.env.local` file in the root directory:

```env
SIXTYFOUR_API_KEY=your_api_key_here
SIXTYFOUR_API_BASE_URL=https://api.sixtyfour.ai
```

### Installation

```bash
npm install
# or
yarn install
# or
pnpm install
# or
bun install
```

### Running the Development Server

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the application.

## Architecture

This Next.js app follows the App Router pattern with:

- **Server Components**: API routes in `src/app/api/`
- **Client Components**: UI components in `src/components/`
- **Shared Logic**: Utilities and types in `src/lib/`

### Key Directories

- `src/app/api/` - Next.js API routes (migrated from FastAPI)
- `src/components/` - React components (migrated from Vite app)
- `src/lib/` - Shared utilities, types, and business logic
- `src/app/` - Next.js pages and layouts

## API Endpoints

- `GET /api/blocks` - Get available block types
- `POST /api/workflows/execute` - Execute a workflow
- `GET /api/jobs` - List all jobs
- `GET /api/jobs/[job_id]` - Get job status
- `GET /api/jobs/[job_id]/result` - Download job result

## Migration Notes

### From FastAPI to Next.js API Routes

- Python classes converted to TypeScript
- Async/await patterns maintained
- pandas operations replaced with custom DataFrame utilities
- Background tasks adapted for Next.js environment

### From React-Vite to Next.js

- Components marked with `"use client"` where needed
- API client updated to use native fetch
- Import paths updated to use `@/` alias
- Routing converted to file-based system

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
