.PHONY: up down build logs test check-deploy migrate seed shell backup

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f web nginx

build:
	docker compose build

migrate:
	docker compose exec web python manage.py migrate

seed:
	docker compose exec web python manage.py seed_university

test:
	python manage.py test -v 2

check-deploy:
	python manage.py check --deploy --fail-level WARNING

shell:
	docker compose exec web python manage.py shell

backup:
	docker compose exec db pg_dump -U $${POSTGRES_USER:-realattend} $${POSTGRES_DB:-realattend} > backup_$$(date +%Y%m%d_%H%M).sql
