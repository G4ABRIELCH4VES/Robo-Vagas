# API local

Base URL: `http://localhost:8080`. JSON em UTF-8. Datas em ISO-8601 UTC. IDs UUID. Erros no formato Problem Detail (`status`, `detail` e, para validação, `errors`). Requisições sem autenticação apenas para o workspace local.

## Endpoints

| Método | Caminho | Operação |
| --- | --- | --- |
| GET / POST | /api/candidates | Listar / criar candidato |
| GET / PUT | /api/candidates/{id} | Consultar / substituir cadastro completo |
| GET / POST | /api/jobs | Listar / importar vaga manual |
| GET | /api/jobs/{id} | Consultar vaga |
| POST | /api/jobs/collect?source=linkedin | Coletar LinkedIn ou Indeed com critérios JSON; Arbeitnow também disponível |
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

As listagens retornam arrays: candidatos limitados aos 100 mais recentes; vagas, análises e candidaturas limitadas a 1000 registros. Os ciclos externos processam as vagas retornadas pela coleta atual; a origem manual consulta até 1000 registros já filtrados por fonte. `GET /api/jobs?source=linkedin` permite filtrar antes do limite. Há limites de tamanho por campo e por lista. Listas opcionais devem ser enviadas como `[]`, não `null`. Campos desconhecidos são rejeitados.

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

`POST /api/robots/CANDIDATE_ID/reanalyze` reaplica as preferências ao catálogo salvo da fonte escolhida, sem coletar novamente nos sites. A interface oferece **Reavaliar vagas salvas**. O resultado atualiza as análises, preserva candidaturas existentes e prepara candidaturas novas para vagas selecionadas; autorização de envio continua sujeita ao perfil atual.

Substitua CANDIDATE_ID pelo UUID recebido.

```bash
curl -X PUT http://localhost:8080/api/robots/CANDIDATE_ID \
  -H 'Content-Type: application/json' \
  -d '{"intervalMinutes":60,"source":"linkedin_indeed"}'
curl -X POST http://localhost:8080/api/robots/CANDIDATE_ID/run
```

Intervalo permitido: 5–1440 minutos. Fontes da interface: `linkedin_indeed`, `linkedin`, `indeed`. A API também mantém `arbeitnow` e `manual`. `demo` foi removida. Configurar pausa o robô; iniciar programa execução imediata no próximo tick do agendador. O tick padrão é de 15 segundos. A fonte manual analisa apenas vagas já importadas e não faz coleta externa.

## Importar vaga manual

```bash
curl -X POST http://localhost:8080/api/jobs \
  -H 'Content-Type: application/json' \
  -d '{"externalId":"minha-vaga-001","title":"Desenvolvedor Java","company":"Empresa exemplo","description":"Desenvolvimento de APIs Java e Spring.","requirements":["Java","Spring"],"location":"Brasil","workMode":"REMOTE","seniority":"PLENO","url":"https://example.com/vaga/001","area":"Backend"}'
```

A fonte é sempre `manual` e o cliente não pode conceder permissão de envio automático. Uma importação duplicada retorna o registro já existente, com o mesmo UUID. A coleta retorna `source`, `collected`, `inserted`, `duplicates` e `jobs`, com os UUIDs persistidos das vagas coletadas.

## Registrar envio já realizado

### Prévia e atualização de currículo

- `GET /api/applications/{id}/resume-preview.pdf`: PDF com perfil atual e contexto da vaga; leitura sem persistência e resposta `no-store`.
- `POST /api/applications/{id}/resume/regenerate`: bloqueia a candidatura e permite atualização apenas em `AWAITING_ACTION`; cria snapshot com UUID novo, mantém o snapshot anterior e registra evento. Não muda status para enviado nem repete tentativas. `automaticRequested` fica falso e `resumeReviewPending` verdadeiro; buscas seguintes e workers que já haviam selecionado a candidatura respeitam a suspensão. Uma tentativa explícita pelo usuário pode liberar o envio após revisão, sujeita à autorização global atual.
- `GET /api/applications/{id}/resume.pdf`: continua retornando o snapshot associado à candidatura, sem incorporar silenciosamente edições posteriores do perfil.

Os campos opcionais `profile.summary`, `profile.languages` e `profile.links` assumem valores vazios em perfis anteriores. Links aceitam somente HTTP(S), até cinco, sem credenciais na URL. `profile.skills` continua sendo a lista de hard skills; `profile.qualities` é a lista de soft skills. Os nomes existentes são mantidos para compatibilidade. No formulário, experiências e projetos são blocos separados por linha vazia; título, descrição e link podem ocupar linhas dentro do mesmo item. A API continua usando listas de strings e preserva quebras internas.

Snapshots antigos recebem `templateVersion: classic`; snapshots novos usam `targeted-v1`, além de `summary`, `languages`, `links` e `targetCompany`. A base factual é validada contra o perfil. O gerador prioriza competências mencionadas na vaga, reconhece aliases como Spring Boot/Springboot e adiciona uma base complementar relacionada à área; prioriza itens de projetos/experiências com maior correspondência e limita a quantidade exibida. Os textos dos projetos e experiências são preservados, sem inventar resultados ou responsabilidades. A nota de cobertura continua medindo menções no anúncio, não o número de competências exibidas no PDF.

Envio opcional: `POST /api/applications/APPLICATION_ID/submit` revalida autorização atual, critérios da vaga e currículo factual antes de iniciar. O serviço de automação chama `POST /api/jobs/JOB_ID/submit` com o snapshot da candidatura. Na interface local, ambas as rotas passam pelo Nginx; o Grid e a aplicação devem continuar limitados a localhost.

Quando `automaticApplications=true`, candidaturas selecionadas recebem `automaticRequested=true`. Uma fila independente da busca processa uma por vez a cada 15 segundos, somente com o navegador `READY` e desocupado. Candidaturas não autorizadas não ocupam o início da fila. Uma nova busca pode autorizar candidaturas existentes ainda não tentadas; tentativas anteriores exigem ação explícita.

Estados adicionais: `SUBMITTING` (tentativa persistida antes da ação externa) e `SUBMISSION_UNKNOWN` (clique/requisição sem confirmação). `automaticAttemptedAt` registra a tentativa; `submissionNote` explica o resultado. Somente confirmação nova no diálogo reconhecido gera `SENT`, `sentAt` e `receipt`. A API de vagas mantém uma marcação durável por `applicationId`; interrupção, repetição ou reinício não inicia outro envio incerto. Registros `SUBMITTING` interrompidos ficam para conferência: podem ser marcados `SUBMISSION_UNKNOWN`, depois `SENT` com comprovante ou `WITHDRAWN`.

O conector atende somente a formulários reconhecidos da Candidatura simplificada do LinkedIn. Envia contatos atuais, carta factual e PDF do currículo; perguntas obrigatórias desconhecidas ficam pendentes mesmo se o site trouxer uma resposta padrão. Não declara matrícula, autorização de trabalho, salário ou anos de experiência sem dados confirmados. Indeed, sites de empresas e anexos não identificados exigem conclusão manual. `AWAITING_ACTION` não representa cadastro externo realizado.

```bash
curl -X PATCH http://localhost:8080/api/applications/APPLICATION_ID/status \
  -H 'Content-Type: application/json' \
  -d '{"status":"SENT","receipt":"Protocolo recebido na plataforma","note":"Envio realizado manualmente."}'
```

O comprovante é obrigatório para SENT. A operação registra o envio informado pelo candidato, sem enviar dados externamente nem verificar o comprovante na plataforma. Os retornos da empresa também são atualizados manualmente. Consulte as transições válidas em [arquitetura](architecture.md).

Respostas relevantes: 400 para dados inválidos; 404 para recurso ausente; 409 para duplicidade, robô ocupado ou transição inválida; 503 para dependência indisponível.


## Coleta Selenium

`preferences.careerTracks` é opcional e aceita `BACKEND_JAVA_PYTHON`, `CYBERSECURITY_INTERNSHIP` e `DATA_INTERNSHIP`. Perfis antigos usam uma lista vazia e mantêm as regras anteriores. Cada trilha gera uma consulta independente; resultados repetidos são deduplicados antes da análise. Backend exige contexto de servidor e Java/Python, aceitando estágio e júnior. Dados (análise, ciência, engenharia e BI) e cibersegurança aceitam somente estágio. Senioridade ausente não é presumida. Os filtros adicionais continuam valendo quando preenchidos; `minimumScore: 0` permite selecionar pelas trilhas sem usar a cobertura de habilidades como corte. Localizações vazias nas trilhas geram consulta sem localização imposta.

```bash
curl -X POST 'http://localhost:8080/api/jobs/collect?source=linkedin' \
  -H 'Content-Type: application/json' \
  -d '{"keywords":"Backend AND Java","location":"São Paulo","workModes":["REMOTE"],"seniorities":[]}'
```

Use `source=indeed` para a outra plataforma. `linkedin_indeed` é uma opção do robô que coordena duas coletas, não um terceiro coletor. Os critérios são obrigatórios para LinkedIn/Indeed; no fluxo normal, o robô os deriva do perfil, sem enviar contatos pessoais. Cargos e palavras-chave viram grupos de alternativas (`OR`) combinados (`AND`); sem ambos, usa habilidades. A coleta consulta a primeira localização preferida ou a cidade do candidato; outras preferências continuam na filtragem do motor.

A fonte LinkedIn aplica modalidade também na URL; ambas são filtradas pelo motor após a extração. Senioridade é lida do detalhe quando disponível ou do título; modalidade usa rótulos explícitos. Informação ausente é `UNSPECIFIED`, não um requisito ou modalidade presumida. Filtros estritos podem descartar vagas sem esses dados. A extração textual usa requisitos vazios quando a plataforma não os estrutura.

O LinkedIn aceita tanto os cartões tradicionais quanto o layout autenticado SDUI, que identifica vagas por `componentkey`. No SDUI, o coletor aguarda o detalhe da vaga solicitada e reúne os parágrafos e listas da seção “Sobre a vaga”, sem incluir o texto da empresa ou do perfil. Os testes usam HTML sintético sanitizado; páginas e dados da sessão pessoal não são versionados.

503 indica Selenium indisponível/ocupado, timeout, login/verificação/bloqueio ou layout inesperado. Uma busca conjunta parcialmente bem-sucedida retorna as vagas disponíveis e o aviso em `lastError`; ambas falhando retornam 503. Um resultado zero só é tratado como sucesso se houver indicação reconhecida de nenhuma vaga. O provedor não substitui falhas por demonstração.

## Acesso manual ao navegador

| Método | Caminho | Operação |
| --- | --- | --- |
| GET | /api/browser | Estado CLOSED/READY/MANUAL, origem, atividade, tempo e URL local do visualizador |
| POST | /api/browser/open | Preparar acesso manual mantendo a página; não navega para contornar bloqueios |
| POST | /api/browser/ready | Confirmar intervenção humana; recusa gates reconhecidos |
| POST | /api/browser/close | Encerrar e descartar sessão |
| GET | /api/browser/viewer-password | Senha do visualizador local, com no-store e restrição de origem |

Credenciais dos sites são digitadas no Chromium, sem endpoint para recebê-las. MANUAL impede novas navegações até confirmação explícita. Confirmação recusada retorna 409. A sessão pertence ao workspace local; não é um mecanismo multiusuário. Uma plataforma que continue negando acesso permanece indisponível.

O backend é Python/FastAPI; os endpoints e Problem Detail foram mantidos. Validação retorna 400, conflito 409 e dependência 503. `/actuator/health` foi preservado por compatibilidade e inclui `runtime: python`.
