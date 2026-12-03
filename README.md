# JobHunter

Primeira implementação do agente de empregabilidade descrito nos três PDFs da raiz. Backend em **Java 21 / Spring Boot 3.5.16**, frontend em **HTML, CSS e JavaScript**, e **Docker Compose** para executar toda a aplicação.

## Executar

Requisito: Docker Engine/Desktop com Compose.

```bash
cp .env.example .env
docker compose up -d --build --wait --wait-timeout 180
```

Acesse **http://localhost:8080**. Em **Meu perfil**, cadastre suas informações ou use **Preencher exemplo** e **Salvar perfil**. Em **Meu robô**, configure a fonte e execute um ciclo ou inicie a busca periódica. O exemplo é identificado como fictício; as vagas demonstrativas não recebem envios.

Nos filtros de vagas, clique em **Selecionar** para abrir o menu com checkboxes. Você pode marcar várias opções, pesquisar na lista, limpar a seleção ou adicionar uma opção personalizada nos campos livres. **Concluir** fecha o menu; **Salvar perfil** grava as escolhas. Os menus também funcionam com Tab, Espaço e Escape.

```bash
docker compose ps
docker compose logs -f automation-service
docker compose stop
docker compose start
```

Os dados ficam em três volumes persistentes. `docker compose down` remove os containers, mantendo os volumes. O agendamento funciona enquanto os serviços estiverem ligados e independe do navegador aberto. Configure outra porta com `FRONTEND_PORT` em `.env`.

Este é um workspace pessoal de desenvolvimento: a porta é publicada apenas em `127.0.0.1`, sem autenticação ou isolamento entre candidatos. Não publique essa versão diretamente na internet. Os bancos e as APIs internas não expõem portas no host.

## O que funciona

- Cadastro e edição de candidatos, informações profissionais e preferências.
- Campos livres para cargos/tipos de vaga e palavras-chave, em **Meu perfil → Que vagas você procura?**, aplicados pelo robô nos próximos ciclos.
- Coleta demonstrativa, importação manual via API e conector da API pública Arbeitnow.
- Deduplicação por identidade da fonte, URL sem parâmetros de rastreamento e impressão do conteúdo.
- Exclusão de áreas antes da pontuação; filtros por interesse, modalidade, localização e senioridade.
- Análise explicável, ordenada por pontuação, com correspondências e itens ausentes.
- Currículo direcionado à vaga, em PDF, usando exclusivamente dados cadastrados.
- Uma candidatura por candidato/vaga, histórico persistente e atualização manual de status.
- Início, pausa, encerramento e execução periódica do robô, com controle de concorrência no PostgreSQL.
- Interface responsiva com visão geral, oportunidades, perfil, candidaturas e configuração do robô.
- Migrações Flyway, validação de entrada, erros HTTP padronizados e health checks.

**Limites desta entrega:** a compatibilidade usa regras determinísticas, não IA generativa. Nenhum conector envia candidaturas automaticamente; o currículo fica aguardando ação do candidato mesmo com consentimento automático. O envio e o retorno das empresas são registrados manualmente. Integrações LinkedIn, Gupy, Glassdoor e Indeed dependem de acesso e permissões e ainda não estão implementadas.

A Arbeitnow consulta a primeira página da API, limitada a 100 vagas por coleta, com foco em Europa. Ela exige acesso externo do container; erros da fonte retornam HTTP 503, sem substituir os resultados por demonstração. Os registros importados não têm expiração automática; confira a disponibilidade na origem antes de se candidatar. Quando não há requisitos estruturados, a pontuação representa a presença das habilidades do perfil no texto, conforme a justificativa exibida.

## Organização

```text
contracts/            DTOs HTTP, validações e pequenos utilitários de API
profile-service/      Candidato, perfil profissional e preferências
job-service/          Plataformas/coleta, vagas e deduplicação
automation-service/   Robô, análises, currículos, candidaturas e histórico
frontend/             HTML/CSS/JS e proxy Nginx
docs/                 Arquitetura, rastreabilidade e contratos de API
scripts/smoke.py      Verificação do fluxo entre os containers
```

Cada microsserviço possui aplicação Spring, processo, banco, migrações e imagem próprios. `contracts` é uma biblioteca, não um quarto serviço. A comunicação é HTTP; não há consultas cruzadas aos bancos.

Veja [arquitetura e decisões](docs/architecture.md), [requisitos dos diagramas](docs/requirements.md) e [exemplos da API](docs/api.md).

## CI/CD

A esteira do GitHub Actions executa a suíte Java com PostgreSQL real, valida frontend e Compose, constrói o ambiente Docker e verifica o fluxo completo pelo smoke. Os relatórios e logs ficam disponíveis como artefatos da execução.

Em pull requests, a esteira valida as alterações. Após um push aprovado na `main`, publica as quatro imagens testadas no GitHub Container Registry, com tags do commit e `latest`. O arquivo `compose.registry.yml` permite instalar uma versão publicada sem compilar localmente. Deploy automático em servidor depende da definição do destino de hospedagem.

Veja [etapas, imagens, instalação e retorno de versões](docs/ci-cd.md).

## Verificar

Para compilar e testar fora dos containers, use **JDK 21**. O wrapper baixa o Maven; os testes de integração usam PostgreSQL real via Testcontainers e exigem Docker disponível.

```bash
# Exemplo no Linux, se o Java padrão ainda for 17:
export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"
./mvnw verify

# Com a aplicação executando:
python3 scripts/smoke.py
```

A suíte cobre validação, deduplicação, regras de compatibilidade, transições de status, veracidade do currículo, PDFs com múltiplas páginas, persistência e idempotência de ciclos. O smoke cria um candidato e uma vaga de teste identificados no ambiente local e grava os resultados em `tmp/`; não realiza envios externos.

O build Docker compila os testes, mas não os executa. Execute `./mvnw verify` para validar antes de distribuir alterações.

Se o Docker local apresentar falha de DNS durante o build, em Linux é possível construir com a rede do host, sem modificar o daemon:

```bash
docker build --network=host --build-arg SERVICE=profile-service -t jobhunter-profile-service .
docker build --network=host --build-arg SERVICE=job-service -t jobhunter-job-service .
docker build --network=host --build-arg SERVICE=automation-service -t jobhunter-automation-service .
docker compose build frontend
docker compose up -d --wait --wait-timeout 180
```

Essa alternativa resolve apenas o download de dependências no build. Para usar a Arbeitnow, a rede dos containers também precisa resolver nomes e acessar HTTPS.

## Referências técnicas

- [Requisitos do Spring Boot 3.5](https://docs.spring.io/spring-boot/3.5/system-requirements.html).
- [Migrações de banco no Spring Boot](https://docs.spring.io/spring-boot/3.5/how-to/data-initialization.html).
- [Documentação oficial da API Arbeitnow](https://documenter.getpostman.com/view/18545278/UVJbJdKh).
- [Condições da Arbeitnow](https://www.arbeitnow.com/terms).

Os PDFs originais foram preservados. A fonte DejaVu Sans é incluída para geração de PDFs com acentos; sua licença está em `automation-service/src/main/resources/fonts/LICENSE.txt`.

