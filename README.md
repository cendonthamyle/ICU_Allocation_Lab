# ICU Allocation Lab

## Pessoa 2 — Evolução probabilística

A evolução fornece a solicitação de UTI no turno de chegada e calcula permanência, saída e liberação de leito nas fronteiras dos turnos. A alocação recebe esses desfechos junto com a ocupação anterior e aplica as regras de capacidade, isolamento, prioridade e reserva. O guia de estudo descreve as fórmulas, os contratos da equipe e um exemplo de três turnos. [Guia da Pessoa 2](docs/PESSOA_2.md)

### Executar

Use Python 3.11 ou mais recente. Para montar o ambiente virtual em uma cópia nova, execute os comandos abaixo na raiz do repositório.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install 'pandas>=2.2,<4' 'problog==2.3.0'
```

Baixe os cinco arquivos nas páginas das demos públicas e mantenha a versão e a estrutura de diretórios da tabela. As páginas do PhysioNet indicam a licença e a forma de citação de cada demo. [MIMIC-IV-ED Demo 2.2](https://physionet.org/content/mimic-iv-ed-demo/2.2/) · [MIMIC-IV Clinical Database Demo 2.2](https://physionet.org/content/mimic-iv-demo/2.2/)

| Pasta dentro de `data/raw/` | Arquivos |
| --- | --- |
| `mimic-iv-ed-demo/2.2/ed/` | `edstays.csv.gz` e `triage.csv.gz` |
| `mimic-iv-demo/2.2/hosp/` | `admissions.csv.gz` e `transfers.csv.gz` |
| `mimic-iv-demo/2.2/icu/` | `icustays.csv.gz` |

Rode a extração, a conversão dos parâmetros e o cenário isolado nesta ordem.

```bash
.venv/bin/python scripts/extrair_parametros.py &&
.venv/bin/python scripts/gerar_parametros_problog.py &&
.venv/bin/problog scenarios/evolucao_demo.pl
```

`extrair_parametros.py` gera `data/processed/parametros.csv` e `data/processed/cobertura.csv`. `gerar_parametros_problog.py` valida os CSVs e gera `data/processed/parametros_uti.pl`, que o cenário importa com `consult/1`. Os dados brutos e o arquivo ProbLog gerado são locais e estão no `.gitignore`. Para consultar apenas a cobertura inicial de triagem e internação no terminal, use `.venv/bin/python scripts/verificar_cobertura.py`.

Para consultas que combinam evolução, alocação e políticas, use `scripts/executar_integracao.py`. O executor agrupa as provas de ocupação durante o grounding no caso compatível com os módulos da equipe. [Execução integrada](docs/PESSOA_2.md#execução-integrada)

### Testar

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Os testes usam dados fictícios, verificam os valores esperados pela inferência ProbLog e rodam sem as demos. Os testes integrados de políticas e enfermaria usam `allocation.pl` e `policies.pl` quando estão em `model/` ou no diretório indicado por `ICU_MODELOS_EQUIPE`. O guia inclui o comando para testá-los a partir das branches dos colegas. [Teste integrado](docs/PESSOA_2.md#teste-integrado)

### Como os parâmetros são calculados

- **Solicitação simulada.** Proporção de visitas avaliáveis, com triagem válida e internação vinculada, cuja primeira entrada elegível em UTI ocorreu de 0 a 24 horas após a chegada. As exclusões de vínculo e horário são registradas separadamente. Acuity 1 e 2 definem prioridade alta. Acuity 3, 4 e 5 definem prioridade padrão. A entrada observada serve de aproximação para a solicitação simulada.
- **Permanência.** A lista `UNIDADES_UTI` do script inclui CVICU, CCU, MICU, MICU/SICU, Neuro SICU, SICU e TSICU. Unidades intermediárias e `Neuro Stepdown` ficam fora. Dentro da mesma internação, intervalos contíguos ou sobrepostos em unidades elegíveis formam um episódio. `icustays.csv.gz` serve de conferência dos intervalos. [Documentação de transfers](https://mimic.mit.edu/docs/iv/modules/hosp/transfers.html)
- **Probabilidade condicional.** Para a passagem de 8 para 16 horas, o numerador conta episódios com duração acima de 16 horas. O denominador conta episódios acima de 8 horas. A extração inclui marcos até 48 horas por padrão. A probabilidade fica em branco se o denominador for zero.
- **Suficiência.** A conversão exige, por padrão, ao menos 30 visitas na estimativa de solicitação e 30 episódios em risco por intervalo. A cobertura mínima de vínculo e horário é de 80% das visitas com triagem válida e `hadm_id`. Se um grupo passa no critério de cobertura e tem amostra pequena, a conversão usa a frequência geral suficiente. Os mínimos são configuráveis na linha de comando.
