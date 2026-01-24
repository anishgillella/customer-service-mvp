# Humoniq Backend

AI-powered contact center API for the travel industry.

## Quick Start

```bash
# Install dependencies
poetry install

# Run migrations
poetry run alembic upgrade head

# Seed initial data
poetry run python -m scripts.seed

# Start server
poetry run uvicorn app.main:app --reload
```

## API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
