# Backend Architecture & Design Analysis

## Table of Contents
1. [Backend Stability](#backend-stability)
2. [State Management](#state-management)
3. [Block Implementation Details](#block-implementation-details)
4. [Scaling Considerations](#scaling-considerations)
5. [Product Decisions & Tradeoffs](#product-decisions--tradeoffs)
6. [Sixtyfour API Analysis](#sixtyfour-api-analysis)

---

## Backend Stability

### Current Reliability Assessment

**Reliability Level: Medium-High** ⚠️

The backend demonstrates good foundational stability but has several areas that need attention for production use:

#### Strengths:
1. **Async/Await Pattern**: Proper use of Python's `asyncio` for non-blocking operations
2. **Error Handling**: Basic try-catch blocks around critical operations
3. **Background Tasks**: Uses FastAPI's `BackgroundTasks` to prevent request timeouts
4. **Timeout Handling**: 15-minute timeout for enrich-lead API calls (matching API documentation)

#### Weaknesses:
1. **In-Memory State**: All job state stored in memory (`self.jobs: Dict[str, WorkflowJob]`) - lost on server restart
2. **No Persistence**: No database or file-based persistence for jobs
3. **No Retry Logic**: API failures are not retried
4. **No Rate Limiting**: Could overwhelm Sixtyfour API with too many concurrent requests
5. **No Job Queue**: Background tasks execute immediately - no queuing system
6. **Single Process**: Cannot scale horizontally without shared state

### Parallelization

**Where it exists:**
- **Location**: `blocks.py` - `EnrichLeadBlock.execute()` and `FindEmailBlock.execute()`
- **Implementation**: Uses `asyncio.gather()` to execute all API calls in parallel

```python
# From EnrichLeadBlock.execute()
tasks = [self.enrich_single_lead(session, row) for _, row in df.iterrows()]
results = await asyncio.gather(*tasks)
```

**What is parallelization:**
Parallelization here means making multiple HTTP requests to the Sixtyfour API simultaneously rather than sequentially. For a CSV with 100 rows, instead of:
- Sequential: Request 1 → wait → Request 2 → wait → ... (takes 100 × request_time)
- Parallel: All 100 requests start together → wait for all → process results (takes ~1 × request_time)

**Limitations:**
- No concurrency limit - could open thousands of connections simultaneously
- No backpressure handling
- All requests share the same timeout (15 minutes)

**Improvement Needed:**
```python
# Better approach with semaphore to limit concurrent requests
semaphore = asyncio.Semaphore(10)  # Max 10 concurrent requests

async def enrich_with_limit(session, row):
    async with semaphore:
        return await self.enrich_single_lead(session, row)
```

### Async Job Handling

**Where it exists:**
- **Location**: `main.py` - `execute_workflow()` endpoint
- **Implementation**: Uses FastAPI's `BackgroundTasks`

```python
@app.post("/api/workflows/execute")
async def execute_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    job = await engine.create_job(request.blocks, request.name)
    background_tasks.add_task(engine._execute_job, job.job_id)
    return JobResponse(...)
```

**What is async job handling:**
Async job handling means the API endpoint returns immediately with a job ID, while the actual work happens in the background. This prevents:
- HTTP request timeouts (workflows can take hours)
- Blocking the API server
- Client disconnection issues

**Current Implementation:**
- ✅ Returns immediately with job ID
- ✅ Executes in background thread
- ❌ No job queue (executes immediately)
- ❌ No priority system
- ❌ No cancellation mechanism
- ❌ No job persistence

**Improvement Needed:**
- Use a proper job queue (Celery, RQ, or similar)
- Add job persistence (database)
- Add job cancellation endpoint
- Add job priority/queuing

### Efficient Execution Management

**Where it exists:**
- **Location**: `workflow_engine.py` - `_execute_job()` method
- **Implementation**: Sequential block execution with progress tracking

**How it's done:**
1. Blocks execute sequentially (one after another)
2. Progress calculated as `(completed_blocks / total_blocks) * 100`
3. Current block tracked in `job.current_block`
4. Intermediate results stored after each block

**Efficiency Analysis:**
- ✅ Sequential execution ensures data dependencies are met
- ✅ Progress tracking allows real-time monitoring
- ✅ Intermediate results enable debugging
- ❌ No block-level parallelization (can't run independent blocks in parallel)
- ❌ No caching of intermediate results
- ❌ No optimization of block order

**Example of Current Flow:**
```
Read CSV → [wait] → Enrich Lead (100 parallel API calls) → [wait] → Filter → [wait] → Save CSV
```

**Potential Optimization:**
If blocks were independent, could run in parallel:
```
Read CSV → [both start] → Enrich Lead ─┐
         └───────────────────────────────→ Merge → Save CSV
         └───────────────────────────────→ Filter ─┘
```

---

## State Management

### Current State Handling

**How well does it handle state transitions?**

**Rating: Moderate** ⚠️

#### State Transitions:
1. **pending → running**: ✅ Handled correctly
2. **running → completed**: ✅ Handled correctly
3. **running → failed**: ✅ Handled correctly (try-catch)
4. **State persistence**: ❌ Not handled (in-memory only)

#### State Storage:
- **Location**: `WorkflowEngine.jobs: Dict[str, WorkflowJob]`
- **Persistence**: None - lost on server restart
- **Concurrency**: Not thread-safe (Python GIL helps but not guaranteed)

#### State Updates:
- Progress updates: ✅ Real-time via `job.progress`
- Current block: ✅ Updated during execution
- Error state: ✅ Captured and stored
- Intermediate results: ✅ Stored after each block

#### Issues:
1. **Race Conditions**: Multiple requests reading/writing job state simultaneously
2. **No State Validation**: Can transition to invalid states
3. **No State History**: Can't see how state changed over time
4. **Memory Leaks**: Completed jobs never cleaned up

### How to Implement `enrich_company` Endpoint

**Current Pattern Analysis:**
The `enrich_lead` block follows this pattern:
1. Extract data from DataFrame row
2. Build API request payload
3. Make async HTTP request
4. Parse response and merge into DataFrame

**Implementation for `enrich_company`:**

```python
class EnrichCompanyBlock(Block):
    """Enrich company data using Sixtyfour API"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.ENRICH_COMPANY, parameters)
        self.api_key = os.getenv("SIXTYFOUR_API_KEY")
        self.api_base_url = os.getenv("SIXTYFOUR_API_BASE_URL", "https://api.sixtyfour.ai")
        self.struct = self.parameters.get("struct", {})
    
    def _build_company_info(self, row: pd.Series) -> Dict[str, Any]:
        """Build company_info object from dataframe row"""
        company_info = {}
        
        # Map common column names to company_info fields
        if "company" in row.index and pd.notna(row["company"]):
            company_info["company"] = str(row["company"])
        if "company_domain" in row.index and pd.notna(row["company_domain"]):
            company_info["domain"] = str(row["company_domain"])
        elif "domain" in row.index and pd.notna(row["domain"]):
            company_info["domain"] = str(row["domain"])
        if "company_location" in row.index and pd.notna(row["company_location"]):
            company_info["location"] = str(row["company_location"])
        if "website" in row.index and pd.notna(row["website"]):
            company_info["website"] = str(row["website"])
        
        return company_info
    
    def _build_struct(self) -> Dict[str, Any]:
        """Build struct object for API request"""
        if isinstance(self.struct, dict) and self.struct:
            return self.struct
        
        # Default struct for company enrichment
        return {
            "employee_count": "Number of employees",
            "revenue": "Annual revenue",
            "industry": "Primary industry",
            "founded_year": "Year company was founded",
            "headquarters": "Headquarters location",
            "technologies": "Technologies used by the company"
        }
    
    async def enrich_single_company(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Enrich a single company"""
        url = f"{self.api_base_url}/enrich-company"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        company_info = self._build_company_info(row)
        struct = self._build_struct()
        
        payload = {
            "company_info": company_info,
            "struct": struct
        }
        
        if "research_plan" in self.parameters:
            payload["research_plan"] = self.parameters["research_plan"]
        
        try:
            timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
            async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    error_text = await response.text()
                    return {"error": f"API error: {response.status} - {error_text}"}
        except asyncio.TimeoutError:
            return {"error": "Request timeout"}
        except Exception as e:
            return {"error": str(e)}
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("Dataframe is required for Enrich Company block")
        
        if not self.api_key:
            raise ValueError("SIXTYFOUR_API_KEY environment variable is not set")
        
        result_df = df.copy()
        
        async with aiohttp.ClientSession() as session:
            tasks = [self.enrich_single_company(session, row) for _, row in df.iterrows()]
            results = await asyncio.gather(*tasks)
            
            for idx, result in enumerate(results):
                if "error" not in result:
                    structured_data = result.get("structured_data", {})
                    
                    for key, value in structured_data.items():
                        col_name = f"company_enriched_{key}"
                        if col_name not in result_df.columns:
                            result_df[col_name] = None
                        result_df.at[df.index[idx], col_name] = value
                else:
                    if "company_enrich_error" not in result_df.columns:
                        result_df["company_enrich_error"] = None
                    result_df.at[df.index[idx], "company_enrich_error"] = result["error"]
        
        return result_df
```

**Key Differences from `enrich_lead`:**
- Uses `company_info` instead of `lead_info`
- Column prefix: `company_enriched_` instead of `enriched_`
- Different default struct (company-focused fields)

### Preventing Incompatible Block Chaining

**Current State:** ❌ No validation exists

**Problem:** Users can chain incompatible blocks, e.g.:
- `enrich_company` → `enrich_lead` (company data doesn't have lead fields)
- `read_csv` → `save_csv` (no processing blocks)

**Solution: Block Type System**

```python
from enum import Enum
from typing import Set, Optional

class BlockCategory(str, Enum):
    INPUT = "input"      # read_csv
    PROCESS = "process"  # enrich_lead, enrich_company, find_email, filter
    OUTPUT = "output"    # save_csv

class BlockCompatibility:
    """Defines which blocks can connect to which"""
    
    # Define input/output data types
    LEAD_DATA = "lead_data"
    COMPANY_DATA = "company_data"
    GENERIC_DATA = "generic_data"
    
    # Block type -> output data type mapping
    OUTPUT_TYPES = {
        BlockType.READ_CSV: GENERIC_DATA,
        BlockType.ENRICH_LEAD: LEAD_DATA,
        BlockType.ENRICH_COMPANY: COMPANY_DATA,
        BlockType.FIND_EMAIL: LEAD_DATA,  # Works on leads
        BlockType.FILTER: GENERIC_DATA,   # Preserves input type
        BlockType.SAVE_CSV: None,  # Terminal block
    }
    
    # Block type -> acceptable input data types
    INPUT_TYPES = {
        BlockType.READ_CSV: set(),  # No inputs
        BlockType.ENRICH_LEAD: {GENERIC_DATA, LEAD_DATA},
        BlockType.ENRICH_COMPANY: {GENERIC_DATA, COMPANY_DATA},
        BlockType.FIND_EMAIL: {GENERIC_DATA, LEAD_DATA},
        BlockType.FILTER: {GENERIC_DATA, LEAD_DATA, COMPANY_DATA},
        BlockType.SAVE_CSV: {GENERIC_DATA, LEAD_DATA, COMPANY_DATA},
    }
    
    @classmethod
    def can_connect(cls, source_type: BlockType, target_type: BlockType) -> tuple[bool, Optional[str]]:
        """Check if source block can connect to target block"""
        source_output = cls.OUTPUT_TYPES.get(source_type)
        target_inputs = cls.INPUT_TYPES.get(target_type, set())
        
        if source_output is None:
            return False, f"{source_type.value} has no output"
        
        if not target_inputs:
            return False, f"{target_type.value} accepts no inputs"
        
        if source_output not in target_inputs:
            return False, f"{source_type.value} outputs {source_output} but {target_type.value} requires {target_inputs}"
        
        return True, None

# Usage in workflow validation
def validate_workflow(nodes: List[Node], edges: List[Edge]) -> tuple[bool, Optional[str]]:
    """Validate workflow block connections"""
    node_map = {node.id: node for node in nodes}
    
    for edge in edges:
        source_node = node_map.get(edge.source)
        target_node = node_map.get(edge.target)
        
        if not source_node or not target_node:
            continue
        
        source_type = BlockType(source_node.data.type)
        target_type = BlockType(target_node.data.type)
        
        can_connect, error = BlockCompatibility.can_connect(source_type, target_type)
        if not can_connect:
            return False, f"Cannot connect {source_type.value} to {target_type.value}: {error}"
    
    return True, None
```

**Frontend Integration:**
```typescript
// In WorkflowBuilder.tsx
const onConnect = useCallback((params: Connection) => {
  const sourceNode = nodes.find(n => n.id === params.source)
  const targetNode = nodes.find(n => n.id === params.target)
  
  if (sourceNode && targetNode) {
    const canConnect = validateBlockConnection(sourceNode.data.type, targetNode.data.type)
    if (!canConnect) {
      alert(`Cannot connect ${sourceNode.data.label} to ${targetNode.data.label}`)
      return
    }
  }
  
  setEdges((eds) => addEdge(params, eds))
}, [nodes, setEdges])
```

---

## Scaling Considerations

### Scaling to Thousands of Rows

**Current Limitations:**
1. **Memory**: All rows loaded into pandas DataFrame (could be GB for large CSVs)
2. **API Rate Limits**: No rate limiting - could hit Sixtyfour API limits
3. **Concurrent Connections**: No limit on parallel requests
4. **Timeout**: 15-minute timeout per request × thousands = potential issues
5. **Progress Updates**: Polling every second for thousands of jobs = high load

### How to Scale

#### 1. **Chunked Processing**
```python
async def execute_with_chunking(self, job_id: str, chunk_size: int = 100):
    """Process DataFrame in chunks to reduce memory usage"""
    job = self.jobs.get(job_id)
    df = None
    
    for block_config in job.blocks:
        if block_config["type"] == "read_csv":
            # Read CSV in chunks
            df = pd.read_csv(block_config["parameters"]["file_path"], chunksize=chunk_size)
        else:
            # Process each chunk
            chunk_results = []
            async for chunk in df:
                block = create_block(block_config)
                processed_chunk = await block.execute(chunk)
                chunk_results.append(processed_chunk)
            
            # Combine chunks
            df = pd.concat(chunk_results, ignore_index=True)
```

#### 2. **Rate Limiting & Batching**
```python
from asyncio import Semaphore
import time

class RateLimitedBlock:
    def __init__(self, max_concurrent: int = 10, requests_per_second: int = 5):
        self.semaphore = Semaphore(max_concurrent)
        self.rate_limiter = RateLimiter(requests_per_second)
    
    async def execute_with_rate_limit(self, df: pd.DataFrame):
        async with self.semaphore:
            await self.rate_limiter.acquire()
            return await self.enrich_single_lead(session, row)
```

#### 3. **Job Queue System**
```python
# Use Celery or RQ for distributed job processing
from celery import Celery

celery_app = Celery('workflows', broker='redis://localhost:6379')

@celery_app.task
def execute_workflow_task(job_id: str):
    engine._execute_job(job_id)
```

#### 4. **Database Persistence**
```python
# Store jobs in PostgreSQL/MongoDB instead of memory
class WorkflowEngine:
    def __init__(self, db: Database):
        self.db = db
    
    async def create_job(self, blocks, name):
        job = WorkflowJob(blocks, name)
        await self.db.jobs.insert_one(job.to_dict())
        return job
```

#### 5. **Streaming Results**
```python
# Stream intermediate results instead of storing all in memory
async def execute_with_streaming(self, job_id: str):
    for block in blocks:
        async for chunk_result in self.process_chunk(block, chunk):
            await self.save_intermediate_result(job_id, block_index, chunk_result)
```

### Performance Optimizations

1. **Connection Pooling**: Reuse HTTP connections
```python
connector = aiohttp.TCPConnector(limit=100, limit_per_host=10)
session = aiohttp.ClientSession(connector=connector)
```

2. **Caching**: Cache API responses for duplicate rows
```python
cache = {}
async def enrich_with_cache(row):
    cache_key = hash(row.to_dict())
    if cache_key in cache:
        return cache[cache_key]
    result = await enrich_single_lead(session, row)
    cache[cache_key] = result
    return result
```

3. **Batch API Calls**: If Sixtyfour API supports batch endpoints
```python
# Instead of 100 individual calls, make 1 batch call
payload = {"leads": [build_lead_info(row) for row in df.itertuples()]}
response = await session.post(url, json=payload)
```

4. **Progress Updates**: Use WebSockets instead of polling
```python
# Backend: Broadcast progress via WebSocket
await websocket.send_json({
    "job_id": job_id,
    "progress": progress,
    "current_block": current_block
})
```

### Making It Fast

**Key Strategies:**
1. **Parallelization**: ✅ Already implemented
2. **Connection Pooling**: ❌ Not implemented
3. **Caching**: ❌ Not implemented
4. **Batch Processing**: ❌ Not implemented (if API supports it)
5. **Streaming**: ❌ Not implemented
6. **Database Indexing**: ❌ Not applicable (no database)

**Expected Performance:**
- **Current**: ~100 rows in 2-5 minutes (with parallel API calls)
- **With Optimizations**: ~1000 rows in 10-15 minutes
- **With Chunking**: Can handle 10,000+ rows (memory efficient)

---

## Product Decisions & Tradeoffs

### Decision 1: In-Memory Job Storage

**Decision**: Store jobs in Python dictionary (`self.jobs: Dict[str, WorkflowJob]`)

**Tradeoffs:**
- ✅ **Pros**: Simple, fast, no setup required
- ❌ **Cons**: Lost on restart, can't scale horizontally, memory limits

**Alternative Considered**: Database (PostgreSQL/MongoDB)
- ✅ **Pros**: Persistent, scalable, queryable
- ❌ **Cons**: More complex, requires setup, slower for simple lookups

**Why Chosen**: MVP/prototype - simplicity over scalability

**With More Time**: Would use PostgreSQL with job status table

---

### Decision 2: Sequential Block Execution

**Decision**: Execute blocks one after another, not in parallel

**Tradeoffs:**
- ✅ **Pros**: Simple, ensures data dependencies, easy to debug
- ❌ **Cons**: Slower for independent blocks, can't optimize execution order

**Alternative Considered**: DAG-based parallel execution
- ✅ **Pros**: Faster for independent blocks, optimal execution
- ❌ **Cons**: Complex dependency resolution, harder to debug

**Why Chosen**: Most workflows are linear (Read → Process → Save), parallel execution adds complexity without much benefit

**With More Time**: Would implement DAG execution for complex workflows

---

### Decision 3: FastAPI BackgroundTasks vs Job Queue

**Decision**: Use FastAPI's `BackgroundTasks` instead of Celery/RQ

**Tradeoffs:**
- ✅ **Pros**: No external dependencies, simple, works out of the box
- ❌ **Cons**: No job queue, no retry logic, no distributed execution

**Alternative Considered**: Celery with Redis/RabbitMQ
- ✅ **Pros**: Job queue, retries, distributed, monitoring
- ❌ **Cons**: Requires Redis/RabbitMQ, more complex setup

**Why Chosen**: MVP - avoid external dependencies

**With More Time**: Would use Celery for production

---

### Decision 4: Polling vs WebSockets for Progress

**Decision**: Frontend polls `/api/jobs/{job_id}` every second

**Tradeoffs:**
- ✅ **Pros**: Simple, works with any HTTP client, no special setup
- ❌ **Cons**: High server load, delayed updates, inefficient

**Alternative Considered**: WebSockets for real-time updates
- ✅ **Pros**: Real-time, efficient, low latency
- ❌ **Cons**: More complex, connection management, scaling challenges

**Why Chosen**: Simplicity - polling is easier to implement and debug

**With More Time**: Would use WebSockets or Server-Sent Events (SSE)

---

### Decision 5: No Block Validation

**Decision**: Allow any blocks to connect to any blocks

**Tradeoffs:**
- ✅ **Pros**: Flexible, users can experiment
- ❌ **Cons**: Runtime errors, confusing UX, wasted API calls

**Alternative Considered**: Type system with validation
- ✅ **Pros**: Prevents errors, better UX, clearer intent
- ❌ **Cons**: More complex, requires defining types

**Why Chosen**: MVP - flexibility over safety

**With More Time**: Would implement block type system (see section above)

---

### Decision 6: Eval() for Filter Conditions

**Decision**: Use Python `eval()` to evaluate filter conditions

**Tradeoffs:**
- ✅ **Pros**: Flexible, supports complex pandas expressions
- ❌ **Cons**: Security risk, can execute arbitrary code

**Alternative Considered**: 
- DSL parser (safer but limited)
- Predefined filter operators (safe but less flexible)

**Why Chosen**: Flexibility for power users

**With More Time**: Would implement a safe DSL or use a library like `pandas.eval()` with `engine='python'`

---

### Decision 7: No Authentication/Authorization

**Decision**: No user authentication - anyone can access the API

**Tradeoffs:**
- ✅ **Pros**: Simple, no auth setup, easy to test
- ❌ **Cons**: Not secure, can't track users, no multi-tenancy

**Alternative Considered**: JWT tokens, OAuth, API keys

**Why Chosen**: MVP - focus on core functionality

**With More Time**: Would add API key authentication or OAuth

---

## Sixtyfour API Analysis

### What I Learned

#### 1. **API Endpoints**
- `/enrich-lead`: Enriches individual lead data
- `/find-email`: Finds email addresses for leads
- Both use `x-api-key` header (not `Authorization: Bearer`)

#### 2. **Request Format**
- `enrich-lead`: Requires `lead_info` (dict) and `struct` (dict of fields to collect)
- `find-email`: Requires `lead` (dict) and `mode` ("PROFESSIONAL" or "PERSONAL")
- Both support optional `research_plan` parameter

#### 3. **Response Format**
- `enrich-lead`: Returns `structured_data` (dict), `notes` (string), `confidence_score` (float)
- `find-email`: Returns `email` (list of tuples) or `personal_email` (list of tuples)
- Email format: `[["email@example.com", "OK", "COMPANY"]]`

#### 4. **Performance Characteristics**
- `enrich-lead`: Can take up to 10-15 minutes per request (long-running)
- `find-email`: Faster, typically seconds
- Both support parallel requests (no explicit rate limit mentioned)

#### 5. **Pricing**
- `find-email`: PROFESSIONAL mode = $0.05/request, PERSONAL mode = $0.20/request
- `enrich-lead`: Pricing not specified in API docs (assumed per-request)

### Suggested Improvements to Sixtyfour API

#### 1. **Batch Endpoints**
**Current**: One request per lead/company
**Suggestion**: Add batch endpoints
```json
POST /enrich-leads-batch
{
  "leads": [
    {"lead_info": {...}, "struct": {...}},
    {"lead_info": {...}, "struct": {...}}
  ]
}
```
**Benefit**: Reduces HTTP overhead, faster processing

#### 2. **Webhook Support**
**Current**: Polling required to check job status
**Suggestion**: Add webhook callbacks
```json
POST /enrich-lead
{
  "lead_info": {...},
  "webhook_url": "https://myapp.com/callback"
}
```
**Benefit**: No polling needed, real-time updates

#### 3. **Job-Based API**
**Current**: Synchronous requests (wait for response)
**Suggestion**: Async job-based API
```json
POST /enrich-lead-job
{
  "leads": [...],
  "callback_url": "..."
}
→ Returns: {"job_id": "abc123"}

GET /jobs/abc123
→ Returns: {"status": "completed", "results": [...]}
```
**Benefit**: Better for long-running operations, can handle large batches

#### 4. **Rate Limit Headers**
**Current**: No explicit rate limit information
**Suggestion**: Include rate limit headers
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
```
**Benefit**: Clients can implement proper rate limiting

#### 5. **Pagination for Results**
**Current**: All results returned at once
**Suggestion**: Paginated responses for large datasets
```json
GET /jobs/abc123/results?page=1&limit=100
→ Returns: {"data": [...], "next_page": 2, "total": 1000}
```
**Benefit**: Can handle very large result sets

#### 6. **Structured Error Responses**
**Current**: Error format varies
**Suggestion**: Consistent error format
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Missing required field: lead_info",
    "field": "lead_info"
  }
}
```
**Benefit**: Easier error handling in clients

#### 7. **API Versioning**
**Current**: No versioning mentioned
**Suggestion**: Versioned endpoints
```
/api/v1/enrich-lead
/api/v2/enrich-lead
```
**Benefit**: Can evolve API without breaking clients

#### 8. **Request ID Tracking**
**Current**: No request ID in responses
**Suggestion**: Include request ID
```json
{
  "request_id": "req_abc123",
  "structured_data": {...}
}
```
**Benefit**: Easier debugging and support

#### 9. **Cost Estimation Endpoint**
**Suggestion**: Add endpoint to estimate cost before execution
```json
POST /estimate-cost
{
  "endpoint": "enrich-lead",
  "count": 100
}
→ Returns: {"estimated_cost": 5.00, "currency": "USD"}
```
**Benefit**: Users can estimate costs before running large jobs

#### 10. **Streaming Responses**
**Suggestion**: Support streaming for large result sets
```
GET /jobs/abc123/results/stream
→ Streams: {"row": 1, "data": {...}}\n{"row": 2, "data": {...}}\n...
```
**Benefit**: Can process results as they arrive, lower memory usage

---

## Summary

### Backend Stability: 6/10
- Good foundation but needs persistence, retry logic, and proper job queuing

### State Management: 5/10
- Handles basic transitions but lacks persistence and validation

### Scalability: 4/10
- Can handle hundreds of rows but needs optimization for thousands

### Product Decisions: Appropriate for MVP
- Tradeoffs favor simplicity over scalability/security
- Would need significant changes for production use

### Sixtyfour API: Good but could be improved
- Works well but lacks batch endpoints, webhooks, and advanced features
- Suggestions focus on scalability and developer experience

