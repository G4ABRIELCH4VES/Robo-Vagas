# Arquitetura

## Trilhas de carreira

O campo opcional `preferences.careerTracks` acrescenta regras de área/tecnologia/nível ao matching existente, sem alterar SQL ou apagar conhecimentos profissionais. Cada trilha tem sua consulta, evitando obrigar estágios em dados ou segurança a mencionar Java. A consulta sem localização é explícita quando uma trilha não tem locais configurados. A nota continua sendo cobertura textual; corte zero permite selecionar apenas pelas regras declaradas.

Na implantação, atualize primeiro job-service (aceita consultas sem localização), depois automation-service (leitor que aceita documentos antigos e novos), profile-service e por último frontend (escritores). Reiniciar job-service encerra a sessão temporária do navegador; o usuário precisa concluir novo acesso. Os bancos são preservados. Para voltar a uma versão anterior que rejeita campos desconhecidos, restaure o documento de preferências anterior ou remova `careerTracks` dos documentos afetados antes de voltar os leitores; não apague perfis, currículos ou candidaturas.

```mermaid
flowchart LR
    UI[HTML / CSS / JS] --> Nginx
    Nginx --> Profiles[FastAPI: perfis]
    Nginx --> Jobs[FastAPI: vagas]
    Nginx --> Automation[FastAPI: automação]
    Automation -->|HTTP| Profiles
    Automation -->|HTTP| Jobs
    Jobs --> Selenium[Chromium / Selenium Grid]
    Human[Usuário: login e verificação] -->|noVNC local| Selenium
    Profiles --> PDB[(PostgreSQL profiles)]
    Jobs --> JDB[(PostgreSQL jobs)]
    Automation --> ADB[(PostgreSQL automation)]
```

## Camadas e patterns

`models.py` contém contratos Pydantic; `domain.py` concentra matching, consulta, identidade e verificação factual; stores encapsulam SQL. Perfis, vagas e automação têm fábricas FastAPI, processos e bancos separados. Gateways HTTP traduzem os contratos, sem consultas cruzadas aos bancos.

Strategy é aplicada nos coletores e em `MatchingStrategy`. `SeleniumProvider` coordena paginação, limites e sessão, delegando URLs/parsing às plataformas (Template Method). Stores e gateways são Repository/Adapter. Construtores/fábricas recebem dependências substituíveis em testes. O monorepositório compartilha contratos; mudanças incompatíveis exigem entrega coordenada.

## Consistência

Envios usam uma fila separada do ciclo de coleta para não manter a requisição da busca aberta durante formulários externos. A candidatura e o estado `SUBMITTING` são commitados antes da chamada HTTP. O banco de vagas aplica a migração aditiva `V2__browser_submissions.sql` e marca a tentativa por UUID antes de controlar o navegador. Sucesso exige confirmação nova no diálogo; falhas após o clique ficam incertas e não são repetidas. Não há garantia de entrega exatamente uma vez entre banco e plataforma: interrupções são expostas para verificação humana, preservando o histórico.

Para implantação, faça backup dos bancos e atualize job-service antes de automation-service e frontend. A sessão temporária termina no reinício. Voltar ao código anterior à V2 exige restaurar backup compatível ou uma versão que reconheça a migração e os novos estados/campos; não remova marcações de envio para forçar repetição. Uma tentativa `SUBMITTING` remanescente deve ser conferida na plataforma, sem reinício automático.

O banco preserva restrições únicas de identidade das vagas e candidato/vaga. Análise, currículo, candidatura e evento inicial são transacionais; o serviço de vagas possui transação própria. O ciclo usa `FOR UPDATE SKIP LOCKED`; concorrência recebe 409. As chamadas HTTP ainda ocorrem com o lock aberto, consumindo uma conexão: workers com leases são evolução separada. O agendador de lifespan processa até 50 robôs sequencialmente; Uvicorn usa um worker.

Coletas externas devolvem as vagas do ciclo com seus UUIDs persistidos. A origem manual é filtrada antes do limite de 1000. O catálogo mantém o primeiro anúncio deduplicado; atualização, expiração e múltiplas proveniências permanecem pendentes.

## Acesso manual

`BrowserManager` gerencia uma sessão temporária e lock exclusivo, com estados `CLOSED`, `READY` e `MANUAL`. Bloqueio/login/verificação preserva a página e impede novas navegações automáticas. O usuário acessa noVNC e confirma por endpoint explícito. A confirmação inspeciona o domínio/página atual e recusa gates reconhecidos; não garante que toda a plataforma esteja autenticada ou aceitará a próxima busca.

A pessoa realiza login e verificações. Não há automação de CAPTCHA, stealth, rotação de identidade, exportação de cookies ou credenciais de contas na API. A sessão expira após 30 minutos ou encerramento. O visualizador usa senha aleatória em `.env`, interface local, resposta sem cache e restrição de origem. É uma sessão do workspace pessoal; uma implantação multiusuário precisaria de isolamento e autenticação próprios.

O coletor distingue resultado vazio reconhecido de layout desconhecido, timeout e bloqueio. Falha parcial retorna aviso; ambas as fontes falhando retornam 503. URLs são reconstruídas por IDs e validadas contra os domínios das plataformas. Limites padrão: 10 vagas, duas páginas, 90 segundos por plataforma; consulta a primeira localização preferida ou a cidade do perfil.

## Matching e currículos

A composição do currículo mantém a base fixa do perfil e seleciona/ordena evidências para a vaga. A correspondência direta tem mais peso que ferramentas de apoio ao ordenar projetos; aliases conhecidos não acrescentam conhecimentos novos. Hard skills vêm somente de `profile.skills`; até quatro soft skills vêm de `profile.qualities`. Resumo, idiomas e links são opcionais e verificados contra o cadastro. O PDF escapa o texto fornecido, mantém fonte Unicode licenciada e usa colunas únicas com links HTTP(S).

O modelo do PDF é versionado no snapshot. Registros anteriores sem o campo continuam no modelo clássico, inclusive após atualização do gerador. A prévia é uma leitura; a regeneração só aceita candidaturas pendentes, preserva a linha anterior em `resumes` e não habilita envio. Candidaturas enviadas, em andamento ou incertas não recebem substituição do currículo. Análises históricas continuam sendo atualizadas pelo ciclo de busca/reavaliação, não pela ação de revisar currículo.

Implante os leitores novos (job-service e automation-service) antes dos escritores (profile-service e frontend). Não há migração SQL; documentos anteriores permanecem legíveis com defaults. Antes de rollback para código que rejeita os campos novos, restaure os documentos compatíveis a partir do backup ou use uma versão de transição que reconheça esses campos. PDFs pessoais e contextos de geração ficam em `output/pdf/` e `tmp/pdfs/`, ignorados pelo Git.

A política anterior foi preservada: exclusões prevalecem, listas vazias não restringem, grupos preenchidos precisam corresponder, com alternativas dentro de cada grupo. A comparação normaliza acentos/caixa e limites de palavras. Sem requisitos estruturados, a nota é a proporção de habilidades do perfil encontradas no texto. Isso não é interpretação semântica e ainda precisa de evolução. Filtros estritos descartam informação desconhecida.

O currículo é verificado contra o perfil antes de persistir; o PDF usa ReportLab, DejaVu Sans e paginação automática. Snapshots anteriores continuam legíveis. Candidaturas iniciam em `AWAITING_ACTION`; envio informado manualmente exige comprovante e permite `SENT`, depois entrevista/rejeição/contratação/retirada. Estados finais não permitem nova transição. Contratação não encerra o robô automaticamente e o sistema não envia candidaturas.

## Migração e retorno

Os SQL V1/V2 originais estão em `resources/sql/`. O inicializador reconhece versões Flyway bem-sucedidas, registra checksums em `python_schema_migrations` e usa advisory lock transacional. Não reaplica V1 nem reescreve documentos existentes. Em base vazia, aplica os mesmos SQL. Schema mais novo ou checksum alterado impede inicialização.

V2 mantém a migração anterior: robôs demonstrativos passam a `linkedin_indeed`, pausados; manual e Arbeitnow são preservados. O valor legado permanece no SQL para histórico, mas não há coletor nem configuração demonstrativa na API.

Testes cobrem V1 com documentos existentes, V1→V2, idempotência e rejeição de checksum/schema incompatível. A atualização local comparou hashes/quantidades após backup dos bancos. Nomes JSON e endpoints foram mantidos; datas usam ISO UTC com precisão de microssegundos do Python/PostgreSQL.

A tabela de migração Python é aditiva e não impede leitura por versões anteriores compatíveis com V2. O retorno depende de imagens compatíveis ou restauração coordenada do backup se houver mudanças posteriores. Trocar imagem não desfaz migrações nem restaura dados. O histórico Java continua no Git.
