import { useState, useEffect } from 'react'
import { Node } from 'reactflow'
import { X } from 'lucide-react'

interface BlockConfigPanelProps {
  node: Node
  onClose: () => void
  onUpdate: (parameters: Record<string, any>) => void
}

export default function BlockConfigPanel({ node, onClose, onUpdate }: BlockConfigPanelProps) {
  const [parameters, setParameters] = useState<Record<string, any>>(node.data.parameters || {})
  const schema = node.data.parameterSchema || {}

  useEffect(() => {
    setParameters(node.data.parameters || {})
  }, [node])

  const handleChange = (key: string, value: any) => {
    const newParameters = { ...parameters, [key]: value }
    setParameters(newParameters)
    onUpdate(newParameters)
  }

  const renderInput = (key: string, param: any) => {
    const value = parameters[key] || ''
    const isRequired = param.required

    // Special handling for struct parameter (object type)
    if (param.type === 'object' && key === 'struct') {
      const jsonValue = typeof value === 'object' ? JSON.stringify(value, null, 2) : (value || '{}')
      return (
        <textarea
          value={jsonValue}
          onChange={(e) => {
            try {
              const parsed = e.target.value.trim() ? JSON.parse(e.target.value) : {}
              handleChange(key, parsed)
            } catch (err) {
              // Invalid JSON, but allow user to keep typing
              handleChange(key, e.target.value)
            }
          }}
          placeholder={`{"email": "The individual's email", "phone": "The individual's phone number"}`}
          rows={6}
          className="w-full px-3 py-2 text-black text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 font-mono"
        />
      )
    }

    // Special handling for mode parameter (dropdown)
    if (key === 'mode' && param.type === 'string') {
      return (
        <select
          value={value || 'PROFESSIONAL'}
          onChange={(e) => handleChange(key, e.target.value)}
          className="w-full px-3 py-2 text-black text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          <option value="PROFESSIONAL">PROFESSIONAL (Company emails)</option>
          <option value="PERSONAL">PERSONAL (Personal emails)</option>
        </select>
      )
    }

    if (param.type === 'array') {
      // For array types, show a comma-separated input
      return (
        <input
          type="text"
          value={Array.isArray(value) ? value.join(', ') : value}
          onChange={(e) => {
            const arrayValue = e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
            handleChange(key, arrayValue)
          }}
          placeholder={param.description || `Enter ${key} (comma-separated)`}
          className="w-full px-3 py-2 text-black text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      )
    }

    // TODO: add configuration for enrich_company block

    if (param.type === 'string') {
      return (
        <input
          type="text"
          value={value}
          onChange={(e) => handleChange(key, e.target.value)}
          placeholder={param.description || `Enter ${key}`}
          required={isRequired}
          className="w-full px-3 py-2 text-black text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      )
    }

    return (
      <input
        type="text"
        value={value}
        onChange={(e) => handleChange(key, e.target.value)}
        placeholder={param.description || `Enter ${key}`}
        required={isRequired}
        className="w-full px-3 py-2 text-black text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
    )
  }

  return (
    <div className="w-80 bg-white border-l border-gray-200 flex flex-col h-full">
      <div className="p-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="font-semibold text-gray-900">Configure Block</h3>
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600"
        >
          <X size={20} />
        </button>
      </div>

      <div className="p-4 flex-1 overflow-y-auto">
        <div className="mb-4">
          <div className="font-medium text-gray-900">{node.data.label}</div>
          <div className="text-sm text-gray-600 mt-1">{node.data.description}</div>
        </div>

        <div className="space-y-4">
          {Object.entries(schema).map(([key, param]: [string, any]) => (
            <div key={key}>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                {key}
                {param.required && <span className="text-red-500 ml-1">*</span>}
              </label>
              {renderInput(key, param)}
              {param.description && (
                <p className="text-xs text-gray-500 mt-1 whitespace-pre-line">{param.description}</p>
              )}
            </div>
          ))}

          {Object.keys(schema).length === 0 && (
            <p className="text-sm text-gray-500">This block has no configurable parameters.</p>
          )}
        </div>
      </div>
    </div>
  )
}

