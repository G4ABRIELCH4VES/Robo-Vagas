# Arquitetura da primeira versão

## Limites e fluxo

```mermaid
flowchart LR
    Browser["HTML / CSS / JS"] --> Nginx["Nginx :8080"]
    Nginx --> Profiles["profile-service"]
    Nginx --> Jobs["job-service"]
    Nginx --> Automation["automation-service"]
    Automation -->|HTTP| Profiles
    Automation -->|HTTP| Jobs
    Jobs --> Selenium["Selenium Grid / Chromium"]
    Selenium --> Sites["LinkedIn / Indeed públicos"]
    Jobs --> Providers["API Arbeitnow / importação"]
    Profiles --> PDB[("PostgreSQL profiles")]
    Jobs --> JDB[("PostgreSQL jobs")]
    Automation --> ADB[("PostgreSQL automation")]
```

1. O candidato cadastra informações e preferências no serviço de perfis.
2. O robô consulta o perfil e envia apenas critérios públicos (`JobSearch`) ao serviço de vagas: cargos/palavras-chave, localização e filtros. Nome, e-mail, telefone e currículo não entram na coleta.
3. O catálogo deduplica os registros no banco e devolve as vagas daquela coleta com seus UUIDs persistidos. O ciclo analisa esse retorno, evitando buscar uma página global do catálogo e filtrar a fonte só depois. A importação manual consulta o catálogo já filtrado por origem.
4. A estratégia de compatibilidade verifica os filtros e calcula a cobertura das habilidades.
5. O serviço registra todas as análises e gera currículos para vagas selecionadas sem candidatura anterior.
6. O currículo usa um snapshot das informações cadastradas e a candidatura fica em `AWAITING_ACTION`.
7. O candidato baixa o PDF, envia pela plataforma e registra comprovante e status no sistema.

A importação manual permite consumir vagas próprias sem criar um scraper arbitrário. Os adaptadores Selenium navegam nas buscas públicas e nas páginas de detalhe do LinkedIn e do Indeed. URLs de detalhes são validadas contra os domínios das plataformas e reconstruídas com IDs canônicos. O conector Arbeitnow realiza GET na API pública. Nenhum endpoint aceita um endereço para o backend executar requisições arbitrárias.

## Camadas e dependências

- `domain`: interfaces de persistência/integração, modelos de automação, regras de compatibilidade, transições e verificação do currículo.
- `application`: casos de uso, coordenação do ciclo e fronteiras transacionais.
- `infrastructure`: JDBC, HTTP, agendador e renderização do PDF.
- `web`: contratos REST, validação e tradução de requisições.

Há DTOs compartilhados para os contratos HTTP e pequenos utilitários de API em `contracts`. Nenhuma entidade de banco é compartilhada. A biblioteca inclui dependências Spring para erros e validação; não é um núcleo de domínio independente de frameworks. O monorepositório facilita a evolução conjunta dos contratos, mas mudanças incompatíveis ainda exigem versionamento e coordenação entre serviços.

## Design patterns e SOLID

| Princípio/padrão | Aplicação concreta |
| --- | --- |
| Strategy | `JobProvider` seleciona LinkedIn/Indeed/Arbeitnow; `MatchingStrategy` separa a política de compatibilidade. |
| Template Method | `SeleniumJobProvider` coordena limites, paginação e fechamento da sessão; cada plataforma define URLs e parsing. |
| Repository | `CandidateStore`, `JobStore` e `AutomationStore` escondem SQL dos casos de uso. |
| Adapter | Gateways HTTP, stores JDBC e renderizador PDF traduzem protocolos externos. |
| Injeção de dependências | Spring injeta implementações por interfaces e construtores. |
| S | Controladores tratam HTTP; serviços coordenam casos de uso; coletores, persistência e PDF possuem responsabilidades próprias. |
| O | Novos coletores e estratégias podem ser adicionados sem reescrever o ciclo. Uma nova fonte também exige atualizar validação, configuração e migração da lista de fontes permitidas. |
| L | Implementações de coleta produzem o mesmo contrato de vaga, sem atribuir permissão de envio; a execução não depende de um coletor específico. |
| I | Leitura de candidatos e operações de vagas usam gateways distintos; composição de currículo e matching são contratos próprios. |
| D | Casos de uso dependem de stores/gateways/estratégias; detalhes JDBC/HTTP ficam nos adapters. |

## Consistência e concorrência

Cada serviço tem seu banco PostgreSQL e credenciais locais de desenvolvimento. O banco não contém referências físicas a outro serviço: UUIDs referenciam os contratos externos. Flyway cria as tabelas e índices; a aplicação não recria o schema ao iniciar.

Os documentos completos são armazenados como texto JSON, com chaves, índices e restrições relacionais nas colunas consultadas. Isso simplifica os snapshots desta primeira versão; consultas analíticas complexas e evolução dos documentos persistidos precisarão de migrações específicas.

O catálogo usa índices únicos para URL canônica, identidade externa e hash de conteúdo. A coleta repetida preserva o primeiro registro encontrado; não atualiza automaticamente descrições ou disponibilidade. O hash inclui descrição para evitar agrupar anúncios distintos com mesmo título/empresa/local.

O ciclo bloqueia a linha do robô com `FOR UPDATE SKIP LOCKED` dentro de uma transação. Duas instâncias não processam o mesmo robô simultaneamente. Pausa/configuração concorrentes recebem HTTP 409 e podem ser repetidas após o ciclo; uma busca já em execução termina antes de poder ser pausada.

Análise, currículo, candidatura e evento inicial são gravados na mesma transação do serviço de automação. A restrição única `(candidate_id, job_id)` impede duplicar candidaturas. O serviço de vagas possui transação independente: se o ciclo falhar após a coleta, as vagas permanecem e o ciclo pode ser repetido com segurança.

As chamadas HTTP têm timeouts de conexão e leitura. Uma falha não troca a fonte por dados de demonstração. Na busca conjunta, uma falha de fonte é preservada como aviso se a outra fonte respondeu; se ambas falharem, o ciclo retorna 503. O último erro fica registrado; o agendador espera o intervalo configurado antes da próxima tentativa. Não há transação distribuída, mensageria ou garantia de entrega externa nesta versão.

O bloqueio transacional permanece durante as chamadas HTTP. Isso é adequado para o volume inicial, mas mantém uma conexão de banco ocupada por ciclo. Workers com leases e comunicação assíncrona serão necessários se a quantidade de candidatos/coletas crescer. O agendador percorre até 50 robôs de forma sequencial.

## Currículo, compatibilidade e candidaturas

Áreas excluídas prevalecem sobre o score. Listas vazias significam ausência de restrição. A comparação ignora acentos e caixa; usa limites de palavras para não tratar JavaScript como Java. Não existe interpretação semântica ou inferência por IA.

O candidato pode escolher livremente cargos/tipos de vaga (`desiredRoles`, no título) e conhecimentos/palavras-chave (`desiredKeywords`, no título, área, descrição ou requisitos). As opções de uma lista são alternativas; todos os grupos preenchidos precisam corresponder. Esses critérios não alteram as habilidades declaradas no perfil. Perfis antigos sem os campos novos mantêm listas vazias e o comportamento anterior. Uma edição vale para os próximos ciclos, sem reescrever o histórico.

Com requisitos estruturados, score = requisitos encontrados / requisitos totais × 100. Sem requisitos estruturados, score = habilidades do candidato encontradas no texto / habilidades cadastradas × 100. Listas vazias geram zero. Um requisito ausente reduz a pontuação e não descarta a vaga por si só.

O currículo prioriza habilidades citadas na vaga e preserva as experiências, projetos, formação e certificações fornecidos. As informações selecionadas são verificadas contra o perfil antes da persistência. Os snapshots não são reescritos quando o candidato edita o perfil. O sistema não verifica documentos profissionais externos; a fonte factual é o cadastro do próprio candidato.

```mermaid
stateDiagram-v2
    [*] --> AWAITING_ACTION
    AWAITING_ACTION --> SENT: envio manual com comprovante
    AWAITING_ACTION --> WITHDRAWN
    SENT --> INTERVIEW
    SENT --> REJECTED
    SENT --> HIRED
    SENT --> WITHDRAWN
    INTERVIEW --> REJECTED
    INTERVIEW --> HIRED
    INTERVIEW --> WITHDRAWN
```

Status finais não permitem novas transições. O registro de contratação não encerra o robô automaticamente: o candidato confirma a interrupção em **Encerrar**. Vagas demo não podem ser marcadas como enviadas. Ausência de permissão de envio leva sempre a ação manual, mesmo que o candidato tenha autorizado candidaturas automáticas.

## Evolução prevista

IA generativa deve implementar uma estratégia própria e manter a validação factual do currículo. Um provedor de envio precisará de autorização explícita da plataforma, consentimento persistido e evidência real de entrega. O fluxo atual não anuncia esses recursos como disponíveis.

A implantação pública depende de autenticação, autorização por candidato, gestão de segredos e operação com TLS. Paginação por cursor, atualização/expiração de vagas e perfis com alta concorrência são evoluções separadas; as listagens atuais têm limites documentados na API.


## Navegador e migração das fontes

O `job-service` usa Selenium 4.54.0 por `RemoteWebDriver`; o Chromium e seu driver ficam em container oficial separado, com uma sessão simultânea, timeout de sessão e limite de memória. O navegador é novo a cada coleta e é fechado em `finally`/`AutoCloseable`, inclusive após falha. Há limites por página, resultado e duração. Não há login automático, cookies de conta, alteração de identidade, resolução de CAPTCHA ou evasão de bloqueios. Bloqueio e ausência legítima de resultados são situações diferentes. O funcionamento real depende da resposta das plataformas; fixtures não comprovam disponibilidade externa.

`V2__selenium_job_sources.sql` expande as fontes aceitas, mantém o histórico e muda a fonte padrão para `linkedin_indeed`. Robôs legados em `demo` são pausados e passam à nova fonte; as demais configurações são preservadas. O frontend oculta os resultados demonstrativos anteriores, sem apagar bancos. O código antigo `demo` permanece aceito apenas pela restrição SQL para compatibilidade de dados; a API rejeita novas configurações e não há mais provedor de demonstração.

A atualização precisa entregar serviço de vagas, automação e frontend juntos pelo Compose; os corpos e respostas de coleta foram ampliados. Antes de atualizar, preserve um backup dos bancos e das configurações dos robôs. O teste de migração executa V1 com dados existentes e depois V2, verificando pausa, fonte manual e histórico. O retorno a imagens antigas exige uma versão que compreenda as fontes novas ou restauração coordenada do backup; trocar apenas a imagem antiga não desfaz V2 nem recupera estados anteriores dos robôs. Nenhuma limpeza do histórico faz parte desta mudança.
