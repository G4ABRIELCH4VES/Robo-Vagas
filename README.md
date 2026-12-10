# JobHunter

Microsserviços em **Python 3.13, FastAPI e Selenium**, frontend em **HTML/CSS/JavaScript**, PostgreSQL e Docker Compose. Os três PDFs originais da raiz orientam o domínio; currículos usam somente informações cadastradas.

## Executar

Requisitos: Docker com Compose e Python 3 para preparar a configuração local.

```bash
python3 scripts/setup_env.py
docker compose up -d --build --wait --wait-timeout 180
```

Acesse **http://localhost:8080**. Preencha **Seus dados → Conhecimentos → Vagas desejadas** e clique em **Salvar perfil e continuar**. Em **Meu robô**, escolha LinkedIn, Indeed ou ambos e use **Salvar e buscar vagas**. Os campos aceitam diferentes profissões, com menus de checkboxes, pesquisa e opções personalizadas. Filtros adicionais ficam recolhidos sem perder valores. Alterações não salvas são protegidas ao navegar ou trocar de perfil.

## Acesso ao LinkedIn e Indeed

O bloqueio dos sites independe da linguagem. Quando detecta login, verificação ou Access Denied, o sistema mantém a página aberta e aguarda uma ação humana:

1. Em **Meu robô**, clique em **Preparar navegador** e **Copiar senha do visualizador**.
2. Use **Abrir janela**. Cole a senha do visualizador quando solicitada. No Chromium, acesse LinkedIn e Indeed normalmente e conclua os logins/verificações exigidos pelos sites.
3. Volte ao JobHunter e clique em **Concluí o acesso**. A confirmação é recusada se a página atual ainda mostrar um bloqueio reconhecido.
4. Execute a busca novamente. **Encerrar acesso** descarta a sessão.

A senha do visualizador é gerada por `scripts/setup_env.py` e fica em `.env` com permissão restrita. Ela é diferente das senhas das plataformas, digitadas diretamente no Chromium. O backend não recebe nem grava esses campos de login. O controle da sessão fica na memória do serviço; o perfil temporário do Chromium fica no container, sem exportação de cookies para a API ou volume persistente. O acesso expira após 30 minutos de inatividade e não é recuperado pelo backend após um reinício.

O visualizador está em **http://localhost:7900** e o Grid em **http://localhost:4444**, publicados somente em `127.0.0.1`. Configure `SELENIUM_VIEW_PORT` e `SELENIUM_PORT` se houver conflito. A API da senha usa `no-store`; os controles rejeitam chamadas de navegador originadas de sites externos.

**Limite real:** acesso manual não garante liberação. Se a plataforma continuar negando acesso, a coleta permanece indisponível. Não há resolução automática de CAPTCHA, alteração de identidade ou evasão de bloqueios. Os testes usam páginas controladas e não comprovam extração ao vivo.

## Funcionalidades e limites

O currículo separa **base fixa** (contatos, formação, resumo cadastrado, idiomas e links) de **conteúdo direcionado à vaga** (objetivo, hard skills e prioridade de projetos/experiências). Cadastre conhecimentos técnicos em **Hard skills** e competências comportamentais em **Soft skills**. Somente fatos do perfil são usados; não há inferência de fluência, matrícula, certificação ou tempo de experiência.

Em **Candidaturas**, abra **Prévia com dados atuais** para conferir um PDF sem modificar a candidatura. **Atualizar currículo** gera outra versão somente para candidaturas pendentes, preserva a anterior e não envia nem recoloca automaticamente na fila. O modelo clássico continua sendo usado pelos snapshots antigos; o modelo novo contém tipografia e seções próprias para hard/soft skills.

- Cadastro/edição de perfis, conhecimentos e preferências livres de cargos e palavras-chave.
- Coletores Selenium de LinkedIn e Indeed, com paginação, leitura de detalhes, URLs validadas e deduplicação.
- Consulta por alternativas de cargos/palavras-chave; sem ambos, usa habilidades. A localização consultada é a primeira preferência ou a cidade do perfil. Os demais filtros são aplicados pelo motor.
- Padrão de até **10 vagas por consulta de trilha/fonte**, duas páginas e orçamento de 90 segundos, além dos tempos de navegação e abertura. `SCRAPING_MAX_JOBS` aceita 1–25. Três trilhas geram três consultas por fonte. A busca não cobre todo o catálogo dos sites.
- Resultado parcial com aviso se uma fonte responder; erro explícito se ambas falharem. Não há fallback demonstrativo.
- Filtros de exclusão, modalidade, localização e senioridade; pontuação determinística e justificativas. A política anterior foi preservada na migração; IA generativa não está conectada.
- Currículo factual em PDF, histórico e envio opcional pela Candidatura simplificada do LinkedIn. Perguntas obrigatórias sem fatos cadastrados pausam o navegador; contatos são preenchidos pelos dados atuais. Sites externos e Indeed permanecem manuais.
- Controle e agendamento persistidos enquanto os containers estiverem ligados. Uma coleta em andamento termina antes de poder pausar o robô.
- Importação manual e Arbeitnow permanecem na API para compatibilidade; a interface oferece LinkedIn e Indeed.

**Envio automático limitado e verificável:** autorize no perfil para que candidaturas selecionadas entrem na fila. O robô tenta uma por vez, com o navegador disponível, e só registra `SENT` após nova confirmação no diálogo do LinkedIn. Resultado incerto fica separado e não é repetido automaticamente. Pendências e motivos aparecem em **Candidaturas**; **Tentar envio automático** permite nova tentativa explícita somente quando nenhum envio ficou incerto. A tela se atualiza a cada 15 segundos. O envio manual continua disponível e requer comprovante para ser registrado.

Retorno de empresas, ETL temporário, atualização/expiração de vagas e autenticação multiusuário ainda não estão implementados. Histórico demonstrativo antigo permanece no banco e é ocultado na interface.

## Organização

```text
backend/jobhunter/models.py       Contratos Pydantic
backend/jobhunter/domain.py       Matching, consulta, identidade e currículo factual
backend/jobhunter/database.py     Pool PostgreSQL e migrações
backend/jobhunter/stores.py       Adaptadores de persistência
backend/jobhunter/profiles/       Serviço de perfis
backend/jobhunter/jobs/           Coletores, Selenium e acesso manual
backend/jobhunter/automation/     Ciclos, PDFs e candidaturas
backend/jobhunter/resources/      SQL e fonte licenciada
backend/tests/                   Testes Python e fixtures
frontend/                        HTML/CSS/JS e Nginx
frontend-tests/                  Testes Playwright
scripts/                         Configuração e smoke entre serviços
```

Cada serviço tem processo, banco e imagem próprios, comunicando por HTTP. Selenium isola o Chromium do processo Python. Strategy, Template Method, Repository e Adapter são aplicados nos coletores, matching, stores e gateways. Construtores/fábricas recebem dependências substituíveis em testes. Veja [arquitetura](docs/architecture.md), [API](docs/api.md), [requisitos](docs/requirements.md) e [CI/CD](docs/ci-cd.md).

## Desenvolvimento e testes

Use **uv 0.12.17**. O lock fixa versões; `uv sync` cria `.venv`.

```bash
uv sync --frozen
uv run ruff check backend scripts/setup_env.py
uv run pytest -m 'not selenium'

# Selenium executando; somente páginas locais controladas
SELENIUM_TEST_URL=http://127.0.0.1:4444 uv run pytest -m selenium

cd frontend-tests
npm ci
npx playwright install --with-deps chromium
npm test
```

Os testes de persistência criam e removem um PostgreSQL temporário via Docker. Não usam os bancos pessoais. Playwright simula APIs e o teste Selenium real usa páginas `data:`, sem navegar nas plataformas. O smoke importa fixtures no ambiente em que for executado: use o projeto isolado da [CI/CD](docs/ci-cd.md).

## Dados e migração para Python

Serviços, volumes, tabelas, IDs, endpoints e campos JSON foram mantidos. O inicializador reconhece Flyway V1/V2 e registra checksums em `python_schema_migrations`, sem reaplicar tabelas ou reescrever documentos. Em bancos vazios, aplica os SQL originais. Schema mais novo e checksum alterado impedem a inicialização.

A atualização local criou backups em `tmp/pre-python-backup/`. Hashes e quantidades confirmaram documentos iguais nos três bancos após a troca. O código Java anterior permanece no histórico Git. O retorno exige imagens compatíveis com o schema e avaliação de mudanças posteriores; trocar a imagem não restaura dados.

```bash
docker compose ps
docker compose logs -f job-service
docker compose stop
docker compose start
```

`docker compose down` preserva volumes; não use `--volumes` no workspace pessoal. O agendamento independe da interface aberta, mas uma verificação pendente exige ação humana. Este é um workspace local sem autenticação/isolamento entre candidatos ou TLS; não é uma implantação pública.

Se houver falha de DNS em builds Docker locais, pode-se compilar com a rede do host:

```bash
docker build --network=host --build-arg SERVICE=profile-service -t jobhunter-profile-service .
docker build --network=host --build-arg SERVICE=job-service -t jobhunter-job-service .
docker build --network=host --build-arg SERVICE=automation-service -t jobhunter-automation-service .
docker compose build frontend
docker compose up -d --no-build --wait --wait-timeout 180
```

## Referências

- [FastAPI em Docker](https://fastapi.tiangolo.com/deployment/docker/).
- [uv em Docker](https://docs.astral.sh/uv/guides/integration/docker/).
- [Selenium e clientes oficiais](https://www.selenium.dev/downloads/).
- [Selenium Docker e noVNC](https://github.com/SeleniumHQ/docker-selenium).

A fonte DejaVu Sans e sua licença estão em `backend/jobhunter/resources/fonts/`.
