import '@testing-library/jest-dom'


// Mock React JSX runtime
jest.mock('react/jsx-runtime', () => ({
  ...jest.requireActual('react/jsx-runtime'),
  jsx: jest.fn(),
  jsxs: jest.fn(),
  Fragment: 'Fragment',
}))

// Mock ReactFlow before any tests run
jest.mock('reactflow', () => {
  const React = require('react')
  return {
    ReactFlow: ({ children }) => React.createElement('div', { 'data-testid': 'react-flow' }, children),
    Background: () => React.createElement('div', { 'data-testid': 'background' }),
    Controls: () => React.createElement('div', { 'data-testid': 'controls' }),
    MiniMap: () => React.createElement('div', { 'data-testid': 'minimap' }),
    useNodesState: (initialNodes = []) => {
      const [nodes, setNodes] = React.useState(initialNodes)
      const onNodesChange = jest.fn()
      return [nodes, setNodes, onNodesChange]
    },
    useEdgesState: (initialEdges = []) => {
      const [edges, setEdges] = React.useState(initialEdges)
      const onEdgesChange = jest.fn()
      return [edges, setEdges, onEdgesChange]
    },
    addEdge: jest.fn(),
    MarkerType: { ArrowClosed: 'arrowclosed' }
  }
})

// Mock IntersectionObserver
global.IntersectionObserver = class IntersectionObserver {
  constructor() {}
  disconnect() {}
  observe() {}
  unobserve() {}
}

// Mock ResizeObserver
global.ResizeObserver = class ResizeObserver {
  constructor() {}
  disconnect() {}
  observe() {}
  unobserve() {}
}

// Mock window.matchMedia
Object.defineProperty(window, 'matchMedia', {
  writable: true,
  value: jest.fn().mockImplementation(query => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: jest.fn(), // deprecated
    removeListener: jest.fn(), // deprecated
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
    dispatchEvent: jest.fn(),
  })),
})

// Mock localStorage
const localStorageMock = {
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
  clear: jest.fn(),
}
global.localStorage = localStorageMock

// Mock console methods to reduce test noise
global.console = {
  ...console,
  warn: jest.fn(),
  error: jest.fn(),
}

// Mock alert
global.alert = jest.fn()

// Mock requestAnimationFrame
global.requestAnimationFrame = cb => setTimeout(cb, 0)

// Mock cancelAnimationFrame
global.cancelAnimationFrame = jest.fn()
