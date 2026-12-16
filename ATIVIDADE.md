# Atividade: adapte o agente a outro domínio

Entrega em uma semana, em dupla.

Adapte o esqueleto a uma das aplicações da tabela abaixo (exceto o analista de dados da aula) ou a um problema próprio com dados reais. A função `rodar` não muda: mudam as ferramentas, o prompt de sistema, os casos de teste e as guardas.

| Aplicação | O que o agente faz | Ferramentas típicas | Como avaliar |
|---|---|---|---|
| EDA e qualidade de dados | Perfila um dataset novo, aponta ausentes, duplicatas e outliers, escreve o relatório | Ler arquivo, estatísticas por coluna, executar pandas em sandbox, salvar relatório | Datasets com problemas plantados; contar quantos ele encontra |
| Experimentação de ML | Treina modelos de base, compara métricas e registra os experimentos | Carregar dados, treinar com validação cruzada, registrar no MLflow | Métrica em um holdout que o agente não vê; checar vazamento de dados |
| Monitoramento de modelos | Investiga um alerta de drift ou queda de métrica e propõe causa raiz | Consultar métricas, comparar distribuições, ler logs, abrir chamado | Incidentes históricos com causa conhecida |
| Diagnóstico de pipelines | Lê o log de um job que falhou (Airflow, dbt), localiza a causa e sugere a correção | Ler logs, consultar esquema, rodar testes de dados | Falhas reproduzidas em ambiente de teste |
| Pesquisa em documentos (RAG agêntico) | Responde perguntas sobre relatórios, artigos ou normas, com citação da fonte | Busca vetorial, ler trecho, busca na web | Perguntas com resposta e fonte esperadas |
| Extração de dados estruturados | Converte PDFs, notas fiscais ou laudos em tabelas validadas | Ler PDF ou OCR, validar esquema, gravar em tabela | Acerto por campo contra anotação manual |
| Relatórios recorrentes e dados públicos | Monta o relatório periódico de indicadores e cruza bases abertas (IBGE, INEP, INMET) | SQL, APIs públicas, gráficos, escrever documento, enviar com confirmação humana | Conferir os números contra a fonte oficial |

## Onde mexer no código

| O que muda | Onde |
|---|---|
| Ferramentas | `ferramentas.py` |
| Prompt de sistema | `SISTEMA` em `agente.py` |
| Casos de teste | `CASOS` em `avaliar.py` |
| Guardas | `PRECISA_CONFIRMAR` e as permissões de cada ferramenta |
| Provedor do modelo | `chamar_modelo` em `agente.py` |

## Entregáveis

1. Pelo menos três ferramentas próprias, com anotações de tipo e docstrings completas.
2. Prompt de sistema com papel, regras e formato da resposta.
3. Oito casos de teste com gabarito, com taxa de sucesso e média de passos em três execuções.
4. Uma guarda implementada (somente leitura, confirmação humana ou limite) e um teste de injeção indireta documentado.
5. README com instruções para rodar, limitações conhecidas e a trajetória comentada de um caso que falhou.

## Critério de avaliação

Funcionamento 40%, qualidade das ferramentas 20%, avaliação 20%, segurança 20%.
