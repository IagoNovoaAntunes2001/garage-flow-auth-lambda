# garage-flow-auth-lambda

Lambda de autenticação de cliente por CPF e emissão de JWT, além das futuras functions serverless de notificação do Garage Flow.

## Status

Autenticação CPF implementada e deployada em homologação temporária. O código valida CPF antes de qualquer dependência externa, consulta cliente somente por repositório read-only parametrizado e emite JWT CUSTOMER sem CPF nas claims. O authorizer por rota ADMIN/CUSTOMER também foi deployado e exercido via API Gateway. O handler falha fechado com resposta genérica quando dependências AWS não estão configuradas. Notificações serverless possuem consumer, testes e Terraform opt-in em revisão, mas não foram deployadas nem validadas end-to-end. Produção não foi implementada/deployada.

Branches: `develop` = homologação, `main` = produção.

## Estrutura

- `src/garage_flow_auth/` — login CPF, authorizer por rota ADMIN/CUSTOMER e consumer de notificações;
- `tests/` — testes unitários locais;
- `scripts/package.py` — empacotamento zip da function com dependências Python runtime;
- `infra/` — Terraform opt-in da function de autenticação e da trilha de notificações;
- `docs/openapi-auth.yaml` — contrato inicial do endpoint de autenticação CPF;
- `.github/workflows/` — validação CI e política GitFlow.


## Operacao das notificacoes serverless

O desenho detalhado esta em `docs/notifications-design.md`. Os recursos de notificacao sao desligados por `enable_notifications=false` e incluem fila FIFO, DLQ, DynamoDB de idempotencia, Lambda consumidora e identidade SES. Nenhum recurso deve ser aplicado antes de checkpoint explicito com remetente/destinatario SES aprovados, custo, backend/state e selected Region. Rollback operacional: desligar o produtor na aplicacao, preservar fila/DLQ/logs para investigacao e nao executar destroy automaticamente.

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

## Operacao da autenticacao em homologacao

`enable_customer_auth=false` por padrao para impedir apply acidental: o plan
local desligado so valida tags, sem recursos AWS. A function real de
homologacao ja existe porque foi habilitada em execucao checkpointada. Para um plan cloud futuro, primeiro confirmar project, plano
FREE/PAID, spend limit e selected Region no AWS Settings; aprovar custos,
backend/state unico e artefato zip gerado por `scripts/package.py --verify`.
O provider usa `us-east-2` **somente no plan offline desativado**, sem recursos;
isso nao confirma a selected Region. Informar explicitamente `aws_region` e backend
antes de qualquer plan real. `backend.example.hcl` nao e um backend ativo.
`approved_project_account_id` deve ser passado no contexto de execucao
aprovado: o provider `allowed_account_ids` rejeita outro project.

Inputs necessarios para habilitar: `vpc_id`, duas `private_subnet_ids`,
`database_security_group_id`, `secrets_manager_endpoint_security_group_id`,
`database_host`, `database_name`, `database_port`,
`readonly_credentials_secret_arn`, `customer_jwt_secret_arn`, `package_path`
e `aws_region`. O banco deve ter usuario de SELECT restrito; endpoint privado
do Secrets Manager precisa DNS privado e ingress 443 do SG da function. A
regra de ingress no SG de banco e de propriedade deste state, nao duplicar no
state do banco. Esses recursos foram provisionados e validados em
homologacao; T021 esta concluida, mas qualquer alteracao futura exige novo
plan/checkpoint.

`admin_jwt_secret_arn` e requerido alem dos dois segredos da function; o
authorizer tem role e log group proprios, separados do login, e nao tem
permissao para ler credenciais do banco. Seu zip/handler reside neste repo,
e o gateway no state de plataforma so consome o ARN. O authorizer valida
ADMIN somente em rotas administrativas e CUSTOMER somente nas duas rotas
de consulta por dono; nao intercepta links legados opacos.

O role do login so le os dois segredos e escreve no proprio log group (14 dias); para
VPC, o managed policy `AWSLambdaVPCAccessExecutionRole` concede permissoes
EC2 de ENI com `Resource=*` exigidas pelo Lambda. Revisar sua abrangencia
antes do apply. Se os segredos usarem CMK, informar `secret_kms_key_arns`
para permitir decrypt somente via Secrets Manager. O driver pg8000 agora
usa `ssl.create_default_context(cafile=DATABASE_CA_BUNDLE_PATH)` com
verificacao de certificado e hostname. O bundle oficial RDS foi obtido
via HTTPS de `https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem`
e incluido em `certs/global-bundle.pem` (SHA-256 fixado em
`scripts/package.py` para detectar alteracoes nao revisadas). Passar
`database_ca_bundle_path=/var/task/certs/global-bundle.pem`; a conexao TLS
com o endpoint RDS real foi comprovada em homologacao.
Usar `python3 scripts/package.py --verify --require-ca` antes de habilitar
Terraform; o teste local sem `--require-ca` verifica apenas o codigo e as
dependencias. O backend remoto so pode ser ativado copiando
`infra/backend.tf.example` para `infra/backend.tf` apos checkpoint de
bucket/key, seguido de `terraform init -backend-config=...`.
O zip fica em `build/`, fora do versionamento; o caminho e seu hash entram
no plan sem embutir segredo.

Rollback apos publicacao requer checkpoint especifico: desabilitar a rota
de login no gateway primeiro (preservando links opacos legados), revisar
snapshot do state/plan da function e decidir se manter ou remover Lambda,
logs e SGs. Nao executar destroy automaticamente nem apagar state/backups.

## Visao geral e entrega

Proposito: autenticar clientes por CPF (JWT CUSTOMER), autorizar rotas por papel no API Gateway e enviar notificacoes de
status por e-mail (SQS FIFO + Lambda + SES). Tecnologias: Python 3.12, AWS Lambda, Secrets Manager, DynamoDB, SES, Terraform.

- Testes e empacotamento: `make lint test package` (ou `make terraform-validate` para o Terraform).
- Contrato do endpoint: `docs/openapi-auth.yaml` (`POST /api/v1/auth/customer/token`; 401 generico para qualquer falha).
- Diagramas: `garage-flow/docs/architecture/phase-3-components.md` e `phase-3-sequences.md`.
- Pipeline: `.github/workflows/cd.yml` faz plan em PR e apply em `develop` (homologacao); producao manual com aprovacao,
  autenticando por GitHub OIDC. Desligado ate `AWS_CICD_ENABLED=true`; ver `garage-flow/docs/operations/cicd.md`.
- Guardrail: `scripts/check_plan.py` rejeita qualquer plan com destroy/replace.

## Validação do CD de homologação — 2026-12-09

Apply automático religado após ampliar a policy do deployer (notificações e update de Lambda). Merge desta nota aciona `apply-homologacao`.

## Guia da fase 3 (entrega)

**Propósito:** Lambdas serverless de autenticação por CPF (JWT CUSTOMER), authorizer ADMIN/CUSTOMER do API Gateway e processamento de notificações de status (SQS/SES).

**Tecnologias:** Python 3.12, AWS Lambda, API Gateway, RDS PostgreSQL (consulta somente leitura), SQS FIFO, DynamoDB, SES, Terraform, GitHub Actions (OIDC).

**Execução e deploy:** `make test` roda os testes; `python scripts/package.py --verify` gera o zip. PR roda plan (role somente leitura); merge em `develop` aplica em homologação; produção é manual com aprovação. **Dockerfile:** não se aplica (Lambda em pacote zip).

**Diagrama deste repositório:**

```mermaid
flowchart LR
  C[Cliente] -->|POST /auth/customer/token| GW[API Gateway]
  GW --> L[Lambda customer-auth]
  L -->|valida CPF| L
  L -->|SELECT read-only| RDS[(RDS)]
  L -->|JWT CUSTOMER| C
  GW -->|rotas protegidas| AZ[Lambda authorizer]
  App[App no EKS] -->|evento| Q[SQS FIFO] --> N[Lambda notifications] --> SES
  N --> DDB[(DynamoDB idempotencia)]
```

**APIs:** [OpenAPI de autenticação](docs/openapi-auth.yaml) · [Postman da aplicação](https://github.com/IagoNovoaAntunes2001/garage-flow/blob/main/docs/api/garage-flow.postman_collection.json).

### Deploys ativos (2026-12-09)

- Lambdas `garage-flow-homologacao-customer-auth`, `-jwt-authorizer` e `-status-notifications` em `us-east-2`, expostas por `https://r59jwsdf38.execute-api.us-east-2.amazonaws.com` (`POST /api/v1/auth/customer/token`).
