import { useState, useCallback, useEffect, useRef } from 'react'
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

    // Check if there's a read_csv block
    const hasReadCSV = nodes.some((n) => n.data.type === 'read_csv')
    if (!hasReadCSV) {
      return 'Workflow must start with a Read CSV block'
    }

    // Check if nodes are connected
    // do they really tho? What if one workflow had two streams of csv to then be joined and filtered?
    // For the sake of simplicity, it must be connected
    const nodeIds = new Set(nodes.map((n) => n.id))
    const connectedNodes = new Set<string>()
    edges.forEach((edge) => {
      connectedNodes.add(edge.source)
      connectedNodes.add(edge.target)
    })

    // All nodes should be connected (except isolated read_csv)
    const isolatedNodes = Array.from(nodeIds).filter((id) => !connectedNodes.has(id))
    if (isolatedNodes.length > 1) {
      return 'All blocks must be connected in a single workflow'
    }

    // Validate parameters
    for (const node of nodes) {
      const schema = node.data.parameterSchema || {}
      for (const [key, param] of Object.entries(schema)) {
        if ((param as any).required && !node.data.parameters[key]) {
          return `Block "${node.data.label}" is missing required parameter: ${key}`
        }
      }
    }

    return null
  }

  const getEmptyBlockWarnings = (): string[] => {
    const warnings: string[] = []
    
    for (const node of nodes) {
      const params = node.data.parameters || {}
      
      if (node.data.type === 'enrich_lead') {
        const struct = params.struct
        if (!struct || (typeof struct === 'object' && Object.keys(struct).length === 0)) {
          warnings.push(
            `Enrich Lead block is empty - using default struct:
              {
                "name": "The individual's full name",
                "email": "The individual's email address",
                "phone": "The individual's phone number",
                "company": "The company the individual is associated with",
                "title": "The individual's job title",
                "linkedin": "LinkedIn URL for the person",
                "website": "Company website URL",
                "location": "The individual's location and/or company location",
                "industry": "Industry the person operates in"
              }`
          );
        }

      }
      
      if (node.data.type === 'filter') {
        const condition = params.condition
        if (!condition || (typeof condition === 'string' && condition.trim() === '')) {
          warnings.push('Filter block has no condition - the filter step will be skipped')
        }
      }
      
      if (node.data.type === 'save_csv') {
        const filePath = params.file_path
        if (!filePath || (typeof filePath === 'string' && filePath.trim() === '')) {
          warnings.push('Save CSV block has no file path - the file will save to default data directory')
        }
      }
    }
    
    return warnings
  }

  const executeWorkflow = async () => {
    const error = validateWorkflow()
    if (error) {
      alert(error)
      return
    }

    // Check for empty block warnings
    const warnings = getEmptyBlockWarnings()
    if (warnings.length > 0) {
      const warningMessage = warnings.join('\n\n')
      const confirmed = window.confirm(
        `Warning:\n\n${warningMessage}\n\nDo you want to continue with execution?`
      )
      if (!confirmed) {
        return
      }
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
    
    edges.forEach((edge) => {
      if (!outgoingEdges.has(edge.source)) {
        outgoingEdges.set(edge.source, [])
      }
      outgoingEdges.get(edge.source)!.push(edge.target)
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

    // Check if all nodes are included
    if (visited.size !== nodes.length) {
      return null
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

