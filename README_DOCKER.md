# Docker Setup for Sixtyfour Workflow Engine

## Quick Start

1. **Install Docker Desktop** (if not already installed)
   - Mac: https://docs.docker.com/desktop/install/mac-install/

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your SIXTYFOUR_API_KEY
   ```

3. **Start all services**
   ```bash
   docker-compose up -d
   ```

4. **Check services are running**
   ```bash
   docker-compose ps
   ```

## Services

- **Backend API**: http://localhost:8000
- **Frontend**: http://localhost:3000
- **Redis**: localhost:6379
- **Flower (Celery Monitor)**: http://localhost:5555
- **Celery Worker**: Background task processing
- **Celery Beat**: Scheduled task processing

## Key Features

### ✅ Celery Integration
- Background task processing
- Task retries and error handling
- Progress tracking
- Multiple worker support

### ✅ Redis
- Message broker for Celery
- Task result storage
- Fast in-memory caching

### ✅ Docker
- Containerized services
- Easy deployment
- Environment consistency
- M1 Mac compatible

## API Changes

The API now uses Celery tasks instead of in-memory processing:

### Execute Workflow
```bash
POST /api/workflows/execute
# Returns job_id immediately for async processing
```

### Check Job Status
```bash
GET /api/jobs/{job_id}
# Returns real-time progress from Celery
```

## Monitoring

### Flower Dashboard
- URL: http://localhost:5555
- View active tasks
- Monitor worker performance
- Check task history

### Logs
```bash
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f backend
docker-compose logs -f celery-worker
```

## Development

### Rebuild services
```bash
docker-compose build --no-cache
```

### Stop services
```bash
docker-compose down
```

### Clean up
```bash
docker-compose down -v  # Remove volumes
```

## Troubleshooting

### Common Issues

1. **Port conflicts**: Make sure ports 8000, 3000, 6379, 5555 are free
2. **API Key errors**: Check your .env file has valid SIXTYFOUR_API_KEY
3. **Worker not starting**: Check Redis is running first

### Debug Mode
```bash
# Run with more verbose logging
docker-compose up --build
```

## Next Steps

To add PostgreSQL for persistent storage:
1. Add postgres service to docker-compose.yml
2. Install SQLAlchemy dependencies
3. Create database models
4. Update workflow engine to use database

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Frontend  │    │   Backend   │    │   Redis     │
│  (Next.js)  │◄──►│  (FastAPI)  │◄──►│  (Broker)   │
└─────────────┘    └─────────────┘    └─────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │  Celery     │
                   │  Workers    │
                   └─────────────┘
```


# NOTE
Docker can't run the test dependencies for some reasons, so first run
```bash
npm uninstall @testing-library/react @testing-library/dom @testing-library/jest-dom @testing-library/user-event
rm -rf node_modules package-lock.json
npm install

```