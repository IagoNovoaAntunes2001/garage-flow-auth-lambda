.PHONY: lint test package terraform-validate

lint:
	python3 -m ruff check src tests scripts

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

package:
	python3 scripts/package.py --verify

terraform-validate:
	cd infra && terraform fmt -check -recursive -diff && terraform init -input=false -backend=false && terraform validate && terraform plan -input=false -refresh=false -lock=false
