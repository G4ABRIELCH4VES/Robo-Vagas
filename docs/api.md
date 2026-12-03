# API local

Base URL: `http://localhost:8080`. JSON em UTF-8. Datas em ISO-8601 UTC. IDs UUID. Erros no formato Problem Detail (`status`, `detail` e, para validação, `errors`). Requisições sem autenticação apenas para o workspace local.

## Endpoints

| Método | Caminho | Operação |
| --- | --- | --- |
| GET / POST | /api/candidates | Listar / criar candidato |
| GET / PUT | /api/candidates/{id} | Consultar / substituir cadastro completo |
| GET / POST | /api/jobs | Listar / importar vaga manual |
| GET | /api/jobs/{id} | Consultar vaga |
| POST | /api/jobs/collect?source=demo | Coletar demo ou arbeitnow |
| GET / PUT | /api/robots/{candidateId} | Consultar / configurar robô |
| POST | /api/robots/{candidateId}/start | Habilitar ciclos periódicos |
| POST | /api/robots/{candidateId}/pause | Pausar |
| POST | /api/robots/{candidateId}/stop | Encerrar até reinício/configuração explícita |
| POST | /api/robots/{candidateId}/run | Executar um ciclo sem mudar PAUSED/RUNNING |
| GET | /api/robots/{candidateId}/analyses | Análises ordenadas por score |
| GET | /api/applications?candidateId={id} | Listar candidaturas do candidato |
| GET | /api/applications/{id} | Consultar candidatura |
| PATCH | /api/applications/{id}/status | Registrar status e comprovante |
| GET | /api/applications/{id}/history | Histórico ordenado |
| GET | /api/applications/{id}/resume | Snapshot do currículo em JSON |
| GET | /api/applications/{id}/resume.pdf | Download do PDF |

As listagens retornam arrays: candidatos limitados aos 100 mais recentes; vagas, análises e candidaturas limitadas a 1000 registros. O ciclo processa o catálogo retornado até esse limite. Há limites de tamanho por campo e por lista. Listas opcionais devem ser enviadas como `[]`, não `null`. Campos desconhecidos são rejeitados.

## Cadastrar candidato

```bash
curl -X POST http://localhost:8080/api/candidates \
  -H 'Content-Type: application/json' \
  --data-binary @docs/candidate.example.json
```

Resposta 201 com `id` e cabeçalho `Location`. Nome/e-mail/telefone/cidade/formação são obrigatórios. Habilidades, qualidades, experiências, projetos, certificações e listas das preferências podem estar vazias. `minimumScore` aceita 0–100; modalidades são comparadas aos códigos REMOTE, HYBRID, ONSITE.

A lista vazia de senioridade aceita qualquer valor. Caso restringida, uma vaga com senioridade desconhecida é descartada. A fonte Arbeitnow retorna UNSPECIFIED.

As preferências também aceitam `desiredRoles` (cargos ou tipos de vaga, comparados ao título) e `desiredKeywords` (conhecimentos ou palavras-chave, comparados a título, área, descrição e requisitos). Ambos são listas livres: não há limitação a uma profissão ou tecnologia. Exemplo: `"desiredRoles":["Analista de dados","Assistente administrativo"],"desiredKeywords":["Excel","SQL"]`.

Dentro de cada lista, qualquer opção pode corresponder; todos os grupos de filtros preenchidos precisam ser atendidos. Valores vazios não restringem a busca. Os dois campos novos são opcionais para compatibilidade com perfis antigos e assumem `[]` quando ausentes. Preferências de busca não acrescentam habilidades ao currículo. Alterações passam a valer nos próximos ciclos; análises e candidaturas anteriores permanecem no histórico.

## Configurar e executar

Substitua CANDIDATE_ID pelo UUID recebido.

```bash
curl -X PUT http://localhost:8080/api/robots/CANDIDATE_ID \
  -H 'Content-Type: application/json' \
  -d '{"intervalMinutes":60,"source":"demo"}'
curl -X POST http://localhost:8080/api/robots/CANDIDATE_ID/run
```

Intervalo permitido: 5–1440 minutos. Fontes do robô: `demo`, `arbeitnow`, `manual`. Configurar pausa o robô; iniciar programa execução imediata no próximo tick do agendador. O tick padrão é de 15 segundos. A fonte manual analisa apenas vagas já importadas e não faz coleta externa.

## Importar vaga manual

```bash
curl -X POST http://localhost:8080/api/jobs \
  -H 'Content-Type: application/json' \
  -d '{"externalId":"minha-vaga-001","title":"Desenvolvedor Java","company":"Empresa exemplo","description":"Desenvolvimento de APIs Java e Spring.","requirements":["Java","Spring"],"location":"Brasil","workMode":"REMOTE","seniority":"PLENO","url":"https://example.com/vaga/001","area":"Backend"}'
```

A fonte é sempre `manual` e o cliente não pode conceder permissão de envio automático. Uma importação duplicada retorna o registro já existente, com o mesmo UUID. A coleta retorna `source`, `collected`, `inserted`, `duplicates`.

## Registrar envio já realizado

```bash
curl -X PATCH http://localhost:8080/api/applications/APPLICATION_ID/status \
  -H 'Content-Type: application/json' \
  -d '{"status":"SENT","receipt":"Protocolo recebido na plataforma","note":"Envio realizado manualmente."}'
```

O comprovante é obrigatório para SENT. A operação registra o envio informado pelo candidato, sem enviar dados externamente nem verificar o comprovante na plataforma. Os retornos da empresa também são atualizados manualmente. Consulte as transições válidas em [arquitetura](architecture.md).

Respostas relevantes: 400 para dados inválidos; 404 para recurso ausente; 409 para duplicidade, robô ocupado ou transição inválida; 503 para dependência indisponível.

