import React, { createContext, useContext, useState, ReactNode } from 'react'

interface TabsContextType {
  activeTab: number
  setActiveTab: (index: number) => void
}

const TabsContext = createContext<TabsContextType | undefined>(undefined)

export function Tabs({ children, className = '' }: { children: ReactNode; className?: string }) {
  const [activeTab, setActiveTab] = useState(0)
  
  return (
    <TabsContext.Provider value={{ activeTab, setActiveTab }}>
      <div className={className}>
        {children}
      </div>
    </TabsContext.Provider>
  )
}

export function TabList({ children, className = '' }: { children: ReactNode; className?: string }) {
  const { activeTab, setActiveTab } = useContext(TabsContext)!
  
  return (
    <div className={`flex space-x-1 ${className}`}>
      {React.Children.map(children, (child, index) => {
        if (React.isValidElement(child) && child.type === Tab) {
          return React.cloneElement(child, { 
            isActive: activeTab === index,
            onClick: () => setActiveTab(index)
          } as any)
        }
        return child
      })}
    </div>
  )
}

export function Tab({ 
  children, 
  isActive, 
  onClick
}: { 
  children: ReactNode
  isActive?: boolean
  onClick?: () => void
}) {
  return (
    <button
      onClick={onClick}
      className={`px-4 py-2 text-sm font-medium transition-colors ${
        isActive
          ? 'text-blue-600 border-b-2 border-blue-600'
          : 'text-gray-600 hover:text-gray-900'
      }`}
    >
      {children}
    </button>
  )
}

export function TabPanel({ 
  children, 
  className = '',
  index 
}: { 
  children: ReactNode
  className?: string
  index: number
}) {
  const { activeTab } = useContext(TabsContext)!
  
  if (index !== activeTab) {
    return null
  }
  
  return <div className={className}>{children}</div>
}

