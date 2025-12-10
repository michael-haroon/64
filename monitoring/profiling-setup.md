# System Profiling Setup for Performance Analysis

This guide provides comprehensive system profiling tools and commands to analyze CPU, memory, and performance bottlenecks in your Sixtyfour application stack.

## Python Backend Profiling

### 1. Py-Spy (CPU Profiling)

**Installation:**
```bash
pip install py-spy
```

**Usage:**
```bash
# Live CPU profiling of the FastAPI process
py-spy top --pid <process_id> --rate 100

# Generate flame graph
py-spy record --pid <process_id> --output profile.svg --duration 60 --rate 100

# Profile specific function
py-spy record --pid <process_id> --function app.blocks.EnrichLeadBlock.execute --output enrich_profile.svg

# Profile with subprocess support (for Celery workers)
py-spy top --pid <process_id> --subprocesses --nonblocking
```

**Docker Usage:**
```bash
# Add to Dockerfile
RUN pip install py-spy

# Run profiling in container
docker exec -it <container_id> py-spy top --pid 1
```

### 2. Scalene (Memory & CPU Profiling)

**Installation:**
```bash
pip install scalene
```

**Usage:**
```bash
# Profile the FastAPI application
scalene app/main.py --cpu --memory --gpu --web --outfile profile.html

# Profile specific modules
scalene app/blocks.py --cpu --memory --web

# Profile with sampling rate
scalene app/main.py --cpu-percent 10 --memory-percent 5 --web
```

### 3. Memory Profiler

**Installation:**
```bash
pip install memory-profiler
```

**Usage:**
```bash
# Add decorator to functions
@profile
def enrich_single_lead(self, session, row):
    # Function implementation

# Run profiling
python -m memory_profiler app/blocks.py

# Generate line-by-line memory usage
mprof run app/main.py
mprof plot
```

### 4. cProfile (Built-in Profiler)

**Usage:**
```bash
# Profile the application
python -m cProfile -o profile.stats app/main.py

# Analyze results
python -c "
import pstats
p = pstats.Stats('profile.stats')
p.sort_stats('cumulative').print_stats(20)
"

# Profile specific function
python -c "
import cProfile
from app.blocks import EnrichLeadBlock
cProfile.run('EnrichLeadBlock({}).execute(df)', 'enrich_profile.stats')
"
```

## Node.js Frontend Profiling

### 1. Clinic.js (Node.js Performance Suite)

**Installation:**
```bash
npm install -g clinic
```

**Usage:**
```bash
# Doctor (general health check)
clinic doctor -- node server.js

# Flame (CPU profiling)
clinic flame -- node server.js

# Bubbleprof (I/O profiling)
clinic bubbleprof -- node server.js

# Heapprofiler (memory profiling)
clinic heapprofiler -- node server.js
```

### 2. 0x (Flame Graph Generator)

**Installation:**
```bash
npm install -g 0x
```

**Usage:**
```bash
# Generate flame graph
0x -- node server.js

# Profile specific duration
0x -- node server.js --duration 60

# Profile with port
0x --port 3001 node server.js
```

### 3. Node.js Built-in Profiling

**Usage:**
```bash
# CPU profiling
node --prof app/server.js
node --prof-process isolate-*.log > processed.txt

# Heap profiling
node --inspect app/server.js
# Then use Chrome DevTools to capture heap snapshots

# V8 profiling
node --prof --trace-opt app/server.js
```

## System-Level Profiling

### 1. perf (Linux)

**Usage:**
```bash
# Profile CPU usage
perf record -g --pid <process_id>
perf report

# Profile specific events
perf record -e cpu-clock,task-clock -g --pid <process_id>
perf report

# Flame graph generation
perf script | stackcollapse-perf.pl | flamegraph.pl > perf.svg
```

### 2. strace (System Call Tracing)

**Usage:**
```bash
# Trace system calls
strace -p <process_id>

# Count system calls
strace -c -p <process_id>

# Trace file operations
strace -e trace=file -p <process_id>

# Trace network operations
strace -e trace=network -p <process_id>
```

### 3. ltrace (Library Call Tracing)

**Usage:**
```bash
# Trace library calls
ltrace -p <process_id>

# Count library calls
ltrace -c -p <process_id>
```

## Docker-Specific Profiling

### 1. Container Resource Monitoring

**Usage:**
```bash
# Monitor container resources
docker stats <container_name>

# Detailed container inspection
docker inspect <container_name>

# Container top processes
docker top <container_name>

# Container logs with resource usage
docker logs --timestamps <container_name>
```

### 2. Docker Profiling Setup

**Dockerfile additions:**
```dockerfile
# For Python profiling
RUN pip install py-spy scalene memory-profiler

# For system profiling
RUN apt-get update && apt-get install -y \
    linux-perf \
    strace \
    ltrace \
    htop \
    iotop

# Add profiling scripts
COPY profiling/ /app/profiling/
```

## Performance Testing Scripts

### 1. Load Testing Script

```python
#!/usr/bin/env python3
"""
Load testing script for Sixtyfour API
"""
import asyncio
import aiohttp
import time
import statistics
from concurrent.futures import ThreadPoolExecutor

async def test_workflow_execution(session, workflow_data, test_id):
    """Test single workflow execution"""
    start_time = time.perf_counter()
    
    try:
        async with session.post('/api/workflows/execute', json=workflow_data) as response:
            result = await response.json()
            job_id = result['job_id']
            
            # Wait for completion
            while True:
                async with session.get(f'/api/jobs/{job_id}') as status_response:
                    status = await status_response.json()
                    if status['status'] in ['completed', 'failed']:
                        break
                    await asyncio.sleep(0.1)
            
            duration = time.perf_counter() - start_time
            return {
                'test_id': test_id,
                'duration': duration,
                'status': status['status'],
                'job_id': job_id
            }
    except Exception as e:
        duration = time.perf_counter() - start_time
        return {
            'test_id': test_id,
            'duration': duration,
            'status': 'error',
            'error': str(e)
        }

async def run_load_test(concurrency=10, requests=100):
    """Run load test with specified concurrency"""
    workflow_data = {
        'blocks': [
            {'type': 'read_csv', 'parameters': {'file_path': 'test.csv'}},
            {'type': 'enrich_lead', 'parameters': {}},
            {'type': 'save_csv', 'parameters': {'file_path': 'output.csv'}}
        ],
        'name': 'Load Test Workflow'
    }
    
    connector = aiohttp.TCPConnector(limit=concurrency)
    async with aiohttp.ClientSession('http://localhost:8000', connector=connector) as session:
        tasks = [
            test_workflow_execution(session, workflow_data, i)
            for i in range(requests)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Analyze results
        successful_results = [r for r in results if r['status'] == 'completed']
        failed_results = [r for r in results if r['status'] != 'completed']
        
        durations = [r['duration'] for r in successful_results]
        
        print(f"Load Test Results:")
        print(f"Total requests: {requests}")
        print(f"Successful: {len(successful_results)}")
        print(f"Failed: {len(failed_results)}")
        print(f"Success rate: {len(successful_results)/requests*100:.2f}%")
        print(f"Average duration: {statistics.mean(durations):.2f}s")
        print(f"P95 duration: {sorted(durations)[int(len(durations)*0.95)]:.2f}s")
        print(f"P99 duration: {sorted(durations)[int(len(durations)*0.99)]:.2f}s")

if __name__ == '__main__':
    asyncio.run(run_load_test(concurrency=5, requests=20))
```

### 2. Performance Monitoring Script

```python
#!/usr/bin/env python3
"""
Real-time performance monitoring
"""
import psutil
import time
import json
from datetime import datetime

def monitor_system(interval=1, duration=60):
    """Monitor system performance"""
    start_time = time.time()
    metrics = []
    
    while time.time() - start_time < duration:
        timestamp = datetime.now().isoformat()
        
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
        
        # Memory metrics
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        # Network metrics
        network = psutil.net_io_counters()
        
        # Disk metrics
        disk = psutil.disk_io_counters()
        
        # Process metrics for our application
        process_metrics = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            if 'python' in proc.info['name'] or 'node' in proc.info['name']:
                process_metrics.append({
                    'pid': proc.info['pid'],
                    'name': proc.info['name'],
                    'cpu_percent': proc.info['cpu_percent'],
                    'memory_percent': proc.info['memory_percent']
                })
        
        metric = {
            'timestamp': timestamp,
            'system': {
                'cpu_percent': cpu_percent,
                'cpu_per_core': cpu_per_core,
                'memory': {
                    'total': memory.total,
                    'available': memory.available,
                    'percent': memory.percent,
                    'used': memory.used,
                    'free': memory.free
                },
                'swap': {
                    'total': swap.total,
                    'used': swap.used,
                    'free': swap.free,
                    'percent': swap.percent
                },
                'network': {
                    'bytes_sent': network.bytes_sent,
                    'bytes_recv': network.bytes_recv,
                    'packets_sent': network.packets_sent,
                    'packets_recv': network.packets_recv
                },
                'disk': {
                    'read_count': disk.read_count,
                    'write_count': disk.write_count,
                    'read_bytes': disk.read_bytes,
                    'write_bytes': disk.write_bytes
                }
            },
            'processes': process_metrics
        }
        
        metrics.append(metric)
        print(f"{timestamp} - CPU: {cpu_percent}% | Memory: {memory.percent}%")
        time.sleep(interval)
    
    # Save metrics to file
    with open(f'metrics_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    
    return metrics

if __name__ == '__main__':
    monitor_system(interval=1, duration=300)  # 5 minutes
```

## Integration with CI/CD

### GitHub Actions Performance Testing

```yaml
name: Performance Tests
on: [push, pull_request]

jobs:
  performance-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: '3.9'
          
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install py-spy scalene memory-profiler
          
      - name: Start services
        run: |
          docker-compose up -d
          sleep 30
          
      - name: Run performance tests
        run: |
          python profiling/load_test.py
          
      - name: Profile with py-spy
        run: |
          PID=$(pgrep -f "python app/main.py")
          py-spy record --pid $PID --output profile.svg --duration 30
          
      - name: Upload results
        uses: actions/upload-artifact@v2
        with:
          name: performance-results
          path: |
            profile.svg
            metrics_*.json
```

## Analysis Guidelines

### 1. Interpreting Results

**CPU Profiling:**
- Look for hot spots in `enrich_single_lead` and `execute` methods
- Check if time is spent in Python vs API calls
- Identify any blocking operations

**Memory Profiling:**
- Monitor memory growth during workflow execution
- Check for memory leaks in long-running processes
- Analyze DataFrame memory usage

**System Profiling:**
- Monitor I/O wait times
- Check network bottlenecks
- Analyze context switching

### 2. Performance Optimization Checklist

- [ ] Sixtyfour API calls are properly batched
- [ ] No unnecessary DataFrame copies
- [ ] Efficient error handling without overhead
- [ ] Proper connection pooling for HTTP clients
- [ ] Minimal logging overhead in production
- [ ] Efficient Celery task distribution
- [ ] Proper resource cleanup

### 3. Alerting Thresholds

- CPU usage > 80% for > 5 minutes
- Memory usage > 90% of available
- API response time P95 > 5 seconds
- Error rate > 5%
- Disk usage > 85%

This comprehensive profiling setup will help you identify performance bottlenecks and prove that your code is optimal, with any time spent attributable to the Sixtyfour API.
