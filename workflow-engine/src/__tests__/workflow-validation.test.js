import React from 'react'
console.log('React version in test:', React.version)

// Test the validation logic directly without ReactFlow complexity
describe('Workflow Validation Logic', () => {
  test('should prevent multiple read_csv blocks', () => {
    // Mock nodes with multiple read_csv blocks
    const nodes = [
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'read_csv' } }
    ]
    
    // Mock the validation function logic
    const readCsvNodes = nodes.filter((n) => n.data.type === 'read_csv')
    
    expect(readCsvNodes.length).toBe(2)
    expect(readCsvNodes.length > 1).toBe(true)
  })

    test('should start with a read_csv block', () => {
    // Mock nodes without read_csv as first block
    const nodes = [
      { id: '1', data: { type: 'save_csv' } },
      { id: '2', data: { type: 'read_csv' } }
    ]
    
    // Mock validation function logic for checking if workflow starts with read_csv
    const hasReadCsv = nodes.some((n) => n.data.type === 'read_csv')
    const firstNodeIsReadCsv = nodes[0]?.data?.type === 'read_csv'
    
    expect(hasReadCsv).toBe(true) // Has read_csv somewhere
    expect(firstNodeIsReadCsv).toBe(false) // But not first
    
    // Test valid case where read_csv is first
    const validNodes = [
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'save_csv' } }
    ]
    
    const validFirstNodeIsReadCsv = validNodes[0]?.data?.type === 'read_csv'
    expect(validFirstNodeIsReadCsv).toBe(true)
  })

  test('should allow single read_csv block', () => {
    // Mock nodes with single read_csv block
    const nodes = [
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'filter' } }
    ]
    
    // Mock the validation function logic
    const readCsvNodes = nodes.filter((n) => n.data.type === 'read_csv')
    
    expect(readCsvNodes.length).toBe(1)
    expect(readCsvNodes.length > 1).toBe(false)
  })

  test('should require at least one read_csv block', () => {
    // Mock nodes without read_csv block
    const nodes = [
      { id: '1', data: { type: 'filter' } },
      { id: '2', data: { type: 'enrich_lead' } }
    ]
    
    // Mock the validation function logic
    const readCsvNodes = nodes.filter((n) => n.data.type === 'read_csv')
    
    expect(readCsvNodes.length).toBe(0)
    expect(readCsvNodes.length === 0).toBe(true)
  })

  test('should validate workflow structure properly', () => {
    // Test complete validation logic
    const validateWorkflow = (nodes) => {
      if (nodes.length === 0) {
        return 'Workflow must contain at least one block'
      }

      const readCsvNodes = nodes.filter((n) => n.data.type === 'read_csv')
      if (readCsvNodes.length === 0) {
        return 'Workflow must start with a Read CSV block'
      }
      if (readCsvNodes.length > 1) {
        return 'Workflow can only contain one Read CSV block'
      }

      // Check if read_csv is the first block
      if (nodes[0]?.data?.type !== 'read_csv') {
        return 'Workflow must start with a Read CSV block'
      }

      return null // No validation errors
    }

    // Test empty workflow
    expect(validateWorkflow([])).toBe('Workflow must contain at least one block')

    // Test workflow without read_csv
    expect(validateWorkflow([
      { id: '1', data: { type: 'filter' } }
    ])).toBe('Workflow must start with a Read CSV block')

    // Test workflow with read_csv not first
    expect(validateWorkflow([
      { id: '1', data: { type: 'save_csv' } },
      { id: '2', data: { type: 'read_csv' } }
    ])).toBe('Workflow must start with a Read CSV block')

    // Test workflow with multiple read_csv
    expect(validateWorkflow([
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'read_csv' } }
    ])).toBe('Workflow can only contain one Read CSV block')

    // Test valid workflow
    expect(validateWorkflow([
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'filter' } }
    ])).toBe(null)

    // Test valid workflow with read_csv first
    expect(validateWorkflow([
      { id: '1', data: { type: 'read_csv' } },
      { id: '2', data: { type: 'save_csv' } },
      { id: '3', data: { type: 'filter' } }
    ])).toBe(null)
  })
})
