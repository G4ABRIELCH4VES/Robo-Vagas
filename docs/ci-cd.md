# Integração e entrega contínuas

A esteira está em [.github/workflows/ci-cd.yml](../.github/workflows/ci-cd.yml) e aparece na aba **Actions** com o nome **CI/CD**.

## Quando executa

- Pull requests destinados à `main`: testes, build Docker e smoke entre serviços.
- Push na `main`, inclusive merge de PR: as mesmas verificações, seguidas da publicação das quatro imagens no GitHub Container Registry.
- Execução manual por `workflow_dispatch`: validação completa, sem publicação de imagens.

Uma falha nos testes ou no smoke impede a publicação. A execução de PR tem permissões de leitura e não recebe credenciais de publicação. Actions externas estão fixadas por SHA, com a versão correspondente indicada em comentário.

## Etapas e evidências

| Job | Verificações | Artefatos |
| --- | --- | --- |
| Tests and validation | Java 21, Maven Wrapper, testes unitários e PostgreSQL real via Testcontainers; sintaxe JS/Python; configurações Compose local e de imagens | Relatórios Surefire/Failsafe, por 14 dias |
| Frontend browser tests | Chromium e Playwright: cadastro em etapas, validação HTML5, proteção contra perda de alterações, configuração e busca, teclado e navegação responsiva em 320, 390, 768 e 1440 pixels | Relatório HTML e, em falhas, capturas e traces, por 14 dias |
| Docker integration | Build dos três microsserviços e do frontend, três bancos, Selenium/Chromium, health checks, página inicial, fluxo completo do smoke com importação manual de fixtures e smoke do cliente Java contra Chromium real | Logs, estado dos containers, resultado do smoke e currículo PDF fictício, por 14 dias |
| Publish tested images | Após sucesso na main: carrega e publica exatamente as imagens aprovadas no smoke, sem recompilar | Imagens no GHCR, identificadas pelo commit |

Os testes e o smoke usam informações fictícias. O smoke não acessa plataformas externas nem envia candidaturas reais. O agendador recebe intervalo de verificação de uma hora na CI para evitar concorrência com as verificações de início/pausa.

Os testes de navegador executam em paralelo à suíte Java, com respostas de API simuladas. A integração Docker só começa depois de ambos os jobs passarem. O frontend continua em HTML, CSS e JavaScript sem framework; Node.js e Playwright são ferramentas de teste e não entram na imagem Nginx.

O projeto Compose da CI chama-se `jobhunter-ci`, usa a porta local `18080` e volumes próprios. Ao terminar, a esteira remove apenas esse ambiente. O workspace pessoal utiliza o projeto `jobhunter` e seus volumes permanecem separados.

O artefato intermediário `runtime-images`, usado entre os jobs de integração e publicação na main, é retido por dois dias. Se ele expirar antes de uma repetição manual de jobs, execute novamente a esteira completa.

## Imagens entregues

Para este repositório, os endereços são:

```text
ghcr.io/g4abrielch4ves/robo-vagas/profile-service
ghcr.io/g4abrielch4ves/robo-vagas/job-service
ghcr.io/g4abrielch4ves/robo-vagas/automation-service
ghcr.io/g4abrielch4ves/robo-vagas/frontend
```

Cada imagem recebe:

- `sha-<commit completo de 40 caracteres>`: versão específica produzida pela execução.
- `latest`: referência móvel para uma execução aprovada da main.

Primeiro são publicadas as quatro tags de commit; depois são atualizadas as referências `latest`. Para instalar e retornar versões, use sempre o mesmo `sha-...` nos quatro serviços. Não regrave tags de commit manualmente.

A publicação usa o `GITHUB_TOKEN` gerado pelo GitHub, com `packages: write` apenas no job de entrega. Não é preciso cadastrar um token pessoal para esse job. A disponibilidade e a visibilidade dos pacotes dependem das configurações do GitHub Packages da conta/repositório.

## Instalar uma versão publicada

O arquivo [compose.registry.yml](../compose.registry.yml) substitui as imagens da aplicação, reutilizando bancos, volumes, rede e health checks de `compose.yml`. Ele exige `IMAGE_PREFIX` e `IMAGE_TAG`; não assume uma versão silenciosamente.

Após a primeira execução aprovada na main publicar as imagens:

```bash
export IMAGE_PREFIX=ghcr.io/g4abrielch4ves/robo-vagas
export IMAGE_TAG=sha-COLOQUE_AQUI_O_COMMIT_COMPLETO_PUBLICADO
docker compose -f compose.yml -f compose.registry.yml config --quiet
docker compose -f compose.yml -f compose.registry.yml up -d --no-build --pull always --wait --wait-timeout 180
```

Se os pacotes forem privados, autentique o Docker no GHCR com uma conta autorizada a lê-los antes do comando. Não coloque tokens em arquivos versionados.

O frontend mantém o acesso em `http://localhost:8080` por padrão. Essa instalação continua com as características do workspace local: não é uma implantação pública com autenticação e TLS.

## Retornar a uma versão

Aponte `IMAGE_TAG` para o commit publicado anteriormente e repita o comando `up`. Os dados são preservados. Verifique a compatibilidade das migrações de banco antes de retornar imagens; esse procedimento não desfaz migrações nem restaura dados. A alteração de preferências deste PR é aditiva e não exige migração SQL.

## Limite atual da entrega

A publicação no GHCR é a etapa de entrega contínua. Ainda não há um destino de hospedagem ou servidor configurado no repositório para instalação automática. A esteira não inventa um deploy de produção e não depende de credenciais fictícias de SSH ou hospedagem.

Não é necessário fazer merge de uma versão com CI falhando para ativar as verificações: o próprio PR executa os jobs de testes e integração. O job de publicação fica reservado aos pushes aprovados na main.

## Reproduzir localmente

```bash
# JDK 21 e Docker disponíveis
./mvnw --batch-mode --no-transfer-progress verify
node --check frontend/app.js
python3 -m py_compile scripts/smoke.py
docker compose config --quiet

# Interface isolada, com Node.js 22 e Python 3
cd frontend-tests
npm ci
npx playwright install --with-deps chromium
npm test
cd ..

# Ambiente isolado; não usa os volumes do workspace pessoal
export COMPOSE_PROJECT_NAME=jobhunter-ci
export FRONTEND_PORT=18080
export SELENIUM_PORT=14444
export ROBOT_POLL_MS=3600000
docker compose up -d --build --wait --wait-timeout 180
python3 scripts/smoke.py http://127.0.0.1:18080

# Remove somente o projeto jobhunter-ci, com seus dados fictícios
docker compose down --volumes --remove-orphans
```

Os relatórios de testes ficam em `*/target/surefire-reports/`. No GitHub, consulte os artefatos da execução e os logs de cada job. A coleta real do LinkedIn, Indeed e Arbeitnow não é uma dependência da CI, pois disponibilidade externa e alterações nos anúncios tornariam a validação instável.

## Referências

- [Publicar imagens Docker com GitHub Actions](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images).
- [Publicar pacotes com GITHUB_TOKEN](https://docs.github.com/en/packages/managing-github-packages-using-github-actions-workflows/publishing-and-installing-a-package-with-github-actions).

O smoke importa vagas de teste somente no ambiente isolado da CI, pela API manual; produção não possui um coletor de demonstração. O teste `SeleniumBrowserSmokeTest` lê páginas `data:` locais no Chromium real, verifica execução de JavaScript, detecção de bloqueio e reabertura de sessões. Parsing das plataformas usa fixtures, e falha parcial é coberta no serviço de automação e no navegador. Esses testes não indicam que os sites aceitaram a coleta ao vivo.

A imagem oficial Selenium é uma dependência fixa do Compose e não é recompilada/publicada pelo projeto. As quatro imagens próprias continuam sendo as mesmas unidades de entrega. `SELENIUM_PORT=14444` isola a porta do Grid na CI.
