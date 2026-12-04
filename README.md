# garage-flow-auth-lambda

Lambda de autenticação de cliente por CPF e emissão de JWT, além das futuras functions serverless de notificação do Garage Flow.

## Status

Skeleton inicial da fase 3. O handler atual é intencionalmente não funcional: retorna `501`, não consulta banco, não emite token e não ecoa entrada do usuário. A implementação real depende das tarefas T014–T021 da spec 004 e de checkpoints antes de qualquer deploy.

Branches: `develop` = homologação, `main` = produção.

## Estrutura

- `src/garage_flow_auth/` — código Python da function;
- `tests/` — testes unitários locais;
- `scripts/package.py` — empacotamento zip determinístico, ainda sem dependências externas;
- `infra/` — skeleton Terraform da function/filas/integrações futuras;
- `docs/openapi-auth.yaml` — contrato inicial do endpoint de autenticação CPF;
- `.github/workflows/` — validação CI e política GitFlow.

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

Nenhum comando acima faz deploy, acessa AWS ou aplica mudanças.

Contratos entre repositórios: `garage-flow:docs/architecture/phase-3-repo-contracts.md`.
