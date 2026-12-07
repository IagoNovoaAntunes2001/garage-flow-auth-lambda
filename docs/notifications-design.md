# Notificações serverless de status — desenho operacional

**Status:** implementação em revisão; infraestrutura desligada por padrão; nenhum recurso aplicado.
**Data:** 2026-12-07
**Escopo:** fila FIFO, DLQ, consumidor Lambda, idempotência em DynamoDB e envio por Amazon SES para eventos de mudança de status de ordens de serviço.

## 1. Visão geral

O fluxo proposto é:

1. a aplicação registra `status_notifications` na mesma transação da mudança de status;
2. um worker da aplicação faz lease com `FOR UPDATE SKIP LOCKED` e publica no Amazon SQS FIFO;
3. a fila invoca uma function consumidora com `ReportBatchItemFailures`;
4. a function valida o contrato, faz claim idempotente em DynamoDB e envia e-mail pelo SES;
5. falhas transitórias retornam à fila; após cinco recebimentos, a mensagem vai para a DLQ FIFO.

O outbox relacional continua sendo a fonte de confiabilidade até o SQS aceitar a mensagem. Depois da aceitação, a durabilidade passa para SQS/DLQ e a tabela DynamoDB reduz envios duplicados. Não há garantia exactly-once; o contrato é idempotente e tolerante a reentrega.

## 2. Contrato do evento

Payload JSON publicado como corpo da mensagem:

```json
{
  "version": 1,
  "eventId": "11111111-1111-4111-8111-111111111111",
  "orderId": "22222222-2222-4222-8222-222222222222",
  "status": "IN_DIAGNOSIS",
  "occurredAt": "2026-12-06T18:00:00Z",
  "recipient": "customer@example.com"
}
```

Regras:

- `eventId` é o id estável da linha do outbox e é usado como chave de idempotência;
- `orderId` é o `MessageGroupId`, preservando ordenação por ordem;
- `eventId` também é o `MessageDeduplicationId` nas republicações imediatas do mesmo outbox;
- `status` deve ser um dos estados conhecidos do domínio;
- o payload contém somente os dados necessários; não inclui nome, documento, telefone ou conteúdo livre do cliente.

## 3. Recursos Terraform

Todos os recursos ficam atrás de `enable_notifications=false` por padrão:

- fila FIFO `garage-flow-<env>-status-notifications.fifo`;
- DLQ FIFO com retenção de 14 dias;
- DynamoDB `event_id` em modo on-demand com TTL operacional;
- identidade de e-mail SES para o remetente aprovado;
- Lambda Python 3.12, log group com retenção configurável, IAM exclusivo;
- event source mapping batch 10, concorrência máxima 5 e falhas parciais de batch.

A fila usa `visibility_timeout_seconds=180`, igual a seis vezes o timeout da function (30s), atendendo ao mínimo recomendado. `maxReceiveCount=5` evita retry ilimitado. As policies das filas negam transporte não TLS.

## 4. Idempotência

A tabela DynamoDB usa `event_id` como chave. O primeiro processamento faz `PutItem` condicional com status `PROCESSING` e `claim_expires_at` de 120 segundos. Como esse prazo é menor que a invisibilidade SQS de 180 segundos, uma mensagem reentregue após crash pode ser retomada em vez de ser reconhecida incorretamente como duplicada.

Resultados do claim:

- `CLAIMED`: a invocação pode enviar;
- `ALREADY_SENT`: duplicata reconhecida sem novo envio;
- `IN_PROGRESS`: mensagem falha de forma retryable até o claim expirar ou ser concluído.

Falha de SES marca `FAILED`, permitindo nova tentativa. Sucesso marca `SENT`. TTL de sete dias evita retenção operacional desnecessária. O mecanismo reduz duplicatas normais, mas uma falha rara entre envio SES e `mark_sent` ainda pode gerar reenvio; o texto do e-mail deve ser tolerante a duplicidade.

## 5. E-mail e SES

O envio usa SES v2 `send_email` com remetente configurado em `NOTIFICATION_SENDER_EMAIL`. O corpo texto contém apenas id da ordem e status. Logs estruturados contêm `eventId`, `messageId`, status e tipo de erro; nunca recipient nem corpo.

Enquanto o SES estiver em sandbox, remetente e destinatário precisam ser identidades verificadas. A validação end-to-end em homologação exige checkpoint explícito para verificar o remetente aprovado e pelo menos um destinatário sintético/controlado. Produção ou saída de sandbox não fazem parte deste recorte.

## 6. Falhas e DLQ

- JSON inválido ou contrato inválido: item falha no batch, recebe retry limitado e depois vai à DLQ;
- erro SES/DynamoDB transitório: item falha no batch e é reprocessado;
- mensagens válidas em um batch não são bloqueadas por mensagens inválidas devido a `ReportBatchItemFailures`;
- a DLQ não possui redrive automático. Reenvio exige investigação e checkpoint operacional.

## 7. Rollback

Como os recursos ainda não foram aplicados, rollback de código é apenas revert/merge fechado dos PRs. Depois de um eventual apply aprovado, rollback operacional recomendado:

1. desligar `NOTIFICATIONS_ENABLED` ou voltar `NOTIFICATION_TRANSPORT=smtp` na aplicação;
2. desabilitar o event source mapping, se necessário;
3. preservar fila/DLQ para investigação;
4. não destruir recursos nem apagar mensagens sem autorização destrutiva específica.

## 8. Validação local já executada

- testes unitários do contrato, batch parcial, idempotência e retry: 33/33 passando;
- Ruff passando;
- zip determinístico com `--verify --require-ca` passando;
- Terraform `fmt`, `init -backend=false` e `validate` passando.

Pendente por definição: plan/apply real, deploy, verificação SES, teste end-to-end e inspeção da DLQ em homologação.
