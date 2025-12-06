import { memo } from 'react'
import { Handle, Position, NodeProps } from 'reactflow'

const BlockNode = ({ data }: NodeProps) => {
  const getBlockColor = (type: string) => {
    const colors: Record<string, string> = {
      read_csv: 'bg-green-500',
      enrich_lead: 'bg-blue-500',
      enrich_company: 'bg-orange-500',
      find_email: 'bg-purple-500',
      filter: 'bg-yellow-500',
      save_csv: 'bg-red-500',
    }
    return colors[type] || 'bg-gray-500'
  }

  return (
    <div className={`px-4 py-3 rounded-lg shadow-md border-2 border-white ${getBlockColor(data.type)} text-white min-w-[150px] relative`}>
      <div className="absolute -top-6 left-1/2 transform -translate-x-1/2 flex flex-col items-center gap-1">
        <Handle 
          type="target" 
          position={Position.Top} 
          className="w-3 h-3 !bg-gray-500 !border-2 !border-white relative z-10" 
        />
        <span className="text-[10px] font-medium bg-gray-500 px-1.5 py-0.5 rounded whitespace-nowrap shadow-sm">
          In
        </span>
      </div>
      <div className="font-semibold text-sm">{data.label}</div>
      {data.description && (
        <div className="text-xs mt-1 opacity-90">{data.description}</div>
      )}
      <div className="absolute -bottom-6 left-1/2 transform -translate-x-1/2 flex flex-col items-center gap-1">
        <span className="text-[10px] font-medium bg-black px-1.5 py-0.5 rounded whitespace-nowrap shadow-sm">
          Out
        </span>
        <Handle 
          type="source" 
          position={Position.Bottom} 
          className="w-3 h-3 !bg-black !border-2 !border-white relative z-10" 
        />
      </div>
    </div>
  )
}

export default memo(BlockNode)

