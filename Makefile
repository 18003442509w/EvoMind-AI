.PHONY: up down build logs clean test

up:
	docker compose up -d

down:
	docker compose down

build:
	docker compose build --no-cache

logs:
	docker compose logs -f

logs-backend:
	docker compose logs -f backend

logs-frontend:
	docker compose logs -f frontend

test:
	docker compose exec backend pytest /app/../tests -v

test-watch:
	docker compose exec backend ptw /app/../tests

clean:
	docker compose down -v
	rm -rf vault/inbox/*
	rm -rf vault/daily/*
	rm -rf vault/weekly/*

shell:
	docker compose exec backend bash

psql:
	docker compose exec postgres psql -U synapse -d second_brain

cypher:
	docker compose exec neo4j cypher-shell -u neo4j -p $(NEO4J_PASSWORD)

redis:
	docker compose exec redis redis-cli
