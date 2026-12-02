# Pessoa 2 — Evolução probabilística de pacientes na UTI

## Responsabilidade e arquivos

A evolução sorteia se uma chegada solicita UTI e, para um episódio de internação, se o paciente permanece ou sai a cada intervalo de oito horas. A atribuição de leitos, a elegibilidade sob reserva e os motivos de transferência são calculados pelos módulos da equipe.

| Arquivo | Papel |
| --- | --- |
| `scripts/verificar_cobertura.py` | Valida a chave das visitas e mede cobertura de triagem e internação. |
| `scripts/extrair_parametros.py` | Calcula numeradores, denominadores, frequências e indicadores de qualidade. |
| `scripts/gerar_parametros_problog.py` | Valida as tabelas, aplica os mínimos de uso e escreve os parâmetros do ProbLog. |
| `model/evolucao.pl` | Modela a solicitação, a cadeia de permanência e as liberações de UTI. |
| `model/evolucao_alocacao.pl` | Conecta os predicados da evolução aos contratos de `allocation.pl`. |
| `scripts/executar_integracao.py` | Carrega os módulos no ProbLog e agrupa as provas de cada par de paciente e leito. |
| `scenarios/evolucao_demo.pl` | Demonstra a evolução com perfis fictícios e as frequências das demos. |
| `tests/test_parametros.py` e `tests/test_evolucao.py` | Verificam o processamento de dados e os resultados numéricos da inferência. |

## Como a coorte é construída

1. Cada linha de `edstays` representa uma visita. A triagem é ligada por `subject_id` e pelo `stay_id` da emergência com cardinalidade um para um. As visitas sem triagem, sem acuity ou com acuity fora de 1 a 5 são contadas por motivo.
2. As admissões são ligadas por `subject_id` e `hadm_id` com cardinalidade muitos para um. O relatório distingue falta de `hadm_id` de falta de correspondência em `admissions`. A coorte mantém uma linha por visita elegível. O `stay_id` de `icustays` só identifica um episódio na tabela de UTI.
3. `transfers` fornece unidade e timestamps. A lista de sete unidades em `UNIDADES_UTI` exclui unidades intermediárias. A extração verifica os horários e identifica a primeira entrada em unidade elegível na internação. Um vínculo ambíguo em transferências, a ausência de transferências com unidade registrada e um registro elegível presente só em `icustays` recebem indicadores diferentes de uma internação sem UTI elegível. [Documentação de transfers](https://mimic.mit.edu/docs/iv/modules/hosp/transfers.html) · [Documentação de icustays](https://mimic.mit.edu/docs/iv/modules/icu/icustays.html)
4. Para permanência, são unidos os intervalos contíguos ou sobrepostos de cada internação. Um intervalo incompleto ou um vínculo ambíguo pode ocultar parte da duração, então essas internações são excluídas da estimativa de permanência. Quando a entrada é utilizável e só falta a saída, a entrada ainda pode ser usada na estimativa de solicitação. `icustays` serve de referência para comparar internação e limites temporais exatos. A duração do modelo vem dos intervalos de `transfers`.

Os limites de `admittime` e `dischtime` são horários administrativos. A extração exclui transferências inteiramente fora do período da internação e preserva os limites originais quando há sobreposição. Na execução das demos, houve 2 entradas antes da admissão, 21 saídas depois da alta e 137 pares exatos entre 140 episódios de cada fonte. Três registros de `icustays` têm pelo menos um extremo fora da lista adotada.

## Solicitação e cobertura

`solicitacao_uti_24h` divide o número de visitas avaliáveis com primeira entrada elegível entre 0 e 24 horas, inclusive, pelo total de visitas avaliáveis. Uma entrada posterior a 24 horas e a ausência avaliada de UTI são resultados negativos. Um horário indeterminado, um vínculo ambíguo ou uma primeira entrada anterior à chegada exclui a visita do denominador. A entrada registrada na demo é uma referência observacional sujeita à prática e à disponibilidade de leitos daquele hospital. Necessidade clínica e solicitação médica direta exigiriam dados próprios.

Acuidade 1 e 2 definem `alta`. Acuidade 3, 4 e 5 definem `padrao`. O CSV registra as frequências observadas mesmo para amostra pequena. A conversão usa 30 como mínimo de visitas e exige que pelo menos 80% das visitas candidatas ao vínculo sejam avaliáveis, no total e em cada grupo com candidatas. Visitas candidatas têm triagem válida e `hadm_id` informado. Quando um grupo tem menos de 30 visitas avaliáveis e a cobertura permite usar os dados, os fatos usam a frequência geral, desde que sua amostra seja suficiente. Essa escolha assume que a frequência agregada é uma aproximação aceitável para o grupo pequeno. A origem fica registrada no arquivo gerado. Cobertura insuficiente interrompe a conversão.

Na execução das demos, houve 222 visitas, 207 triagens válidas e 160 visitas avaliáveis. A cobertura inicial de internação entre as triagens válidas foi 160/207. As outras 47 triagens válidas pertenciam a visitas sem `hadm_id`. Entre as 160 candidatas com `hadm_id`, todas tiveram vínculo e resultado avaliável. Houve 49 entradas nas primeiras 24 horas, 13 mais tardias e 98 sem registro elegível.

| Grupo | Numerador / denominador | Frequência observada |
| --- | ---: | ---: |
| Geral | 49 / 160 | 30,625% |
| Alta prioridade | 41 / 102 | 40,196% |
| Prioridade padrão | 8 / 58 | 13,793% |

## Permanência e relógio individual

Se `T` é a duração de um episódio, para o intervalo de `a` até `b` a estimativa é `P(T > b | T > a) = N(T > b) / N(T > a)`. Os limites são estritos. Um episódio de exatamente oito horas contribui ao denominador de 0–8 h e conta como saída até o fim desse intervalo. Com denominador zero, o CSV mantém a probabilidade vazia. Com menos de 30 episódios em risco em um intervalo requerido, a conversão encerra com erro. A probabilidade acumulada até um marco posterior é o produto das probabilidades condicionais ao longo do caminho.

| Intervalo no episódio | Numerador / denominador | Permanência condicional |
| --- | ---: | ---: |
| 0–8 h | 135 / 140 | 96,429% |
| 8–16 h | 129 / 135 | 95,556% |
| 16–24 h | 117 / 129 | 90,698% |
| 24–32 h | 94 / 117 | 80,342% |
| 32–40 h | 85 / 94 | 90,426% |
| 40–48 h | 74 / 85 | 87,059% |

No início do turno 1, a ocupação dos pacientes iniciais é observada. Cada turno decorrido soma oito horas à idade individual do episódio. Uma chegada admitida começa na idade zero, inclusive se entrar no turno 2 ou 3. O fim do turno 3 é observado na fronteira 4. Assim, um paciente que já tinha 24 horas no início do turno 1 precisa dos intervalos 24–32, 32–40 e 40–48 h para ser acompanhado até o encerramento. O cenário informa idades iniciais em múltiplos de oito. Para um cenário com idades maiores, ajuste `--horas-maximas` na extração e na conversão e verifique a amostra das novas faixas.

`solicita_uti/1` representa um sorteio por paciente. `solicita_uti_no_turno/2` reutiliza esse resultado no turno de chegada. Uma disjunção anotada compartilha o sorteio de cada intervalo entre `continua_uti/2` e `encerra_uti/2`, com probabilidades complementares. `presente_uti_apos/2` e `saiu_uti_no_intervalo/2` exigem presença no marco anterior. Dessa dependência decorre que um episódio encerrado permanece encerrado. [Semântica das disjunções anotadas em ProbLog](https://problog.readthedocs.io/en/latest/modeling_basic.html)

### Exemplo de três turnos com dados fictícios

| Fronteira | Paciente que inicia com 8 h de UTI no leito `uti1` |
| --- | --- |
| Início do turno 1 | Presença observada. A idade do episódio é de 8 h. |
| Início do turno 2 | A transição de 8 para 16 h mantém o paciente com chance de 0,5 e libera o leito com chance de 0,5. |
| Início do turno 3 | Se continuou, o paciente atravessa 16–24 h com chance condicional de 0,8. A chance acumulada de ainda ocupar o leito é `0,5 × 0,8 = 0,4`. A chance de liberação nesta fronteira é `0,5 × 0,2 = 0,1`. |

O teste também demonstra uma chegada no turno 2. Com solicitação de 0,5, admissão sempre que solicita no cenário isolado e permanência de 0,25 nas primeiras oito horas, sua chance de ocupar o leito no início do turno 3 é 0,125.

## Contratos de integração

| Predicado | Responsável e significado |
| --- | --- |
| `arrival(Paciente, Turno, Ordem)`, `priority(Paciente, Grupo)` | Cenário da equipe. O adaptador mapeia `high` e `standard` para `alta` e `padrao`. |
| `initial_occupation(Paciente, Leito)`, `idade_inicial_uti(Paciente, Horas)` | Cenário. A idade é informada para cada paciente que começa em leito de UTI. |
| `prob_solicitacao_uti/2`, `prob_permanencia_uti/3` | Arquivo gerado a partir dos CSVs agregados. Carregue o mesmo arquivo para ambas as políticas. |
| `requests_icu/2`, `stays_in_bed/2`, `leaves_bed/2` | Adaptador da evolução. A alocação combina os desfechos de permanência e saída com os pacientes que efetivamente ocupavam um leito. |
| `occupies_icu(Paciente, Leito, Turno)` | Alocação. Fornece a ocupação depois das decisões do turno e estabelece a admissão de uma chegada. |
| `mantem_leito_uti/3`, `libera_leito_uti/3` | Evolução. Mostram a retenção ou liberação do leito específico antes da nova alocação, usando a ocupação anterior. |
| `transferred/3`, `high_priority_without_icu/1` | Alocação e políticas. Permitem consultar consequências das decisões. |

Carregue `evolucao_alocacao.pl`, `allocation.pl`, `policies.pl`, o arquivo gerado e os fatos do cenário. Declare cada chegada com um turno e um grupo e selecione uma única `active_policy/1` por execução. No início de cada turno, a alocação mantém os ocupantes que continuam, retira os demais e processa as novas solicitações com as vagas atualizadas. O adaptador calcula o desfecho potencial em função de turnos anteriores. A alocação já verifica a ocupação anterior na fila e, assim, o adaptador pode fornecer o desfecho sem consultar a própria fila que está sendo construída.

Consulte `config_evolucao_uti_invalida` e espere probabilidade zero antes de usar os resultados. `problema_evolucao_uti/1` detalha parâmetros ausentes, inválidos ou conflitantes e inconsistências nos perfis. Informe uma ocupação e uma idade inicial por paciente já internado. Consultas de isolamento e enfermaria seguem os contratos de alocação. O cenário fornece `requests_ward/2` e eventuais permanências ou saídas de enfermaria e mantém as duas solicitações de destino mutuamente exclusivas para cada chegada. Os fatos de permanência da enfermaria seguem para a alocação de enfermaria e ficam fora da cadeia de evolução de UTI.

Os modelos dos colegas estão em branches próprias na versão em que esta integração foi validada. A integração da execução comparativa no cenário oficial e a montagem dos resultados das duas políticas dependem da incorporação dessas branches e dos cenários da equipe. As frequências são descritivas das demos e dependem da cobertura, da lista de unidades e da qualidade dos horários. O modelo usa a mesma distribuição de duração para todos os pacientes e assume que o tempo já cumprido é suficiente para selecionar a probabilidade de permanência.

## Comandos

Instale as dependências e posicione os arquivos brutos conforme o README. Em uma execução reprodutível, encadeie os comandos para que a simulação só use os fatos recém-gerados após uma conversão bem-sucedida.

```bash
.venv/bin/python scripts/verificar_cobertura.py
.venv/bin/python scripts/extrair_parametros.py &&
.venv/bin/python scripts/gerar_parametros_problog.py &&
.venv/bin/problog scenarios/evolucao_demo.pl
.venv/bin/python -m unittest discover -s tests -v
```

O conversor oferece `--minimo-solicitacao`, `--minimo-permanencia`, `--cobertura-minima` e `--horas-maximas`. Ele confere a coerência dos CSVs e usa as razões entre numeradores e denominadores. A origem das contagens depende dos arquivos de entrada. A execução documentada usa as demos, e a suíte de testes usa dados fictícios. No cenário demonstrativo, `config_evolucao_uti_invalida` deve dar zero. O executável `problog` mostra probabilidades individuais. A suíte Python usa o mecanismo do ProbLog e verifica os valores esperados com tolerância.

### Teste integrado

Com os modelos já em `model/`, o comando de teste executa as duas políticas. Para testar com arquivos presentes só nas branches remotas, use uma pasta temporária e mantenha sua branch de trabalho.

```bash
git fetch origin
(
  modelos_equipe=$(mktemp -d)
  trap 'find "$modelos_equipe" -maxdepth 1 -type f -name "*.pl" -delete; rmdir "$modelos_equipe"' EXIT
  git show origin/phgomide/bed_allocation:model/allocation.pl > "$modelos_equipe/allocation.pl" &&
  git show origin/tcendon/reservation_policies_and_evaluation:model/policies.pl > "$modelos_equipe/policies.pl" &&
  ICU_MODELOS_EQUIPE="$modelos_equipe" .venv/bin/python -m unittest discover -s tests -v
)
```

No teste fictício, uma saída abre o leito reservado com probabilidade 0,5. Sem reserva, o paciente de prioridade padrão recebe esse leito nesses casos. Com reserva, a mesma probabilidade de liberação permanece e a restrição gera transferência por reserva. Em ambos os casos a chance de dupla ocupação no leito testado é zero.

### Execução integrada

Com `allocation.pl` e `policies.pl` em `model/` e os parâmetros gerados, o cenário misto da auditoria pode ser consultado assim. Os perfis do teste são fictícios e o arquivo de parâmetros deste comando vem das demos.

```bash
.venv/bin/python scripts/executar_integracao.py --politica no_reservation \
  model/policies.pl data/processed/parametros_uti.pl tests/cenario_misto_terceiro_turno.pl
```

Para testar a outra política, selecione `with_reservation`. Informe `--alocacao` se `allocation.pl` estiver em outro diretório e passe os arquivos com parâmetros, perfis e consultas. O executor carrega o adaptador automaticamente. Em cenários que declaram `active_policy/1`, a própria declaração seleciona a política e a opção de linha de comando fica de fora.

No terceiro turno, `continuing_occupants/2` retoma as possíveis ocupações do turno anterior. No caso misto, o `findall/3` chegava a 16 provas para cinco pares distintos de paciente e leito. O `sort/2` removia repetições depois dessa enumeração. O executor reconhece a cláusula em que a lista intermediária só passa para `sort/2` e troca a coleta por `all_or_none/3` em memória. A coleta agrupa as provas de cada par, usa as mesmas escolhas probabilísticas e preserva a lista vazia. A opção `--sem-otimizacao` executa a coleta original para comparação. [Implementação dos predicados no ProbLog](https://github.com/ML-KULeuven/problog/blob/master/problog/engine_builtin.py)

O caso de regressão verifica a ocupação da enfermaria no terceiro turno sob as duas políticas. Com os parâmetros das demos, a probabilidade de Alice ocupar a vaga de isolamento é `61/102` nas duas execuções. O teste automatizado carrega parâmetros fictícios e confere também as decisões de isolamento e reserva do segundo turno.

Na medição local com ProbLog 2.3.0, executando só a consulta do terceiro turno com as frequências das demos, a coleta original com o adaptador excedeu 55 s sem reserva. Os fatos diretos levaram 13,03 s e 13,21 s. Com o executor otimizado, as medianas de cinco execuções foram 0,398 s sem reserva e 0,355 s com reserva.

## Para apresentar

Explique o cruzamento de visitas e internações, mostre o denominador da solicitação e acompanhe um episódio entre dois marcos. Use o exemplo de 0,5 e 0,8 para distinguir probabilidade condicional, permanência acumulada de 0,4 e saída no segundo intervalo de 0,1. Depois, mostre o leito liberado antes da alocação e compare as duas políticas com o mesmo cenário. A apostila de João Meidanis cobre fatos, regras, variáveis e recursão. A disjunção anotada vem do ProbLog. [Apostila](../Apostila.pdf)
