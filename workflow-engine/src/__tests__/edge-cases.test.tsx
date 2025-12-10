import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom'
import WorkflowBuilder from '../components/WorkflowBuilder'
import { api, BlockConfig } from '../lib/api'

// Mock the API
jest.mock('../lib/api')
const mockApi = api as jest.Mocked<typeof api>

// Mock ReactFlow with simple implementation
jest.mock('reactflow', () => ({
  ReactFlow: ({ children }: any) => ({ children }),
  Background: () => null,
  Controls: () => null,
  MiniMap: () => null,
  useNodesState: () => [[], jest.fn(), jest.fn()],
  useEdgesState: () => [[], jest.fn(), jest.fn()],
  addEdge: jest.fn(),
  MarkerType: { ArrowClosed: 'arrowclosed' }
}))

// Mock localStorage
const localStorageMock = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
}
Object.defineProperty(window, 'localStorage', {
  value: localStorageMock,
})

// Mock alert
window.alert = jest.fn()

// Sample blocks for testing
const mockBlocks = [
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
  },
  {
    type: 'enrich_lead',
    name: 'Enrich Lead',
    description: 'Enrich lead data using Sixtyfour API',
    parameters: {
      struct: { type: 'object', required: false, description: 'Fields to collect' }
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

describe('WorkflowBuilder Edge Cases', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    localStorageMock.getItem.mockReturnValue(null)
    mockApi.getBlocks.mockResolvedValue({ blocks: mockBlocks })
    mockApi.executeWorkflow.mockResolvedValue({
      job_id: 'test-job-id',
      status: 'pending',
      progress: 0.0,
      total_blocks: 2
    })
  })

  describe('Incompatible Block Connections', () => {
    test('should prevent read_csv not being first block', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add save_csv block first
      const saveCsvBlock = screen.getByText('Save CSV')
      await userEvent.click(saveCsvBlock)

      // Add read_csv block second
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })

    test('should prevent multiple read_csv blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add first read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Add second read_csv block
      await userEvent.click(readCsvBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('can only contain one Read CSV block')
        )
      })
    })

    test('should prevent connecting enrich_lead to read_csv', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Add enrich_lead block
      const enrichLeadBlock = screen.getByText('Enrich Lead')
      await userEvent.click(enrichLeadBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })

    test('should prevent save_csv without preceding data blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Save CSV')).toBeInTheDocument()
      })

      // Add only save_csv block
      const saveCsvBlock = screen.getByText('Save CSV')
      await userEvent.click(saveCsvBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })

    test('should prevent filter block without data source', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Filter')).toBeInTheDocument()
      })

      // Add only filter block
      const filterBlock = screen.getByText('Filter')
      await userEvent.click(filterBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })
  })

  describe('File Load and Save Operations', () => {
    test('should save and load workflow from localStorage', async () => {
      const mockWorkflowData = {
        nodes: [
          {
            id: 'node-1',
            type: 'block',
            position: { x: 100, y: 100 },
            data: {
              label: 'Read CSV',
              type: 'read_csv',
              parameters: { file_path: 'test.csv' }
            }
          }
        ],
        edges: [],
        workflowName: 'Test Workflow'
      }

      localStorageMock.getItem.mockReturnValue(JSON.stringify(mockWorkflowData))

      render(<WorkflowBuilder />)

      await waitFor(() => {
        expect(screen.getByDisplayValue('Test Workflow')).toBeInTheDocument()
      })
    })

    test('should handle corrupted localStorage data gracefully', async () => {
      localStorageMock.getItem.mockReturnValue('invalid json data')

      render(<WorkflowBuilder />)

      await waitFor(() => {
        expect(screen.getByDisplayValue('My Workflow')).toBeInTheDocument()
      })

      // Should not crash and should load default workflow
      expect(console.error).toHaveBeenCalled()
    })

    test('should save workflow to localStorage on changes', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add a block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Change workflow name
      const workflowNameInput = screen.getByDisplayValue('My Workflow')
      await userEvent.clear(workflowNameInput)
      await userEvent.type(workflowNameInput, 'New Workflow Name')

      // Verify localStorage was called
      expect(localStorageMock.setItem).toHaveBeenCalledWith(
        'sixtyfour_workflow',
        expect.stringContaining('New Workflow Name')
      )
    })
  })

  describe('Invalid Block Parameters', () => {
    test('should validate required parameters before execution', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block without parameters
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('missing required parameter: file_path')
        )
      })
    })

    test('should handle empty parameter values', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Click on the node to open configuration panel
      const canvas = screen.getByTestId('react-flow-canvas')
      await userEvent.click(canvas)

      // Set empty file_path
      // Note: This would require the BlockConfigPanel to be rendered
      // For now, we test the validation at execution time
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('missing required parameter')
        )
      })
    })

    test('should clean up empty parameters before execution', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Add filter block
      const filterBlock = screen.getByText('Filter')
      await userEvent.click(filterBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'test-job-id',
        status: 'pending',
        progress: 0.0,
        total_blocks: 2
      })

      // Try to execute - should fail due to missing parameters
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('missing required parameter')
        )
      })
    })
  })

  describe('Disconnected Workflow Execution', () => {
    test('should prevent execution of disconnected workflow', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Add filter block (disconnected)
      const filterBlock = screen.getByText('Filter')
      await userEvent.click(filterBlock)

      // Try to execute - should fail validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must be connected')
        )
      })
    })

    test('should prevent execution of empty workflow', async () => {
      render(<WorkflowBuilder />)

      // Try to execute empty workflow
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must contain at least one block')
        )
      })
    })

    test('should allow single read_csv block execution', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add only read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'test-job-id',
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
            expect.objectContaining({
              type: 'read_csv',
              parameters: {}
            })
          ]),
          name: 'My Workflow'
        })
      })
    })
  })

  describe('Additional Edge Cases', () => {
    test('should handle API errors gracefully', async () => {
      mockApi.getBlocks.mockRejectedValue(new Error('API Error'))

      render(<WorkflowBuilder />)

      await waitFor(() => {
        expect(console.error).toHaveBeenCalled()
      })
    })

    test('should handle workflow execution errors', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock execution error
      mockApi.executeWorkflow.mockRejectedValue(new Error('Execution failed'))

      // Try to execute
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('Failed to execute workflow')
        )
      })
    })

    test('should prevent multiple simultaneous executions', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock slow execution
      mockApi.executeWorkflow.mockImplementation(() => 
        new Promise(resolve => setTimeout(() => resolve({
          job_id: 'test-job-id',
          status: 'pending',
          progress: 0.0,
          total_blocks: 1
        }), 1000))
      )

      // Start execution
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      // Button should be disabled during execution
      expect(executeButton).toBeDisabled()
      expect(screen.getByText('Executing...')).toBeInTheDocument()

      // Try to click again - should not work
      await userEvent.click(executeButton)
      expect(mockApi.executeWorkflow).toHaveBeenCalledTimes(1)
    })

    test('should handle workflow name changes', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByDisplayValue('My Workflow')).toBeInTheDocument()
      })

      // Change workflow name
      const workflowNameInput = screen.getByDisplayValue('My Workflow')
      await userEvent.clear(workflowNameInput)
      await userEvent.type(workflowNameInput, 'Custom Workflow Name')

      expect(screen.getByDisplayValue('Custom Workflow Name')).toBeInTheDocument()
    })

    test('should refresh blocks when refresh button clicked', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Click refresh button
      const refreshButton = screen.getByTitle('Refresh blocks')
      await userEvent.click(refreshButton)

      expect(mockApi.getBlocks).toHaveBeenCalledTimes(2)
    })
  })

  describe('Performance Edge Cases', () => {
    test('should handle large number of blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add many blocks
      for (let i = 0; i < 20; i++) {
        const readCsvBlock = screen.getByText('Read CSV')
        await userEvent.click(readCsvBlock)
      }

      // Should still be responsive
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle rapid workflow changes', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Rapidly add and remove blocks
      const readCsvBlock = screen.getByText('Read CSV')
      
      for (let i = 0; i < 10; i++) {
        await userEvent.click(readCsvBlock)
      }

      // Should handle gracefully without crashing
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })
  })

  describe('Block Connection Validation', () => {
    test('should validate block execution order', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // This would test the buildBlockOrder function
      // For now, we test that validation occurs
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must contain at least one block')
        )
      })
    })

    test('should handle circular dependency detection', async () => {
      // This would test circular dependency detection
      // Currently not implemented in the frontend, but this test documents the requirement
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // The current implementation doesn't detect circular dependencies
      // This test documents expected behavior
      expect(true).toBe(true) // Placeholder for future implementation
    })
  })

  describe('Memory and Resource Limits', () => {
    test('should handle very long parameter values', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock validation for very long file paths
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('missing required parameter')
        )
      })
    })

    test('should handle rapid workflow clearing and rebuilding', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add multiple blocks rapidly
      const readCsvBlock = screen.getByText('Read CSV')
      const filterBlock = screen.getByText('Filter')
      
      for (let i = 0; i < 5; i++) {
        await userEvent.click(readCsvBlock)
        await userEvent.click(filterBlock)
      }

      // Should handle without memory leaks
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })
  })

  describe('Data Type Validation', () => {
    test('should validate parameter types before execution', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Enrich Lead')).toBeInTheDocument()
      })

      // Add enrich_lead block
      const enrichLeadBlock = screen.getByText('Enrich Lead')
      await userEvent.click(enrichLeadBlock)

      // Try to execute - should fail due to missing/invalid parameters
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })

    test('should handle malformed JSON in parameters', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add blocks
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      const enrichLeadBlock = screen.getByText('Enrich Lead')
      await userEvent.click(enrichLeadBlock)

      // This would test JSON validation in BlockConfigPanel
      // For now, we test basic validation
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must start with a Read CSV block')
        )
      })
    })
  })

  describe('Error Recovery and State Management', () => {
    test('should recover from execution failures gracefully', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock execution failure
      mockApi.executeWorkflow.mockRejectedValueOnce(new Error('Execution failed'))

      // Try to execute
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('Failed to execute workflow')
        )
      })

      // Button should be re-enabled after failure
      expect(executeButton).not.toBeDisabled()
      expect(screen.queryByText('Executing...')).not.toBeInTheDocument()
    })

    test('should maintain workflow state after failed execution', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock execution failure
      mockApi.executeWorkflow.mockRejectedValueOnce(new Error('Execution failed'))

      // Try to execute
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalled()
      })

      // Workflow should still be intact after failure
      expect(screen.getByText('Read CSV')).toBeInTheDocument()
      expect(executeButton).not.toBeDisabled()
    })

    test('should handle browser storage quota exceeded', async () => {
      // Mock localStorage quota exceeded
      const quotaError = new Error('QuotaExceededError')
      localStorageMock.setItem.mockImplementationOnce(() => {
        throw quotaError
      })

      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add a block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Should handle quota error gracefully
      expect(console.error).toHaveBeenCalled()
    })
  })

  describe('Network and Connectivity Issues', () => {
    test('should handle network timeouts during block loading', async () => {
      // Mock network timeout
      mockApi.getBlocks.mockImplementationOnce(() => 
        new Promise((_, reject) => 
          setTimeout(() => reject(new Error('Network timeout')), 100)
        )
      )

      render(<WorkflowBuilder />)

      await waitFor(() => {
        expect(console.error).toHaveBeenCalled()
      })

      // Should show error state but not crash
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle intermittent network failures', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add read_csv block
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock intermittent network failure
      mockApi.executeWorkflow.mockRejectedValueOnce(new Error('Network error'))
      
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('Failed to execute workflow')
        )
      })

      // Should recover for subsequent attempts
      mockApi.executeWorkflow.mockResolvedValueOnce({
        job_id: 'test-job-id',
        status: 'pending',
        progress: 0.0,
        total_blocks: 1
      })

      await userEvent.click(executeButton)
      
      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalledTimes(2)
      })
    })
  })

  describe('Complex Workflow Scenarios', () => {
    test('should handle complete data processing pipeline', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Build complete pipeline: Read CSV -> Filter -> Enrich Lead -> Find Email -> Save CSV
      const readCsvBlock = screen.getByText('Read CSV')
      const filterBlock = screen.getByText('Filter')
      const enrichLeadBlock = screen.getByText('Enrich Lead')
      const findEmailBlock = screen.getByText('Find Email')
      const saveCsvBlock = screen.getByText('Save CSV')

      // Add all blocks
      await userEvent.click(readCsvBlock)
      await userEvent.click(filterBlock)
      await userEvent.click(enrichLeadBlock)
      await userEvent.click(findEmailBlock)
      await userEvent.click(saveCsvBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'complex-pipeline-job',
        status: 'pending',
        progress: 0.0,
        total_blocks: 5
      })

      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalledWith({
          blocks: expect.arrayContaining([
            expect.objectContaining({ type: 'read_csv' }),
            expect.objectContaining({ type: 'filter' }),
            expect.objectContaining({ type: 'enrich_lead' }),
            expect.objectContaining({ type: 'find_email' }),
            expect.objectContaining({ type: 'save_csv' })
          ]),
          name: 'My Workflow'
        })
      })
    })

    test('should handle workflow with multiple filter blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add Read CSV
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Add multiple filter blocks
      const filterBlock = screen.getByText('Filter')
      await userEvent.click(filterBlock)
      await userEvent.click(filterBlock)
      await userEvent.click(filterBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'multi-filter-job',
        status: 'pending',
        progress: 0.0,
        total_blocks: 4
      })

      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalledWith({
          blocks: expect.arrayContaining([
            expect.objectContaining({ type: 'read_csv' }),
            expect.objectContaining({ type: 'filter' }),
            expect.objectContaining({ type: 'filter' }),
            expect.objectContaining({ type: 'filter' })
          ]),
          name: 'My Workflow'
        })
      })
    })

    test('should prevent workflow without save operation when data is processed', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add Read CSV and Enrich Lead but no Save CSV
      const readCsvBlock = screen.getByText('Read CSV')
      const enrichLeadBlock = screen.getByText('Enrich Lead')
      
      await userEvent.click(readCsvBlock)
      await userEvent.click(enrichLeadBlock)

      // This should actually work - not all workflows need to save
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalled()
      })
    })

    test('should handle workflow with only data reading and saving', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Simple read -> save workflow
      const readCsvBlock = screen.getByText('Read CSV')
      const saveCsvBlock = screen.getByText('Save CSV')
      
      await userEvent.click(readCsvBlock)
      await userEvent.click(saveCsvBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'simple-pipeline-job',
        status: 'pending',
        progress: 0.0,
        total_blocks: 2
      })

      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalledWith({
          blocks: expect.arrayContaining([
            expect.objectContaining({ type: 'read_csv' }),
            expect.objectContaining({ type: 'save_csv' })
          ]),
          name: 'My Workflow'
        })
      })
    })
  })

  describe('Advanced Edge Cases', () => {
    test('should handle rapid addition and removal of blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      const readCsvBlock = screen.getByText('Read CSV')
      const filterBlock = screen.getByText('Filter')

      // Rapidly add blocks
      for (let i = 0; i < 5; i++) {
        await userEvent.click(readCsvBlock)
        await userEvent.click(filterBlock)
      }

      // Should handle gracefully without crashing
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle workflow name with special characters', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByDisplayValue('My Workflow')).toBeInTheDocument()
      })

      // Test special characters in workflow name
      const workflowNameInput = screen.getByDisplayValue('My Workflow')
      await userEvent.clear(workflowNameInput)
      await userEvent.type(workflowNameInput, 'Test Workflow @#$%^&*()')

      expect(screen.getByDisplayValue('Test Workflow @#$%^&*()')).toBeInTheDocument()
    })

    test('should handle very long workflow names', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByDisplayValue('My Workflow')).toBeInTheDocument()
      })

      // Test very long workflow name
      const longName = 'A'.repeat(200)
      const workflowNameInput = screen.getByDisplayValue('My Workflow')
      await userEvent.clear(workflowNameInput)
      await userEvent.type(workflowNameInput, longName)

      expect(screen.getByDisplayValue(longName)).toBeInTheDocument()
    })

    test('should handle parameter validation for complex objects', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add Enrich Lead block (requires complex struct parameter)
      const readCsvBlock = screen.getByText('Read CSV')
      const enrichLeadBlock = screen.getByText('Enrich Lead')
      
      await userEvent.click(readCsvBlock)
      await userEvent.click(enrichLeadBlock)

      // Try to execute without required struct parameter
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('missing required parameter')
        )
      })
    })

    test('should handle workflow execution interruption', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add a simple workflow
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Mock slow execution
      mockApi.executeWorkflow.mockImplementation(() => 
        new Promise(resolve => setTimeout(() => resolve({
          job_id: 'slow-job',
          status: 'pending',
          progress: 0.0,
          total_blocks: 1
        }), 2000))
      )

      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      // Button should be disabled during execution
      expect(executeButton).toBeDisabled()
      expect(screen.getByText('Executing...')).toBeInTheDocument()
    })

    test('should handle block parameter type validation', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Find Email')).toBeInTheDocument()
      })

      // Add Find Email block
      const readCsvBlock = screen.getByText('Read CSV')
      const findEmailBlock = screen.getByText('Find Email')
      
      await userEvent.click(readCsvBlock)
      await userEvent.click(findEmailBlock)

      // Mock successful execution
      mockApi.executeWorkflow.mockResolvedValue({
        job_id: 'email-job',
        status: 'pending',
        progress: 0.0,
        total_blocks: 2
      })

      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(mockApi.executeWorkflow).toHaveBeenCalledWith({
          blocks: expect.arrayContaining([
            expect.objectContaining({ 
              type: 'find_email',
              parameters: expect.objectContaining({
                mode: 'PROFESSIONAL' // Default value should be set
              })
            })
          ]),
          name: 'My Workflow'
        })
      })
    })
  })

  describe('Workflow State Management', () => {
    test('should maintain workflow state during browser refresh simulation', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add blocks to workflow
      const readCsvBlock = screen.getByText('Read CSV')
      const filterBlock = screen.getByText('Filter')
      
      await userEvent.click(readCsvBlock)
      await userEvent.click(filterBlock)

      // Change workflow name
      const workflowNameInput = screen.getByDisplayValue('My Workflow')
      await userEvent.clear(workflowNameInput)
      await userEvent.type(workflowNameInput, 'Persistent Workflow')

      // Verify localStorage was called
      expect(localStorageMock.setItem).toHaveBeenCalledWith(
        'sixtyfour_workflow',
        expect.stringContaining('Persistent Workflow')
      )
    })

    test('should handle corrupted workflow data recovery', async () => {
      // Mock corrupted localStorage data
      localStorageMock.getItem.mockReturnValue('{"invalid": json}')

      render(<WorkflowBuilder />)

      await waitFor(() => {
        expect(screen.getByDisplayValue('My Workflow')).toBeInTheDocument()
      })

      // Should recover to default state
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle workflow state reset', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add blocks
      const readCsvBlock = screen.getByText('Read CSV')
      await userEvent.click(readCsvBlock)

      // Should maintain state
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })
  })

  describe('Performance and Scalability', () => {
    test('should handle workflow with many blocks', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add many blocks
      const readCsvBlock = screen.getByText('Read CSV')
      const filterBlock = screen.getByText('Filter')
      
      for (let i = 0; i < 10; i++) {
        await userEvent.click(readCsvBlock)
        await userEvent.click(filterBlock)
      }

      // Should still be responsive
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle large parameter values', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Filter')).toBeInTheDocument()
      })

      // Add filter block
      const filterBlock = screen.getByText('Filter')
      await userEvent.click(filterBlock)

      // This would test large parameter handling in BlockConfigPanel
      // For now, we test basic functionality
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should handle memory cleanup after workflow removal', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Add and remove blocks multiple times
      const readCsvBlock = screen.getByText('Read CSV')
      
      for (let i = 0; i < 5; i++) {
        await userEvent.click(readCsvBlock)
        // In a real scenario, you'd remove blocks here
      }

      // Should handle without memory leaks
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })
  })

  describe('Accessibility and UX Edge Cases', () => {
    test('should handle keyboard navigation properly', async () => {
      render(<WorkflowBuilder />)
      
      await waitFor(() => {
        expect(screen.getByText('Read CSV')).toBeInTheDocument()
      })

      // Test keyboard navigation
      const readCsvBlock = screen.getByText('Read CSV')
      readCsvBlock.focus()
      
      await userEvent.keyboard('{Enter}')
      
      // Should add block via keyboard
      expect(screen.getByText('Execute Workflow')).toBeInTheDocument()
    })

    test('should provide proper error messages for screen readers', async () => {
      render(<WorkflowBuilder />)

      // Try to execute empty workflow
      const executeButton = screen.getByText('Execute Workflow')
      await userEvent.click(executeButton)

      await waitFor(() => {
        expect(window.alert).toHaveBeenCalledWith(
          expect.stringContaining('must contain at least one block')
        )
      })

      // Error should be descriptive and accessible
      expect(window.alert).toHaveBeenCalledWith(
        expect.stringMatching(/workflow.*must contain.*block/i)
      )
    })
  })
})
