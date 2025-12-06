import { memo } from 'react'
import { Handle, Position, NodeProps } from 'reactflow'

const BlockNode = ({ data }: NodeProps) => {
  const colors: Record<string, string> = {
    read_csv: 'bg-green-500',
    enrich_lead: 'bg-blue-500',
    enrich_company: 'bg-orange-500',
    find_email: 'bg-purple-500',
    filter: 'bg-yellow-500',
    save_csv: 'bg-red-500',
  }

  const color = colors[data.type] || 'bg-gray-500'

  return (
    <div
      className={`px-4 py-3 rounded-lg shadow-md border-2 border-white ${color} text-white min-w-[150px] relative`}
    >
      {/* IN PORT */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 flex flex-col items-center">
        <Handle
          type="target"
          position={Position.Top}
          className="absolute"
          style={{
            width: 24,
            height: 24,
            background: 'transparent',
            border: 'none',
            borderRadius: '50%',
            top: 0,
            left: '50%',
            transform: 'translate(-50%, -50%)',
            zIndex: 5,
          }}
        >
          <span className="mt-3 text-[10px] bg-gray-700 px-1.5 py-0.5 rounded shadow-sm">
            In
          </span>
        </Handle>
      </div>

      {/* CONTENT */}
      <div className="font-semibold text-sm">{data.label}</div>
      {data.description && (
        <div className="text-xs mt-1 opacity-90">{data.description}</div>
      )}

      {/* OUT PORT */}
      <div className="absolute bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2 flex flex-col items-center">



        <Handle
          type="source"
          position={Position.Bottom}
          className="absolute"
          style={{
            width: 24,
            height: 24,
            background: 'transparent',
            border: 'none',
            borderRadius: '50%',
            bottom: 0,
            left: '50%',
            transform: 'translate(-50%, 50%)',
            zIndex: 5,
          }}
        >
          <span className="mb-3 text-[10px] bg-black px-1.5 py-0.5 rounded shadow-sm">
            Out
          </span>
        </Handle>

      </div>
    </div>
  )
}

export default memo(BlockNode)
