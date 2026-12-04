# garage-flow-auth-lambda

Lambda de autenticação de cliente por CPF e emissão de JWT, além das futuras functions serverless de notificação do Garage Flow.

## Status

Implementação local inicial da autenticação CPF. O código já valida CPF antes de qualquer dependência externa, consulta cliente somente por repositório read-only parametrizado e emite JWT CUSTOMER sem CPF nas claims. O handler falha fechado com resposta genérica quando as dependências AWS não estão configuradas. Deploy e integração real continuam bloqueados por checkpoints e pelas tarefas de infraestrutura.

Branches: `develop` = homologação, `main` = produção.

## Estrutura

- `src/garage_flow_auth/` — código Python da function;
- `tests/` — testes unitários locais;
- `scripts/package.py` — empacotamento zip da function com dependências Python runtime;
- `infra/` — skeleton Terraform da function/filas/integrações futuras;
- `docs/openapi-auth.yaml` — contrato inicial do endpoint de autenticação CPF;
- `.github/workflows/` — validação CI e política GitFlow.

## Tags e ambientes

Convenção aprovada: `project=garage-flow`, `env=homologacao|producao|shared`, `owner=garage-flow-team`, `cost-center=fiap-soat` e `service=garage-flow-auth` para esta function. Detalhes centrais em `garage-flow:docs/architecture/phase-3-tagging.md`.

## Validação local

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m ruff check src tests scripts
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 scripts/package.py --verify
```

Validação Terraform estática:

```sh
cd infra
terraform fmt -check -recursive -diff
terraform init -input=false -backend=false
terraform validate
terraform plan -input=false -refresh=false -lock=false
```

Nenhum comando acima faz deploy ou aplica mudanças. O empacotamento baixa dependências Python públicas para o zip; os testes unitários não acessam AWS nem banco.

Contratos entre repositórios: `garage-flow:docs/architecture/phase-3-repo-contracts.md`.
