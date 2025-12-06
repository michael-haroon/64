import { NextRequest, NextResponse } from 'next/server';
import { BlocksResponse } from '@/lib/types';

export async function GET() {
  const response: BlocksResponse = {
    blocks: [
      {
        type: 'read_csv',
        name: 'Read CSV',
        description: 'Load a CSV file into the workflow',
        parameters: {
          file_path: { type: 'string', required: true, description: 'Path to CSV file' }
        }
      },
      {
        type: 'enrich_lead',
        name: 'Enrich Lead',
        description: 'Enrich lead data using Sixtyfour API',
        parameters: {
          struct: { type: 'object', required: false, description: 'Fields to collect (e.g., {"email": "The individual\'s email", "phone": "The individual\'s phone number"}). If not provided, defaults to common fields. MUST BE JSON!' },
          research_plan: { type: 'string', required: false, description: 'Optional research plan to guide enrichment' }
        }
      },
      {
        type: 'find_email',
        name: 'Find Email',
        description: 'Find email addresses using Sixtyfour API',
        parameters: {
          mode: { type: 'string', required: false, description: 'Email discovery mode: \'PROFESSIONAL\' (default) for company emails, \'PERSONAL\' for personal emails' }
        }
      },
      {
        type: 'filter',
        name: 'Filter',
        description: 'Filter rows based on conditions',
        parameters: {
          condition: { type: 'string', required: true, description: 'Filter condition (e.g., "df[\'name\'].includes(\'64\')", "df[\'is_american_edu\'] == \'false\'", "df[\'company\'].str.contains(\'tech\', case=False)"). All values are strings!' }
        }
      },
      {
        type: 'save_csv',
        name: 'Save CSV',
        description: 'Save the dataframe to a CSV file',
        parameters: {
          file_path: { type: 'string', required: true, description: 'Output file path' }
        }
      }
    ]
  };

  return NextResponse.json(response);
}
