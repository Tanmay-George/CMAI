.PHONY: train test build run-backend run-frontend docker-up docker-down canary benchmark

train:
	python3 -m ml.train --artifacts ml/artifacts --days 90

test:
	python3 -m pytest -v

build:
	cd frontend && npm ci && npm run build

run-backend:
	uvicorn backend.app.main:app --host 0.0.0.0 --port 8080 --reload

run-frontend:
	cd frontend && npm run dev

docker-up:
	docker compose up --build

docker-down:
	docker compose down

canary:
	bash scripts/canary.sh http://127.0.0.1:8080

benchmark:
	python3 scripts/benchmark_ops.py
