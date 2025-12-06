"use client";

import { useState, useEffect } from 'react'
import WorkflowBuilder from '@/components/WorkflowBuilder'
import JobMonitor from '@/components/JobMonitor'
import { Tab, TabList, TabPanel, Tabs } from '@/components/Tabs'

export default function Home() {
  return (
    <div className="h-screen w-screen flex flex-col bg-gray-50">
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <h1 className="text-2xl font-bold text-gray-900">Sixtyfour Workflow Engine</h1>
        <p className="text-sm text-gray-600 mt-1">Build and execute data workflows with modular blocks</p>
      </header>
      
      <Tabs className="flex-1 flex flex-col overflow-hidden">
        <TabList className="bg-white border-b border-gray-200 px-6">
          <Tab>Workflow Builder</Tab>
          <Tab>Job Monitor</Tab>
        </TabList>
        
        <TabPanel index={0} className="flex-1 overflow-hidden">
          <WorkflowBuilder />
        </TabPanel>
        
        <TabPanel index={1} className="flex-1 overflow-hidden">
          <JobMonitor />
        </TabPanel>
      </Tabs>
    </div>
  )
}
