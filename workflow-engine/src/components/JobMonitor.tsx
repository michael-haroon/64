import { useState, useEffect } from 'react'
import { api, JobResponse } from '@/lib/api'
import { RefreshCw, CheckCircle, XCircle, Clock, Loader, X } from 'lucide-react'

// Helper function to format duration
const formatDuration = (ms: number): string => {
  if (ms < 1000) return `${ms}ms`
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`
  const minutes = Math.floor(ms / 60000)
  const seconds = Math.floor((ms % 60000) / 1000)
  return `${minutes}m ${seconds}s`
}

// Helper function to calculate elapsed time
const getElapsedTime = (startTime: string | undefined, endTime?: string | undefined): number | null => {
  if (!startTime) return null
  const start = new Date(startTime).getTime()
  const end = endTime ? new Date(endTime).getTime() : Date.now()
  return end - start
}

interface Job {
  job_id: string
  name: string
  status: string
  progress: number
  created_at: string
}

export default function JobMonitor() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [selectedJob, setSelectedJob] = useState<JobResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [elapsedTime, setElapsedTime] = useState<number | null>(null)

  useEffect(() => {
    loadJobs()
    const interval = setInterval(loadJobs, 2000) // Poll every 2 seconds
    return () => clearInterval(interval)
  }, [])

  // Update elapsed time in real-time for running jobs
  useEffect(() => {
    if (selectedJob && selectedJob.status === 'running' && selectedJob.started_at) {
      const updateElapsed = () => {
        const elapsed = getElapsedTime(selectedJob.started_at)
        setElapsedTime(elapsed)
      }
      updateElapsed()
      const interval = setInterval(updateElapsed, 1000)
      return () => clearInterval(interval)
    } else {
      setElapsedTime(null)
    }
  }, [selectedJob?.status, selectedJob?.started_at])

// Poll selected job status
  useEffect(() => {
    // 1. Safety checks: If no job, or job is already finished, do nothing.
    if (!selectedJob) return

    const isFinished = ['completed', 'failed', 'success', 'failure'].includes(selectedJob.status)
    if (isFinished) return

    // 2. Start Polling
    const interval = setInterval(async () => {
      try {
        const updated = await api.getJobStatus(selectedJob.job_id)
        
        // Update the view
        // We use a functional update to ensure we don't overwrite if the user switched jobs really fast
        setSelectedJob(current => (current?.job_id === updated.job_id ? updated : current))
        
        // 3. Check for completion inside the poll
        if (['completed', 'failed', 'success', 'failure'].includes(updated.status)) {
          clearInterval(interval) // Stop polling this specific job
          
          // Refresh the sidebar list so the status icon updates there too
          loadJobs() 
        }
      } catch (error) {
        console.error('Failed to poll job status:', error)
      }
    }, 1000)

    // 4. Cleanup: This runs automatically when you switch to a different job 
    // or unmount the component.
    return () => clearInterval(interval)
    
  }, [selectedJob?.job_id, selectedJob?.status])
  
  const loadJobs = async () => {
    try {
      const data = await api.listJobs()
      setJobs(data.jobs.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()))
      return data.jobs
    } catch (error) {
      console.error('Failed to load jobs:', error)
      return []
    } finally {
      setLoading(false)
    }
  }

  const selectJob = async (jobId: string) => {
    try {
      // Immediately show loading state if we have a previous selection
      if (selectedJob?.job_id !== jobId) {
        setSelectedJob(null)
      }
      const job = await api.getJobStatus(jobId)
      setSelectedJob(job)
      // Reset elapsed time when selecting a new job
      if (job.status === 'running' && job.started_at) {
        const elapsed = getElapsedTime(job.started_at)
        setElapsedTime(elapsed)
      } else {
        setElapsedTime(null)
      }
    } catch (error) {
      console.error('Failed to load job details:', error)
      // Show error state
      setSelectedJob(null)
    }
  }

  const cancelJob = async (jobId: string) => {
    try {
      await api.cancelJob(jobId)
      // Refresh the jobs list to show updated status
      await loadJobs()
      // If the cancelled job was selected, refresh its details
      if (selectedJob?.job_id === jobId) {
        await selectJob(jobId)
      }
    } catch (error) {
      console.error('Failed to cancel job:', error)
      // You might want to show an error toast here
    }
  }

  const canCancelJob = (status: string) => {
    return ['pending', 'running'].includes(status)
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
      case 'success':  // Handle backend SUCCESS status
        return <CheckCircle className="text-green-500" size={20} />
      case 'failed':
      case 'failure':  // Handle backend FAILURE status
        return <XCircle className="text-red-500" size={20} />
      case 'running':
        return <Loader className="text-blue-500 animate-spin" size={20} />
      default:
        return <Clock className="text-gray-500" size={20} />
    }
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
      case 'success':  // Handle backend SUCCESS status
        return 'bg-green-100 text-green-800'
      case 'failed':
      case 'failure':  // Handle backend FAILURE status
        return 'bg-red-100 text-red-800'
      case 'running':
        return 'bg-blue-100 text-blue-800'
      default:
        return 'bg-gray-100 text-gray-800'
    }
  }

  // Get total number of blocks
  const getTotalBlocks = (job: JobResponse): number => {
    // Use total_blocks from backend if available
    if (job.total_blocks !== null && job.total_blocks !== undefined) {
      return job.total_blocks
    }
    // Fallback: estimate from intermediate results
    if (job.intermediate_results && job.intermediate_results.length > 0) {
      const maxIndex = Math.max(...job.intermediate_results.map(r => r.block_index))
      // If currently running, we might be on the next block
      if (job.current_block_index !== null && job.current_block_index !== undefined) {
        return Math.max(maxIndex + 1, job.current_block_index + 1)
      }
      return maxIndex + 1
    }
    // Last resort: estimate from progress (rough estimate)
    if (job.progress > 0) {
      return Math.ceil(100 / job.progress)
    }
    return 0
  }

  // Get current step info
  const getCurrentStepInfo = (job: JobResponse): string | null => {
    if (job.status === 'completed' || job.status === 'failed') {
      const totalBlocks = getTotalBlocks(job)
      if (totalBlocks > 0) {
        return `Completed ${totalBlocks} step${totalBlocks !== 1 ? 's' : ''}`
      }
      return null
    }
    if (job.current_block && job.current_block_index !== null && job.current_block_index !== undefined) {
      const totalBlocks = getTotalBlocks(job)
      const currentStep = job.current_block_index + 1
      return `Step ${currentStep}${totalBlocks > 0 ? ` of ${totalBlocks}` : ''}: ${job.current_block}`
    }
    if (job.status === 'pending') {
      return 'Waiting to start...'
    }
    return null
  }

  return (
    <div className="flex h-full">
      {/* Jobs List */}
      <div className="w-80 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200 flex items-center justify-between">
          <h2 className="font-semibold text-gray-900">Jobs</h2>
          <button
            onClick={loadJobs}
            className="p-2 text-gray-400 hover:text-gray-600 transition-colors"
          >
            <RefreshCw size={18} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto">
          {loading ? (
            <div className="p-4 text-center text-gray-500">Loading...</div>
          ) : jobs.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No jobs yet</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {jobs.map((job) => (
                <div
                  key={job.job_id}
                  onClick={() => selectJob(job.job_id)}
                  className={`w-full text-left p-4 hover:bg-gray-50 transition-colors cursor-pointer ${
                    selectedJob?.job_id === job.job_id ? 'bg-blue-50' : ''
                  }`}
                >
                  <div className="flex items-start justify-between mb-2">
                    <div className="font-medium text-gray-900 truncate">{job.name}</div>
                    <div className="flex items-center gap-2">
                      {getStatusIcon(job.status)}
                      {canCancelJob(job.status) && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation()
                            cancelJob(job.job_id)
                          }}
                          className="p-1 text-red-600 hover:text-red-800 hover:bg-red-50 rounded transition-colors"
                          title="Cancel this job"
                        >
                          <X size={16} />
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="text-xs text-gray-600 mb-2">
                    {new Date(job.created_at).toLocaleString()}
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex-1 bg-gray-200 rounded-full h-2">
                      <div
                        className={`h-2 rounded-full transition-all ${
                          job.status === 'failed' || job.status === 'failure' 
                            ? 'bg-red-600' 
                            : 'bg-blue-600'
                        }`}
                        style={{ width: `${job.progress}%` }}
                      />
                    </div>
                    <span className="text-xs text-gray-600">{Math.round(job.progress)}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Job Details */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {selectedJob ? (
          <>
            <div className="p-6 border-b border-gray-200 bg-white">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">Job Details</h2>
                <div className="flex items-center gap-3">
                  <span
                    className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(
                      selectedJob.status
                    )}`}
                  >
                    {selectedJob.status}
                  </span>
                  {canCancelJob(selectedJob.status) && (
                    <button
                      onClick={() => cancelJob(selectedJob.job_id)}
                      className="inline-flex items-center gap-2 px-3 py-1 bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors text-sm font-medium"
                      title="Cancel this job"
                    >
                      <X size={16} />
                      Cancel
                    </button>
                  )}
                </div>
              </div>

              {/* Current Step - Prominently displayed */}
              {getCurrentStepInfo(selectedJob) && (
                <div className="mb-4 p-3 bg-blue-50 border border-blue-200 rounded-md">
                  <div className="flex items-center gap-2">
                    {selectedJob.status === 'running' && (
                      <Loader className="text-blue-600 animate-spin" size={16} />
                    )}
                    <div className="text-sm font-semibold text-blue-900">
                      {getCurrentStepInfo(selectedJob)}
                    </div>
                  </div>
                </div>
              )}

              {/* Timing Information */}
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <div className="text-sm text-gray-600">Time Elapsed</div>
                  <div className="text-sm font-medium text-gray-900">
                    {(() => {
                      if (selectedJob.status === 'running' && elapsedTime !== null) {
                        return formatDuration(elapsedTime)
                      }
                      const elapsed = getElapsedTime(selectedJob.started_at, selectedJob.completed_at || selectedJob.failed_at)
                      return elapsed !== null ? formatDuration(elapsed) : selectedJob.started_at ? 'Calculating...' : 'Not started'
                    })()}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <div className="text-sm text-gray-600">Job ID</div>
                  <div className="text-sm font-mono text-gray-900">{selectedJob.job_id}</div>
                </div>
                <div>
                  <div className="text-sm text-gray-600">Progress</div>
                  <div className="flex items-center gap-2">
                    <div className="flex-1 bg-gray-200 rounded-full h-2">
                      <div
                        className={`h-2 rounded-full transition-all ${
                          selectedJob.status === 'failed' || selectedJob.status === 'failure' 
                            ? 'bg-red-600' 
                            : 'bg-blue-600'
                        }`}
                        style={{ width: `${selectedJob.progress}%` }}
                      />
                    </div>
                    <span className="text-sm text-gray-900">{Math.round(selectedJob.progress)}%</span>
                  </div>
                </div>
              </div>

              {/* Error - Always shown if present, prominently displayed */}
              {selectedJob.error && (
                <div className="mb-4 p-4 bg-red-50 border-2 border-red-300 rounded-md">
                  <div className="flex items-center gap-2 mb-2">
                    <XCircle className="text-red-600" size={20} />
                    <div className="text-sm font-semibold text-red-800">Job Failed</div>
                  </div>
                  <div className="text-sm text-red-700 whitespace-pre-wrap font-mono bg-red-100 p-2 rounded border border-red-200">
                    {selectedJob.error}
                  </div>
                  {selectedJob.failed_at && (
                    <div className="text-xs text-red-600 mt-2">
                      Failed at: {new Date(selectedJob.failed_at).toLocaleString()}
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="flex-1 p-6 overflow-y-auto">
              {/* Final Results Location - Show prominently when completed */}
              {selectedJob.status === 'completed' && (
                <div className="mb-6 p-4 bg-green-50 border border-green-200 rounded-lg">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-lg font-semibold text-green-900">Final Results</h3>
                    <CheckCircle className="text-green-600" size={20} />
                  </div>
                  {selectedJob.result_path && (
                    <div className="mt-3">
                      <div className="text-sm text-green-800">
                        <strong>Results saved to:</strong> <code className="bg-green-100 px-2 py-1 rounded">{selectedJob.result_path}</code>
                      </div>
                      <div className="text-xs text-green-600 mt-2">
                        The final CSV file has been saved at the location above. You can find it in the data directory.
                      </div>
                    </div>
                  )}
                  {selectedJob.intermediate_results && selectedJob.intermediate_results.length > 0 && (
                    <div className="mt-3 text-sm text-green-800">
                      Final output: {selectedJob.intermediate_results[selectedJob.intermediate_results.length - 1].row_count} rows
                    </div>
                  )}
                </div>
              )}

              {/* Execution Progress - Show all steps: completed, current, and future */}
              {(selectedJob.blocks && selectedJob.blocks.length > 0) || (selectedJob.intermediate_results && selectedJob.intermediate_results.length > 0) ? (
                <div className="mb-6">
                  <h3 className="text-lg font-semibold text-gray-900 mb-4">Execution Progress</h3>
                  <div className="space-y-4">
                    {selectedJob.blocks?.map((block, blockIdx) => {
                      // Use steps data for completed steps (more reliable than intermediate_results)
                      const stepResult = selectedJob.steps?.find(
                        s => s.step_index === blockIdx && s.status === 'COMPLETED'
                      )
                      // Fallback to intermediate_results for backward compatibility
                      const intermediateResult = selectedJob.intermediate_results?.find(
                        r => r.block_index === blockIdx
                      )
                      
                      const isCompleted = stepResult !== undefined || intermediateResult !== undefined
                      const isCurrent = selectedJob.status === 'running' && 
                        selectedJob.current_block_index === blockIdx
                      const isFuture = !isCompleted && !isCurrent && 
                        blockIdx > (selectedJob.current_block_index || -1) &&
                        (selectedJob.status === 'running' || selectedJob.status === 'pending')
                      const isFailed = selectedJob.status === 'failed' && 
                        selectedJob.current_block_index === blockIdx
                      
                      // Get block name
                      const blockNameMap: Record<string, string> = {
                        'read_csv': 'Read CSV',
                        'enrich_lead': 'Enrich Lead',
                        'find_email': 'Find Email',
                        'filter': 'Filter',
                        'save_csv': 'Save CSV'
                      }
                      const blockName = blockNameMap[block.type] || block.type
                      
                      return (
                        <div
                          key={blockIdx}
                          className={`border rounded-lg p-4 ${
                            isCurrent
                              ? 'border-blue-500 bg-blue-50'
                              : isFailed
                              ? 'border-red-500 bg-red-50'
                              : isCompleted
                              ? 'border-green-500 bg-green-50'
                              : isFuture
                              ? 'border-gray-300 bg-gray-50'
                              : 'border-gray-200 bg-white'
                          }`}
                        >
                          <div className="flex items-center justify-between mb-2">
                            <div className="flex items-center gap-2">
                              {isCurrent && (
                                <Loader className="text-blue-600 animate-spin" size={16} />
                              )}
                              {isCompleted && !isCurrent && (
                                <CheckCircle className="text-green-600" size={16} />
                              )}
                              {isFailed && (
                                <XCircle className="text-red-600" size={16} />
                              )}
                              {isFuture && (
                                <Clock className="text-gray-400" size={16} />
                              )}
                              <span className="font-medium text-gray-900">
                                Step {blockIdx + 1}: {blockName}
                                {isCurrent && (
                                  <span className="ml-2 text-xs text-blue-600 font-normal">(In Progress)</span>
                                )}
                                {isFailed && (
                                  <span className="ml-2 text-xs text-red-600 font-normal">(Failed)</span>
                                )}
                                {isCompleted && !isCurrent && (
                                  <span className="ml-2 text-xs text-green-600 font-normal">(Completed)</span>
                                )}
                                {isFuture && (
                                  <span className="ml-2 text-xs text-gray-500 font-normal">(Pending)</span>
                                )}
                              </span>
                            </div>
                            {isCompleted && (stepResult || intermediateResult) && (
                              <span className="text-sm text-gray-600">
                                {stepResult?.row_count || intermediateResult?.row_count} rows
                              </span>
                            )}
                          </div>
                          
                          {/* Show parameters for future steps */}
                          {isFuture && block.parameters && (() => {
                            // Filter out empty, null, undefined values and empty objects/arrays
                            const validParams = Object.entries(block.parameters).filter(([key, value]) => {
                              if (value === null || value === undefined) return false
                              if (typeof value === 'string' && value.trim() === '') return false
                              if (typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === 0) return false
                              if (Array.isArray(value) && value.length === 0) return false
                              return true
                            })
                            
                            return validParams.length > 0 ? (
                              <div className="text-sm text-gray-600 mb-2">
                                <div className="font-medium mb-1">Parameters:</div>
                                <div className="pl-2 space-y-1">
                                  {validParams.map(([key, value]) => (
                                    <div key={key} className="text-xs">
                                      <span className="font-medium">{key}:</span>{' '}
                                      <span className="text-gray-500">
                                        {typeof value === 'object' ? JSON.stringify(value).substring(0, 50) + '...' : String(value).substring(0, 50)}
                                      </span>
                                    </div>
                                  ))}
                                </div>
                              </div>
                            ) : null
                          })()}
                          
                          {/* Show step data when available - prioritize steps data */}
                          {(stepResult || intermediateResult) && (
                            <>
                              <div className="text-sm text-gray-600 mb-2">
                                Columns: {(stepResult?.columns || intermediateResult?.columns || []).join(', ')}
                              </div>
                              {(stepResult?.sample_data || intermediateResult?.sample_data) && (
                                <div className="mt-3">
                                  <div className="text-xs text-gray-500 mb-1">
                                    Showing {(stepResult?.sample_data || intermediateResult?.sample_data || []).length} of {stepResult?.row_count || intermediateResult?.row_count} rows. Scroll to view all data.
                                  </div>
                                  <div className="max-h-96 overflow-auto border border-gray-200 rounded">
                                    <table className="min-w-full text-xs">
                                      <thead className="bg-gray-50 sticky top-0">
                                        <tr>
                                          {(stepResult?.columns || intermediateResult?.columns || []).map((col) => (
                                            <th 
                                              key={col} 
                                              className="px-3 py-2 text-left font-medium text-gray-700 border-b border-r whitespace-nowrap"
                                            >
                                              {col}
                                            </th>
                                          ))}
                                        </tr>
                                      </thead>
                                      <tbody>
                                        {(stepResult?.sample_data || intermediateResult?.sample_data || []).map((row, rowIdx) => (
                                          <tr key={rowIdx} className="hover:bg-gray-50">
                                            {(stepResult?.columns || intermediateResult?.columns || []).map((col) => (
                                              <td 
                                                key={`${rowIdx}-${col}`} 
                                                className="px-3 py-2 border-b border-r text-gray-600 whitespace-nowrap"
                                                title={String(row[col] || '')}
                                              >
                                                {String(row[col] || '')}
                                              </td>
                                            ))}
                                          </tr>
                                        ))}
                                      </tbody>
                                    </table>
                                  </div>
                                </div>
                              )}
                            </>
                          )}
                          
                          {/* Show current step status only if no data yet */}
                          {isCurrent && !stepResult && !intermediateResult && (
                            <div className="text-sm text-gray-600">
                              Processing... Results will appear here when this step completes.
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                </div>
              ) : (
                <div className="mb-6 p-4 bg-gray-50 border border-gray-200 rounded-lg">
                  <div className="text-sm text-gray-600">
                    {selectedJob.status === 'pending' && 'Job is queued. Steps will appear when execution starts.'}
                    {selectedJob.status === 'running' && 'Waiting for first step to complete...'}
                    {selectedJob.status === 'completed' && 'No execution data available.'}
                    {selectedJob.status === 'failed' && 'Job failed before any steps completed.'}
                  </div>
                </div>
              )}

              {/* Status message - only show if no error and no execution progress shown */}
              {!selectedJob.error && (!selectedJob.blocks || selectedJob.blocks.length === 0) && (
                <div className="text-sm text-gray-600">
                  {selectedJob.status === 'pending' && 'Job is queued and will start soon...'}
                  {selectedJob.status === 'running' && 'Job is currently executing. Steps will appear as execution progresses.'}
                  {selectedJob.status === 'completed' && 'Job completed successfully!'}
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-gray-500">
            Select a job to view details
          </div>
        )}
      </div>
    </div>
  )
}

