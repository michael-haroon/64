import React, { useState, useCallback, useEffect, useRef } from 'react'
import ReactFlow, {
  Node,
  Edge,
  addEdge,
  Connection,
  useNodesState,
  useEdgesState,
  Background,
  Controls,
  MiniMap,
  NodeTypes,
  ReactFlowInstance,
  MarkerType,
} from 'reactflow'
import 'reactflow/dist/style.css'
import BlockNode from './BlockNode'
import BlockConfigPanel from './BlockConfigPanel'
import { api, BlockConfig } from '@/lib/api'
import { Play, RefreshCw } from 'lucide-react'

console.log('React version in component:', React.version)

const nodeTypes: NodeTypes = {
  block: BlockNode,
}

const WORKFLOW_STORAGE_KEY = 'sixtyfour_workflow'

export default function WorkflowBuilder() {
  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])
  const [selectedNode, setSelectedNode] = useState<Node | null>(null)
  const [availableBlocks, setAvailableBlocks] = useState<any[]>([])
  const [workflowName, setWorkflowName] = useState('My Workflow')
  const [isExecuting, setIsExecuting] = useState(false)
  const reactFlowInstance = useRef<ReactFlowInstance | null>(null)
  const isInitialized = useRef(false)

  useEffect(() => {
    loadAvailableBlocks()
    loadWorkflowFromStorage()
    // Mark as initialized after a short delay to avoid saving on initial load
    setTimeout(() => {
      isInitialized.current = true
    }, 100)
  }, [])

  // Save workflow to localStorage whenever it changes (but not on initial load)
  useEffect(() => {
    if (isInitialized.current) {
      saveWorkflowToStorage()
    }
  }, [nodes, edges, workflowName])

  const saveWorkflowToStorage = () => {
    const workflowData = {
      nodes,
      edges,
      workflowName,
    }
    localStorage.setItem(WORKFLOW_STORAGE_KEY, JSON.stringify(workflowData))
  }

  const loadWorkflowFromStorage = () => {
    try {
      const stored = localStorage.getItem(WORKFLOW_STORAGE_KEY)
      if (stored) {
        const workflowData = JSON.parse(stored)
        if (workflowData.nodes) setNodes(workflowData.nodes)
        if (workflowData.edges) {
          // Ensure all edges have arrow markers
          const edgesWithMarkers = workflowData.edges.map((edge: Edge) => ({
            ...edge,
            markerEnd: {
              type: MarkerType.ArrowClosed,
              width: 20,
              height: 20,
              color: '#000000',
            },
            style: {
              strokeWidth: 2,
              stroke: '#000000',
            },
          }))
          setEdges(edgesWithMarkers)
        }
        if (workflowData.workflowName) setWorkflowName(workflowData.workflowName)
      }
    } catch (error) {
      console.error('Failed to load workflow from storage:', error)
    }
  }

  const loadAvailableBlocks = async () => {
    try {
      const data = await api.getBlocks()
      setAvailableBlocks(data.blocks)
    } catch (error) {
      console.error('Failed to load blocks:', error)
    }
  }

  const refreshBlocks = async () => {
    await loadAvailableBlocks()
  }

  const onConnect = useCallback(
    (params: Connection) => {
      const newEdge = {
        ...params,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 20,
          height: 20,
        },
        style: {
          strokeWidth: 2,
          stroke: '#000000',
        },
        animated: false,
      }
      setEdges((eds) => addEdge(newEdge, eds))
    },
    [setEdges]
  )

  const addBlock = (blockType: string, position?: { x: number; y: number }) => {
    const block = availableBlocks.find((b) => b.type === blockType)
    if (!block) return

    const newNode: Node = {
      id: `block-${Date.now()}`,
      type: 'block',
      position: position || {
        x: Math.random() * 400 + 100,
        y: Math.random() * 400 + 100,
      },
      data: {
        label: block.name,
        type: block.type,
        description: block.description,
        parameters: {},
        parameterSchema: block.parameters,
      },
    }

    setNodes((nds) => [...nds, newNode])
  }

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'move'
  }, [])

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault()

      const blockType = event.dataTransfer.getData('application/reactflow')
      if (!blockType || !reactFlowInstance.current) {
        return
      }

      const position = reactFlowInstance.current.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      })

      addBlock(blockType, position)
    },
    [availableBlocks]
  )

  const onDragStart = (event: React.DragEvent, blockType: string) => {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.setData('application/reactflow', blockType)
  }

  const updateNodeParameters = (nodeId: string, parameters: Record<string, any>) => {
    setNodes((nds) =>
      nds.map((node) =>
        node.id === nodeId
          ? { ...node, data: { ...node.data, parameters } }
          : node
      )
    )
  }

  const validateWorkflow = (): string | null => {
    if (nodes.length === 0) {
      return 'Workflow must contain at least one block'
    }

    // Check if there's exactly one read_csv block
    const readCsvNodes = nodes.filter((n) => n.data.type === 'read_csv')
    if (readCsvNodes.length === 0) {
      return 'Workflow must start with a Read CSV block'
    }
    if (readCsvNodes.length > 1) {
      return 'Workflow can only contain one Read CSV block'
    }

    // Check if read_csv block has no incoming edges (making it the start)
    const readCsvNode = readCsvNodes[0]
    const hasIncomingEdges = edges.some(edge => edge.target === readCsvNode.id)
    if (hasIncomingEdges) {
      return 'Read CSV block must be the starting block (no incoming connections)'
    }

    // Check if there's exactly one save_csv block
    const saveCsvNodes = nodes.filter((n) => n.data.type === 'save_csv')
    if (saveCsvNodes.length === 0) {
      return 'Workflow must end with a Save CSV block'
    }
    if (saveCsvNodes.length > 1) {
      return 'Workflow can only contain one Save CSV block'
    }

    // Check if save_csv block has no outgoing edges (making it the end)
    const saveCsvNode = saveCsvNodes[0]
    const hasOutgoingEdges = edges.some(edge => edge.source === saveCsvNode.id)
    if (hasOutgoingEdges) {
      return 'Save CSV block must be the ending block (no outgoing connections)'
    }

    // Check for tree structures (nodes with multiple outgoing edges)
    const outgoingEdgesCount = new Map<string, number>()
    edges.forEach(edge => {
      outgoingEdgesCount.set(edge.source, (outgoingEdgesCount.get(edge.source) || 0) + 1)
    })
    
    // Find any node with multiple children (tree structure)
    for (const [nodeId, count] of outgoingEdgesCount.entries()) {
      if (count > 1) {
        const node = nodes.find(n => n.id === nodeId)
        const nodeType = node?.data.type || 'unknown'
        const nodeTypeName = nodeType.replace(/_/g, ' ').replace(/\b\w/g, (l: string) => l.toUpperCase())
        return `Tree structures are not supported. The "${nodeTypeName}" block has ${count} outgoing connections, which creates a branching workflow. Workflows must be linear sequences (e.g., Read CSV → Filter → Save CSV). Please arrange your blocks in a straight line without branching.`
      }
    }

    // Check if all nodes are connected in a single workflow graph
    const nodeIds = new Set(nodes.map((n) => n.id))
    const connectedNodes = new Set<string>()
    edges.forEach((edge) => {
      connectedNodes.add(edge.source)
      connectedNodes.add(edge.target)
    })

    // Build adjacency list to find connected components
    const adjacencyList = new Map<string, string[]>()
    nodes.forEach(node => {
      adjacencyList.set(node.id, [])
    })
    edges.forEach(edge => {
      adjacencyList.get(edge.source)?.push(edge.target)
      adjacencyList.get(edge.target)?.push(edge.source)
    })

    // Find all connected components using BFS
    const visited = new Set<string>()
    const connectedComponents: string[][] = []
    
    const bfs = (startNode: string, component: string[]) => {
      visited.add(startNode)
      component.push(startNode)
      
      const neighbors = adjacencyList.get(startNode) || []
      for (const neighbor of neighbors) {
        if (!visited.has(neighbor)) {
          bfs(neighbor, component)
        }
      }
    }
    
    for (const nodeId of nodes.map(n => n.id)) {
      if (!visited.has(nodeId)) {
        const component: string[] = []
        bfs(nodeId, component)
        connectedComponents.push(component)
      }
    }
    
    // If there's more than one connected component, there are disconnected workflows
    if (connectedComponents.length > 1) {
      return `Workflow contains disconnected components. All blocks must be connected in a single workflow. Found ${connectedComponents.length} separate workflow graphs.`
    }

    // Validate parameters
    for (const node of nodes) {
      const schema = node.data.parameterSchema || {}
      
      // Create a copy of parameters with defaults for validation
      const paramsWithDefaults = { ...node.data.parameters }
      
      // Set default values for specific block types
      if (node.data.type === 'find_email' && !paramsWithDefaults.mode) {
        paramsWithDefaults.mode = 'PROFESSIONAL'
      }
      
      for (const [key, param] of Object.entries(schema)) {
        const value = paramsWithDefaults[key]
        if ((param as any).required) {
          // Check if parameter is missing, empty, null, or undefined
          if (value === null || value === undefined || 
              (typeof value === 'string' && value.trim() === '') ||
              (typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0) ||
              (Array.isArray(value) && value.length === 0)) {
            return `Block "${node.data.label}" is missing required parameter: ${key}`
          }
        }
      }
    }

    return null
  }

  
  const executeWorkflow = async () => {
    const error = validateWorkflow()
    if (error) {
      alert(error)
      return
    }

    // Build block order from graph
    const blockOrder = buildBlockOrder(nodes, edges)
    if (!blockOrder) {
      alert('Invalid workflow: cannot determine execution order')
      return
    }

    setIsExecuting(true)
    try {
      const blocks: BlockConfig[] = blockOrder.map((nodeId) => {
        const node = nodes.find((n) => n.id === nodeId)!
        
        // Clean up parameters: remove empty strings, null, undefined, empty objects/arrays
        const cleanedParams: Record<string, any> = {}
        for (const [key, value] of Object.entries(node.data.parameters || {})) {
          if (value === null || value === undefined) continue
          if (typeof value === 'string' && value.trim() === '') continue
          if (typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0) continue
          if (Array.isArray(value) && value.length === 0) continue
          cleanedParams[key] = value
          console.log(`Key: ${key}`)
          console.log(`Value: ${value}`)

        }
        
        // Set default values for specific block types
        if (node.data.type === 'find_email' && !cleanedParams.mode) {
          cleanedParams.mode = 'PROFESSIONAL'
        }
        
        return {
          type: node.data.type,
          parameters: cleanedParams,
        }
      })

      const response = await api.executeWorkflow({
        blocks,
        name: workflowName,
      })

      alert(`Workflow started! Job ID: ${response.job_id}`)
      // Could navigate to job monitor here
    } catch (error: any) {
      alert(`Failed to execute workflow: ${error.message}`)
    } finally {
      setIsExecuting(false)
    }
  }

  const buildBlockOrder = (nodes: Node[], edges: Edge[]): string[] | null => {
    // Find the starting node (read_csv)
    const startNode = nodes.find((n) => n.data.type === 'read_csv')
    if (!startNode) return null

    const order: string[] = []
    const visited = new Set<string>()
    const outgoingEdges = new Map<string, string[]>()
    const incomingEdges = new Map<string, string[]>()
    
    edges.forEach((edge) => {
      if (!outgoingEdges.has(edge.source)) {
        outgoingEdges.set(edge.source, [])
      }
      outgoingEdges.get(edge.source)!.push(edge.target)
      
      if (!incomingEdges.has(edge.target)) {
        incomingEdges.set(edge.target, [])
      }
      incomingEdges.get(edge.target)!.push(edge.source)
    })

    const dfs = (nodeId: string) => {
      if (visited.has(nodeId)) return
      visited.add(nodeId)
      order.push(nodeId)

      const targets = outgoingEdges.get(nodeId) || []
      for (const target of targets) {
        dfs(target)
      }
    }

    dfs(startNode.id)

    // Check if we have at least the read_csv node
    if (visited.size === 0) {
      return null
    }

    // Check for cycles in the visited nodes
    const hasCycle = (nodeId: string, visiting: Set<string>, visited: Set<string>): boolean => {
      if (visiting.has(nodeId)) return true
      if (visited.has(nodeId)) return false
      
      visiting.add(nodeId)
      visited.add(nodeId)
      
      const targets = outgoingEdges.get(nodeId) || []
      for (const target of targets) {
        if (hasCycle(target, new Set(visiting), visited)) {
          return true
        }
      }
      
      return false
    }
    
    const cycleVisited = new Set<string>()
    for (const nodeId of order) {
      if (hasCycle(nodeId, new Set<string>(), cycleVisited)) {
        return null
      }
    }

    return order
  }

  return (
    <div className="flex h-full">
      {/* Sidebar */}
      <div className="w-64 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center justify-between mb-2">
            <h2 className="font-semibold text-gray-900">Blocks</h2>
            <button
              onClick={refreshBlocks}
              className="p-1 text-gray-400 hover:text-gray-600 transition-colors"
              title="Refresh blocks"
            >
              <RefreshCw size={16} />
            </button>
          </div>
          <p className="text-xs text-gray-600 mb-4">Drag blocks to canvas or click to add</p>
          
          <div className="space-y-2">
            {availableBlocks.map((block) => (
              <div
                key={block.type}
                draggable
                onDragStart={(e) => onDragStart(e, block.type)}
                onClick={() => addBlock(block.type)}
                className="w-full text-left px-3 py-2 text-sm bg-gray-50 hover:bg-gray-100 rounded border border-gray-200 transition-colors cursor-move"
              >
                <div className="font-medium text-gray-900">{block.name}</div>
                <div className="text-xs text-gray-600 mt-1">{block.description}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="p-4 border-b border-gray-200">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Workflow Name
          </label>
          <input
            type="text"
            value={workflowName}
            onChange={(e) => setWorkflowName(e.target.value)}
            className="w-full px-3 py-2 text-sm text-black border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="My Workflow"
          />
        </div>

        <div className="p-4">
          <button
            onClick={executeWorkflow}
            disabled={isExecuting}
            className="w-full flex items-center justify-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <Play size={16} />
            {isExecuting ? 'Executing...' : 'Execute Workflow'}
          </button>
        </div>
      </div>

      {/* Main Canvas */}
      <div className="flex-1 relative" onDragOver={onDragOver} onDrop={onDrop}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeClick={(_, node) => setSelectedNode(node)}
          onInit={(instance) => (reactFlowInstance.current = instance)}
          nodeTypes={nodeTypes}
          defaultEdgeOptions={{
            markerEnd: {
              type: MarkerType.ArrowClosed,
              width: 20,
              height: 20,
              color: '#000000',
            },
            style: {
              strokeWidth: 2,
              stroke: '#000000',
            },
          }}
          fitView
        >
          <Background />
          <Controls />
          <MiniMap />
        </ReactFlow>
      </div>

      {/* Configuration Panel */}
      {selectedNode && (
        <BlockConfigPanel
          node={selectedNode}
          onClose={() => setSelectedNode(null)}
          onUpdate={(parameters) => updateNodeParameters(selectedNode.id, parameters)}
        />
      )}
    </div>
  )
}

