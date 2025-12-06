import { BlockConfig, BlockType } from './types';
import fs from 'fs/promises';
import path from 'path';
import { parse } from 'csv-parse/sync';
import { stringify } from 'csv-stringify/sync';

// Abstract base class for all blocks
export abstract class Block {
  protected blockType: BlockType;
  protected parameters: Record<string, any>;

  constructor(blockType: BlockType, parameters: Record<string, any>) {
    this.blockType = blockType;
    this.parameters = parameters;
  }

  abstract execute(df: any[] | null): Promise<any[]>;
}

// DataFrame utilities
export class DataFrameUtils {
  static readCSV(filePath: string): any[] {
    try {
      const content = require('fs').readFileSync(filePath, 'utf-8');
      const records = parse(content, {
        columns: true,
        skip_empty_lines: true,
        trim: true
      });
      return records;
    } catch (error) {
      throw new Error(`Failed to read CSV file: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  static saveCSV(df: any[], filePath: string): void {
    if (df.length === 0) {
      require('fs').writeFileSync(filePath, '', 'utf-8');
      return;
    }

    try {
      const output = stringify(df, {
        header: true,
        columns: Object.keys(df[0])
      });
      require('fs').writeFileSync(filePath, output, 'utf-8');
    } catch (error) {
      throw new Error(`Failed to save CSV file: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  static filter(df: any[], condition: string): any[] {
    // Simple filter evaluation - in production, use a proper expression parser
    try {
      // This is a simplified version - you might want to use a proper expression parser
      const func = new Function('df', 'pd', 'str', 'contains', 'startswith', 'endswith', 'isna', 'notna', 
        `return df.filter(row => { 
          try {
            const localRow = row;
            const localDf = df;
            return ${condition.replace(/df\[/g, 'localRow[').replace(/pd\./g, 'localDf.')};
          } catch (e) {
            return false;
          }
        })`);
      
      return func(df, df, String, 
        (field: string, value: string) => df.some(row => String(row[field] || '').includes(value)),
        (field: string, value: string) => df.some(row => String(row[field] || '').startsWith(value)),
        (field: string, value: string) => df.some(row => String(row[field] || '').endsWith(value)),
        (value: any) => value === null || value === undefined || value === '',
        (value: any) => value !== null && value !== undefined && value !== ''
      );
    } catch (error) {
      throw new Error(`Invalid filter condition: ${error}`);
    }
  }
}

// Read CSV Block
export class ReadCSVBlock extends Block {
  constructor(parameters: Record<string, any>) {
    super('read_csv', parameters);
  }

  async execute(df: any[] | null): Promise<any[]> {
    const filePath = this.parameters.file_path;
    if (!filePath) {
      throw new Error('file_path parameter is required for Read CSV block');
    }

    try {
      await fs.access(filePath);
    } catch {
      throw new Error(`CSV file not found: ${filePath}`);
    }

    console.log(`Reading file: ${filePath}`);
    return DataFrameUtils.readCSV(filePath);
  }
}

// Enrich Lead Block
export class EnrichLeadBlock extends Block {
  private apiKey: string;
  private apiBaseUrl: string;

  constructor(parameters: Record<string, any>) {
    super('enrich_lead', parameters);
    this.apiKey = process.env.SIXTYFOUR_API_KEY || '';
    this.apiBaseUrl = process.env.SIXTYFOUR_API_BASE_URL || 'https://api.sixtyfour.ai';
  }

  private buildLeadInfo(row: any): Record<string, any> {
    const leadInfo: Record<string, any> = {};

    // Map common column names to lead_info fields
    if (row.name && row.name !== '') leadInfo.name = String(row.name);
    if (row.first_name && row.first_name !== '') leadInfo.first_name = String(row.first_name);
    if (row.last_name && row.last_name !== '') leadInfo.last_name = String(row.last_name);
    if (row.company && row.company !== '') leadInfo.company = String(row.company);
    if (row.email && row.email !== '') leadInfo.email = String(row.email);
    if (row.linkedin && row.linkedin !== '') leadInfo.linkedin = String(row.linkedin);
    else if (row.linkedin_url && row.linkedin_url !== '') leadInfo.linkedin = String(row.linkedin_url);
    if (row.title && row.title !== '') leadInfo.title = String(row.title);
    if (row.company_location && row.company_location !== '') leadInfo.location = String(row.company_location);
    else if (row.location && row.location !== '') leadInfo.location = String(row.location);
    if (row.phone && row.phone !== '') leadInfo.phone = String(row.phone);

    return leadInfo;
  }

  private buildStruct(): Record<string, any> {
    const struct = this.parameters.struct;
    if (typeof struct === 'object' && struct && Object.keys(struct).length > 0) {
      console.log(`Using user-given struct: ${JSON.stringify(struct)}`);
      return struct;
    }

    // Default struct
    console.warn('No struct provided. Using the default.');
    return {
      "name": "The individual's full name",
      "email": "The individual's email address",
      "phone": "The individual's phone number",
      "company": "The company the individual is associated with",
      "title": "The individual's job title",
      "linkedin": "LinkedIn URL for the person",
      "website": "Company website URL",
      "location": "The individual's location and/or company location",
      "industry": "Industry the person operates in"
    };
  }

  private async enrichSingleLead(row: any): Promise<Record<string, any>> {
    const url = `${this.apiBaseUrl}/enrich-lead`;
    const headers = {
      'x-api-key': this.apiKey,
      'Content-Type': 'application/json'
    };

    const leadInfo = this.buildLeadInfo(row);
    const struct = this.buildStruct();

    console.log(`Enriching lead for ${leadInfo.name}...`);

    const payload: Record<string, any> = {
      lead_info: leadInfo,
      struct: struct
    };

    if (this.parameters.research_plan) {
      payload.research_plan = this.parameters.research_plan;
    }

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload)
      });

      if (response.ok) {
        const data = await response.json();
        console.log(`Gathered enriched data for ${leadInfo.name}!`);
        return data;
      } else {
        const errorText = await response.text();
        return { error: `API error: ${response.status} - ${errorText}` };
      }
    } catch (error) {
      return { error: error instanceof Error ? error.message : String(error) };
    }
  }

  async execute(df: any[] | null): Promise<any[]> {
    if (!df || df.length === 0) {
      throw new Error('Dataframe is required for Enrich Lead block');
    }

    if (!this.apiKey) {
      throw new Error('SIXTYFOUR_API_KEY environment variable is not set');
    }

    const resultDf = [...df];

    // Process rows in parallel
    const promises = resultDf.map(async (row, idx) => {
      const result = await this.enrichSingleLead(row);
      
      if (!result.error) {
        const structuredData = result.structured_data || {};
        
        // Add each field from structured_data to the dataframe
        for (const [key, value] of Object.entries(structuredData)) {
          if (!(key in resultDf[idx])) {
            resultDf.forEach(row => row[key] = null);
          }
          resultDf[idx][key] = value;
        }

        // Store notes and confidence_score if available
        if (result.notes) {
          if (!('enriched_notes' in resultDf[idx])) {
            resultDf.forEach(row => row.enriched_notes = null);
          }
          resultDf[idx].enriched_notes = result.notes;
        }

        if (result.confidence_score !== undefined) {
          if (!('enriched_confidence_score' in resultDf[idx])) {
            resultDf.forEach(row => row.enriched_confidence_score = null);
          }
          resultDf[idx].enriched_confidence_score = result.confidence_score;
        }
      } else {
        // Store error in a column
        if (!('enrich_error' in resultDf[idx])) {
          resultDf.forEach(row => row.enrich_error = null);
        }
        resultDf[idx].enrich_error = result.error;
      }
    });

    await Promise.all(promises);
    return resultDf;
  }
}

// Find Email Block
export class FindEmailBlock extends Block {
  private apiKey: string;
  private apiBaseUrl: string;
  private mode: string;

  constructor(parameters: Record<string, any>) {
    super('find_email', parameters);
    this.apiKey = process.env.SIXTYFOUR_API_KEY || '';
    this.apiBaseUrl = process.env.SIXTYFOUR_API_BASE_URL || 'https://api.sixtyfour.ai';
    this.mode = parameters.mode || 'PROFESSIONAL'; // PROFESSIONAL or PERSONAL
  }

  private buildLead(row: any): Record<string, any> {
    const lead: Record<string, any> = {};

    // Handle name field
    if (row.name && row.name !== '') {
      lead.name = String(row.name);
    } else if (row.first_name || row.last_name) {
      const nameParts = [];
      if (row.first_name && row.first_name !== '') nameParts.push(String(row.first_name));
      if (row.last_name && row.last_name !== '') nameParts.push(String(row.last_name));
      if (nameParts.length > 0) lead.name = nameParts.join(' ');
    }

    if (row.company && row.company !== '') lead.company = String(row.company);
    if (row.title && row.title !== '') lead.title = String(row.title);
    if (row.phone && row.phone !== '') lead.phone = String(row.phone);
    if (row.linkedin && row.linkedin !== '') lead.linkedin = String(row.linkedin);
    else if (row.linkedin_url && row.linkedin_url !== '') lead.linkedin = String(row.linkedin_url);

    return lead;
  }

  private async findEmailForLead(row: any): Promise<Record<string, any>> {
    const url = `${this.apiBaseUrl}/find-email`;
    const headers = {
      'x-api-key': this.apiKey,
      'Content-Type': 'application/json'
    };

    const lead = this.buildLead(row);

    console.log(`Finding email for ${lead.name}...`);

    const payload = {
      lead: lead,
      mode: this.mode
    };

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(payload)
      });

      if (response.ok) {
        const data = await response.json();
        console.log(`Found email for ${lead.name}!`);
        return data;
      } else {
        const errorText = await response.text();
        return { error: `API error: ${response.status} - ${errorText}` };
      }
    } catch (error) {
      return { error: error instanceof Error ? error.message : String(error) };
    }
  }

  private extractEmailFromResult(result: Record<string, any>): string | null {
    // Email field contains list of tuples: [["email@example.com", "OK", "COMPANY"]]
    if (result.email && Array.isArray(result.email) && result.email.length > 0) {
      const emailTuple = result.email[0];
      if (Array.isArray(emailTuple) && emailTuple.length > 0) {
        return emailTuple[0]; // First element is the email address
      }
    }

    // In PERSONAL mode, also check personal_email
    if (this.mode === 'PERSONAL' && result.personal_email) {
      if (Array.isArray(result.personal_email) && result.personal_email.length > 0) {
        const emailTuple = result.personal_email[0];
        if (Array.isArray(emailTuple) && emailTuple.length > 0) {
          return emailTuple[0];
        }
      }
    }

    return null;
  }

  async execute(df: any[] | null): Promise<any[]> {
    if (!df || df.length === 0) {
      throw new Error('Dataframe is required for Find Email block');
    }

    if (!this.apiKey) {
      throw new Error('SIXTYFOUR_API_KEY environment variable is not set');
    }

    const resultDf = [...df];

    // Process rows in parallel
    const promises = resultDf.map(async (row, idx) => {
      const result = await this.findEmailForLead(row);
      
      if (!result.error) {
        // Extract email from result
        const foundEmail = this.extractEmailFromResult(result);
        if (foundEmail) {
          if (!('found_email' in resultDf[idx])) {
            resultDf.forEach(row => row.found_email = null);
          }
          resultDf[idx].found_email = foundEmail;
        }

        // Store full email data for reference
        if (result.email) {
          if (!('found_email_data' in resultDf[idx])) {
            resultDf.forEach(row => row.found_email_data = null);
          }
          resultDf[idx].found_email_data = JSON.stringify(result.email);
        }

        if (this.mode === 'PERSONAL' && result.personal_email) {
          if (!('found_personal_email_data' in resultDf[idx])) {
            resultDf.forEach(row => row.found_personal_email_data = null);
          }
          resultDf[idx].found_personal_email_data = JSON.stringify(result.personal_email);
        }
      } else {
        if (!('find_email_error' in resultDf[idx])) {
          resultDf.forEach(row => row.find_email_error = null);
        }
        resultDf[idx].find_email_error = result.error;
      }
    });

    await Promise.all(promises);
    return resultDf;
  }
}

// Filter Block
export class FilterBlock extends Block {
  constructor(parameters: Record<string, any>) {
    super('filter', parameters);
  }

  async execute(df: any[] | null): Promise<any[]> {
    if (!df || df.length === 0) {
      throw new Error('Dataframe is required for Filter block');
    }

    const condition = this.parameters.condition;
    if (!condition) {
      throw new Error('condition parameter is required for Filter block');
    }

    console.log(`Filtering dataframe with condition ${condition}`);

    try {
      return DataFrameUtils.filter(df, condition);
    } catch (error) {
      console.error(`Error evaluating filter condition: ${error}`);
      console.error(`Condition was: ${condition}`);
      throw new Error(`Invalid filter condition: ${error}`);
    }
  }
}

// Save CSV Block
export class SaveCSVBlock extends Block {
  constructor(parameters: Record<string, any>) {
    super('save_csv', parameters);
  }

  async execute(df: any[] | null): Promise<any[]> {
    if (!df || df.length === 0) {
      throw new Error('Dataframe is required for Save CSV block');
    }

    const filePath = this.parameters.file_path;
    if (!filePath) {
      throw new Error('file_path parameter is required for Save CSV block');
    }

    console.log(`Saving dataframe to ${filePath}`);

    // Ensure output directory exists
    const dir = path.dirname(filePath);
    if (dir && dir !== '.') {
      await fs.mkdir(dir, { recursive: true });
    }

    // Save to CSV
    DataFrameUtils.saveCSV(df, filePath);
    console.log('Saved!');

    // Return the dataframe unchanged (for chaining)
    return df;
  }
}

// Factory function to create blocks
export function createBlock(blockConfig: BlockConfig): Block {
  const blockType = blockConfig.type;
  const parameters = blockConfig.parameters || {};

  switch (blockType) {
    case 'read_csv':
      return new ReadCSVBlock(parameters);
    case 'enrich_lead':
      return new EnrichLeadBlock(parameters);
    case 'find_email':
      return new FindEmailBlock(parameters);
    case 'filter':
      return new FilterBlock(parameters);
    case 'save_csv':
      return new SaveCSVBlock(parameters);
    default:
      throw new Error(`Unknown block type: ${blockType}`);
  }
}
