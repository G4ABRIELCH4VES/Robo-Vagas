# Integração e entrega contínuas

Workflow: `.github/workflows/ci-cd.yml`, nome **CI/CD**. PRs para main, pushes na main e execução manual validam; apenas um push aprovado na main publica imagens no GHCR. Deploy em servidor depende de destino configurado.

| Job | Verificação | Evidências |
| --- | --- | --- |
| Tests and validation | Python 3.13, uv com lock congelado, Ruff, pytest com PostgreSQL temporário; contratos e migrações; sintaxe JS e Compose | JUnit e cobertura por 14 dias |
| Frontend browser tests | Cadastro, proteção de rascunhos, fontes, bloqueios, acesso manual, teclado e responsividade | Relatório HTML, capturas e traces de falhas por 14 dias |
| Docker integration | Quatro imagens próprias, oito serviços, smoke entre serviços e cliente Python com Chromium real | Logs, PDF/resultado do smoke e JUnit Selenium por 14 dias |
| Publish tested images | Na main: publica as mesmas imagens testadas, sem recompilar | GHCR com tag por commit e latest |

Actions estão fixadas por SHA. Escrita de pacotes é limitada ao job de entrega. A imagem oficial Selenium é uma dependência fixa do Compose; não é republicada pelo projeto.

## Isolamento

Os testes de envio usam somente formulários locais controlados. O Chromium real valida upload de currículo fictício, atualização de contato pré-preenchido, nova confirmação no diálogo, ausência de confirmação e pausa diante de perguntas obrigatórias desconhecidas mesmo com resposta padrão. Os testes de banco verificam marcações duráveis antes da ação externa, proteção contra repetição e continuidade da fila diante de currículos antigos ou candidaturas sem autorização. Playwright verifica a distinção entre envio confirmado e incerto e a ausência de botão de repetição no estado incerto. Nenhuma candidatura real é enviada pela CI.

CI usa `jobhunter-ci`, frontend 18080, Grid 14444 e visualizador 17900, com volumes próprios e limpeza ao final. O script de configuração gera senha do visualizador sem exibi-la. Testes de banco criam PostgreSQL temporário; Playwright simula APIs. O smoke importa fixtures apenas no ambiente isolado. Selenium real usa páginas data: controladas para validar JavaScript, preservação do bloqueio e suspensão de navegações. Os testes não acessam plataformas nem comprovam disponibilidade ao vivo.

```bash
python3 scripts/setup_env.py
uv sync --frozen
uv run ruff check backend scripts/setup_env.py
uv run pytest -m 'not selenium'

export COMPOSE_PROJECT_NAME=jobhunter-ci
export FRONTEND_PORT=18080
export SELENIUM_PORT=14444
export SELENIUM_VIEW_PORT=17900
export ROBOT_POLL_MS=3600000
docker compose up -d --build --wait --wait-timeout 180
python3 scripts/smoke.py http://127.0.0.1:18080
SELENIUM_TEST_URL=http://127.0.0.1:14444 uv run pytest -m selenium
# Somente para o projeto isolado jobhunter-ci:
docker compose down --volumes --remove-orphans
```

## Instalar imagens publicadas

Imagens: `ghcr.io/g4abrielch4ves/robo-vagas/{profile-service,job-service,automation-service,frontend}`, com `sha-<commit completo>` e latest.

```bash
python3 scripts/setup_env.py
export IMAGE_PREFIX=ghcr.io/g4abrielch4ves/robo-vagas
export IMAGE_TAG=sha-COMMIT_PUBLICADO
docker compose -f compose.yml -f compose.registry.yml up -d --no-build --pull always --wait --wait-timeout 180
```

Use a mesma tag de commit nos quatro serviços. PR aprovado não publica automaticamente. Pacotes privados exigem login Docker autorizado. O artefato intermediário de imagens dura dois dias.

Para retornar uma versão, escolha tag compatível com o schema e revise o backup. Os volumes são mantidos; o comando não desfaz migrações nem recupera dados alterados. Veja a compatibilidade da migração Python em [arquitetura](architecture.md).
