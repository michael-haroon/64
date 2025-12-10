import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import WorkflowBuilder from '../components/WorkflowBuilder'



// Mock the API
jest.mock('../lib/api')
const mockApi = require('../lib/api').api

// Mock alert
window.alert = jest.fn()

describe('Multiple Read CSV Validation', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    mockApi.getBlocks.mockResolvedValue({
      blocks: [
        {
          type: 'read_csv',
          name: 'Read CSV',
          description: 'Load a CSV file into the workflow',
          parameters: {
            file_path: { type: 'string', required: true, description: 'CSV file path' }
          }
        },
        {
          type: 'filter',
          name: 'Filter',
          description: 'Filter rows based on conditions',
          parameters: {
            condition: { type: 'string', required: true, description: 'Filter condition' }
          }
        }
      ]
    })
    mockApi.executeWorkflow.mockResolvedValue({
      job_id: 'test-job-id',
      status: 'pending',
      progress: 0.0,
      total_blocks: 2
    })
  })

  test('should prevent multiple read_csv blocks', async () => {
    
    render(<WorkflowBuilder />)

    // Wait for blocks to load
    await waitFor(() => {
      expect(screen.getByText('Read CSV')).toBeInTheDocument()
    })

    // Add first read_csv block
    const readCsvButton = screen.getByText('Read CSV')
    await userEvent.click(readCsvButton)

    // Add second read_csv block
    await userEvent.click(readCsvButton)

    // Try to execute - should fail validation
    const executeButton = screen.getByText('Execute Workflow')
    await userEvent.click(executeButton)

    // Should show validation error
    await waitFor(() => {
      expect(window.alert).toHaveBeenCalledWith(
        expect.stringContaining('can only contain one Read CSV block')
      )
    })
  })

  test('should allow single read_csv block', async () => {
    render(<WorkflowBuilder />)

    // Wait for blocks to load
    await waitFor(() => {
      expect(screen.getByText('Read CSV')).toBeInTheDocument()
    })

    // Add single read_csv block
    const readCsvButton = screen.getByText('Read CSV')
    await userEvent.click(readCsvButton)

    // Mock successful execution
    mockApi.executeWorkflow.mockResolvedValue({
      job_id: 'single-read-csv-job',
      status: 'pending',
      progress: 0.0,
      total_blocks: 1
    })

    // Try to execute - should succeed validation
    const executeButton = screen.getByText('Execute Workflow')
    await userEvent.click(executeButton)

    await waitFor(() => {
      expect(mockApi.executeWorkflow).toHaveBeenCalledWith({
        blocks: expect.arrayContaining([
          expect.objectContaining({ type: 'read_csv' })
        ]),
        name: 'My Workflow'
      })
    })
  })
})
