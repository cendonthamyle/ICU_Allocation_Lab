"""Mede a cobertura inicial do cruzamento das demos MIMIC-IV 2.2."""

from pathlib import Path

import pandas as pd


RAIZ = Path(__file__).resolve().parents[1]
ED = RAIZ / "data/raw/mimic-iv-ed-demo/2.2/ed"
HOSP = RAIZ / "data/raw/mimic-iv-demo/2.2/hosp"
COBERTURA = RAIZ / "data/processed/cobertura.csv"
CHAVE_VISITA = ["subject_id", "stay_id"]
CHAVE_INTERNACAO = ["subject_id", "hadm_id"]


def ler_tabela(caminho, chave, adicionais):
    colunas = chave + adicionais
    tipos = {coluna: "Int64" for coluna in colunas if coluna.endswith("_id")}
    tabela = pd.read_csv(caminho, usecols=colunas, dtype=tipos)
    if tabela[chave].isna().any(axis=None):
        raise ValueError(f"Chave obrigatória ausente em {caminho.name}: {chave}")
    return tabela


def validar_unicidade(tabela, chave, nome):
    if tabela.duplicated(chave).any():
        raise ValueError(f"Identificador duplicado em {nome}: {chave}")


def hora_mimic(coluna):
    return pd.to_datetime(coluna, format="%Y-%m-%d %H:%M:%S", errors="coerce")


def cruzar_visitas():
    visitas = ler_tabela(ED / "edstays.csv.gz", CHAVE_VISITA, ["hadm_id", "intime", "outtime"])
    visitas = visitas.rename(columns={"intime": "chegada_ed", "outtime": "saida_ed"})
    triagens = ler_tabela(ED / "triage.csv.gz", CHAVE_VISITA, ["acuity"])
    internacoes = ler_tabela(HOSP / "admissions.csv.gz", CHAVE_INTERNACAO, ["admittime", "dischtime"])
    validar_unicidade(visitas, ["stay_id"], "edstays")
    validar_unicidade(triagens, ["stay_id"], "triage")
    validar_unicidade(internacoes, ["hadm_id"], "admissions")
    for coluna in ("admittime", "dischtime"):
        internacoes[coluna] = hora_mimic(internacoes[coluna])

    visitas_triadas = visitas.merge(
        triagens,
        on=CHAVE_VISITA,
        how="left",
        validate="one_to_one",
        indicator="vinculo_triagem",
    )
    tem_triagem = visitas_triadas["vinculo_triagem"].eq("both")
    acuity = pd.to_numeric(visitas_triadas["acuity"], errors="coerce")
    triagem_valida = tem_triagem & acuity.isin([1, 2, 3, 4, 5])
    triagem_sem_acuity = tem_triagem & visitas_triadas["acuity"].isna()
    triagem_acuity_invalida = tem_triagem & ~triagem_sem_acuity & ~triagem_valida

    validas = visitas_triadas.loc[triagem_valida].copy()
    validas["grupo"] = acuity.loc[triagem_valida].map(
        {1: "alta", 2: "alta", 3: "padrao", 4: "padrao", 5: "padrao"}
    )
    vinculos = validas.merge(
        internacoes,
        on=CHAVE_INTERNACAO,
        how="left",
        validate="many_to_one",
        indicator="vinculo_internacao",
    )

    linhas = [
        ("visitas_ed", "total", len(visitas)),
        ("visitas_com_registro_triagem", "total", tem_triagem.sum()),
        ("visitas_sem_registro_triagem", "total", (~tem_triagem).sum()),
        ("triagens_sem_visita_ed_vinculada", "total", len(triagens) - tem_triagem.sum()),
        ("triagens_sem_acuity", "total", triagem_sem_acuity.sum()),
        ("triagens_com_acuity_invalida", "total", triagem_acuity_invalida.sum()),
    ]
    for grupo, dados in grupos_de_visitas(vinculos).items():
        tem_hadm_id = dados["hadm_id"].notna()
        tem_internacao = dados["vinculo_internacao"].eq("both")
        linhas.extend(
            [
                ("triagens_validas", grupo, len(dados)),
                ("visitas_candidatas_vinculo", grupo, tem_hadm_id.sum()),
                ("internacoes_vinculadas", grupo, tem_internacao.sum()),
                ("visitas_sem_hadm_id", grupo, (~tem_hadm_id).sum()),
                ("visitas_com_hadm_id_sem_vinculo", grupo, (tem_hadm_id & ~tem_internacao).sum()),
            ]
        )

    return vinculos, internacoes, tabela_de_cobertura(linhas)


def grupos_de_visitas(visitas):
    return {
        "total": visitas,
        "alta": visitas.loc[visitas["grupo"].eq("alta")],
        "padrao": visitas.loc[visitas["grupo"].eq("padrao")],
    }


def tabela_de_cobertura(linhas):
    return pd.DataFrame(linhas, columns=["indicador", "grupo", "quantidade"])


def medir_cobertura():
    _, _, cobertura = cruzar_visitas()
    return cobertura


if __name__ == "__main__":
    print(medir_cobertura().to_string(index=False))
