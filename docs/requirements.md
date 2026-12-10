# Rastreabilidade dos diagramas

Fontes: `01_diagrama_de_classes.pdf` (2 páginas), `02_diagrama_de_casos_de_uso.pdf` (2 páginas), `03_fluxograma_operacional.pdf` (3 páginas), preservados na raiz.

## Classes conceituais

| Classe do diagrama | Implementação |
| --- | --- |
| Candidato, PerfilProfissional, Preferencias | Candidate/ProfessionalProfile/Preferences (Pydantic); serviço Python de perfis |
| PlataformaEmprego, Vaga | JobProvider e Job; job-service |
| RoboBusca | Robot, AutomationService e loop de lifespan |
| InteligenciaArtificial | MatchingStrategy e compose_resume; implementações determinísticas |
| AnaliseCompatibilidade | Analysis |
| Curriculo | Resume, compose_resume/verify_resume e render_pdf |
| Candidatura | Application, transições validadas e History |

A UML é conceitual: os limites dos serviços agrupam responsabilidades e as associações entre bancos são representadas por UUID/HTTP.

## Requisitos funcionais

| Requisito | Situação nesta versão |
| --- | --- |
| RF01 Cadastro de candidato | Implementado |
| RF02 Habilidades e qualidades | Implementado |
| RF03 Áreas de interesse e exclusão | Implementado |
| RF04 Pesquisa automática | Coletores públicos LinkedIn/Indeed com Selenium e filtros do perfil; acesso real sujeito a bloqueios. Arbeitnow permanece na API. |
| RF05 Extração e armazenamento | Implementado para os conectores disponíveis e importação manual |
| RF06 Deduplicação | Implementado com restrições no PostgreSQL |
| RF07 Descartar áreas indesejadas | Implementado antes do matching |
| RF08 Compatibilidade com IA | Parcial: pontuação determinística; IA generativa pendente |
| RF09 Ordenar por relevância | Implementado |
| RF10 Currículo por vaga | Implementado com template factual |
| RF11 PDF | Implementado, incluindo paginação e fonte com acentos |
| RF12 Validar informações da IA | Parcial: validação do template contra o perfil; IA não conectada |
| RF13 Candidatura automática autorizada | Pendente: fontes atuais não autorizam envio; ação manual |
| RF14 Histórico | Implementado |
| RF15 Retorno das empresas | Atualização manual; ingestão automática de retornos pendente |
| RF16 Iniciar/pausar/encerrar | Implementado |
| RF17 Periodicidade | Implementado no backend com estado persistido |

## Regras de negócio

- RN01: perfil e preferências orientam o filtro das vagas coletadas.
- RN02: exclusões são verificadas antes da compatibilidade.
- RN03: currículo construído e validado exclusivamente a partir dos dados cadastrados.
- RN04: cada candidatura possui snapshot próprio de currículo.
- RN05: índice único candidato/vaga e ciclos idempotentes.
- RN06: requisito ausente reduz pontuação; o limite configurado determina a seleção.
- RN07: comandos explícitos de controle do robô.
- RN08: coleta por Selenium nas plataformas e API Arbeitnow; bloqueios e login são informados. Envio opcional e autorizado somente por formulário reconhecido da Candidatura simplificada do LinkedIn; demais casos são manuais. Confirmação externa é obrigatória para registrar sucesso automático; resultado incerto não é repetido.
- RN09: agendamento continua enquanto RUNNING; a decisão de encerrar é do candidato.


Backend ativo: Python 3.13/FastAPI. O acesso manual ao Selenium permite concluir login/verificação; automação aguarda e não resolve proteções por conta própria. A migração preserva SQL, contratos e documentos existentes.
