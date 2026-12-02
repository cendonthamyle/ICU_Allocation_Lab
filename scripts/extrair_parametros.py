"""Extrai da MIMIC-IV Demo parâmetros e contagens agregados para a evolução."""

import argparse

import pandas as pd

from verificar_cobertura import (
    CHAVE_INTERNACAO,
    COBERTURA,
    HOSP,
    cruzar_visitas,
    grupos_de_visitas,
    hora_mimic,
    ler_tabela,
    tabela_de_cobertura,
    validar_unicidade,
)


PARAMETROS = COBERTURA.with_name("parametros.csv")
HORAS_TURNO = 8
HORAS_MAXIMAS = 48
UNIDADES_UTI = {
    "Cardiac Vascular Intensive Care Unit (CVICU)",
    "Coronary Care Unit (CCU)",
    "Medical Intensive Care Unit (MICU)",
    "Medical/Surgical Intensive Care Unit (MICU/SICU)",
    "Neuro Surgical Intensive Care Unit (Neuro SICU)",
    "Surgical Intensive Care Unit (SICU)",
    "Trauma SICU (TSICU)",
}
RESULTADOS_AVALIAVEIS = (
    "entrada_uti_ate_24h",
    "entrada_uti_apos_24h",
    "sem_registro_uti_elegivel",
)
RESULTADOS_INDETERMINADOS = (
    "chegada_ed_indeterminada",
    "intervalo_ed_invalido",
    "intervalo_internacao_invalido",
    "internacao_sem_transferencias_vinculadas",
    "vinculo_transferencia_uti_indeterminado",
    "uti_somente_em_icustays",
    "horario_entrada_uti_indeterminado",
    "primeira_entrada_uti_antes_da_chegada",
)


def fora_do_periodo_da_internacao(transferencias):
    return (
        transferencias["intime"].gt(transferencias["dischtime"])
        | transferencias["outtime"].lt(transferencias["admittime"])
    )


def carregar_transferencias_uti(internacoes):
    transferencias = ler_tabela(
        HOSP / "transfers.csv.gz",
        ["subject_id", "transfer_id"],
        ["hadm_id", "careunit", "intime", "outtime"],
    )
    validar_unicidade(transferencias, ["transfer_id"], "transfers")
    transferencias = transferencias.merge(
        internacoes, on=CHAVE_INTERNACAO, how="left", validate="many_to_one",
        indicator="vinculo_internacao",
    )
    vinculadas = transferencias["vinculo_internacao"].eq("both")
    com_unidade = vinculadas & transferencias["careunit"].notna()
    internacoes_com_transferencia = transferencias.loc[com_unidade, CHAVE_INTERNACAO].drop_duplicates()
    uti = transferencias.loc[transferencias["careunit"].isin(UNIDADES_UTI)].copy()
    uti["intime"] = hora_mimic(uti["intime"])
    uti["outtime"] = hora_mimic(uti["outtime"])
    vinculadas = uti["vinculo_internacao"].eq("both")
    sem_vinculo = uti.loc[~vinculadas]
    # Um hadm_id conhecido com subject_id divergente torna o vínculo suspeito.
    por_id = internacoes.loc[internacoes["hadm_id"].isin(sem_vinculo["hadm_id"]), CHAVE_INTERNACAO]
    # Sem chave confiável, procure internações do sujeito compatíveis com os horários disponíveis.
    candidatas = sem_vinculo[["subject_id", "intime", "outtime"]].merge(
        internacoes, on="subject_id", validate="many_to_many",
    )
    fora_da_internacao = fora_do_periodo_da_internacao(candidatas)
    ambiguas = pd.concat([por_id, candidatas.loc[~fora_da_internacao, CHAVE_INTERNACAO]]).drop_duplicates()
    return uti.loc[vinculadas], internacoes_com_transferencia, ambiguas, [
        ("transferencias_em_unidades_uti", "total", len(uti)),
        ("transferencias_uti_sem_internacao_vinculada", "total", len(sem_vinculo)),
        ("internacoes_com_vinculo_uti_indeterminado", "total", len(ambiguas)),
    ]


def consolidar_intervalos(intervalos):
    """Une intervalos contíguos ou sobrepostos dentro de cada internação."""
    episodios = []
    ordenados = intervalos.sort_values(["intime", "outtime"])
    for chave, grupo in ordenados.groupby(CHAVE_INTERNACAO, sort=False):
        janelas = grupo[["intime", "outtime"]].itertuples(index=False, name=None)
        inicio, fim = next(janelas)
        for entrada, saida in janelas:
            if entrada > fim:
                episodios.append((*chave, inicio, fim))
                inicio, fim = entrada, saida
            else:
                fim = max(fim, saida)
        episodios.append((*chave, inicio, fim))

    return pd.DataFrame(episodios, columns=CHAVE_INTERNACAO + ["intime", "outtime"]).astype(
        {"subject_id": "Int64", "hadm_id": "Int64",
         "intime": intervalos["intime"].dtype, "outtime": intervalos["outtime"].dtype}
    )


def classificar_entradas(vinculos, transferencias, internacoes_com_transferencia, ambiguas, referencia_elegivel):
    horario_impossivel = (
        transferencias["outtime"].le(transferencias["intime"])
        | fora_do_periodo_da_internacao(transferencias)
    )
    transferencias = transferencias.assign(entrada_valida=transferencias["intime"].mask(horario_impossivel))
    # Uma saída ausente impede medir a duração, mas a entrada observada continua utilizável.
    entradas = transferencias.groupby(CHAVE_INTERNACAO)["entrada_valida"].agg(
        primeira_entrada="min", registros="size", horarios_validos="count"
    )
    vinculados = vinculos.loc[vinculos["vinculo_internacao"].eq("both")]
    dados = vinculados.merge(entradas, on=CHAVE_INTERNACAO, how="left", validate="many_to_one")
    for chaves, marca in (
        (internacoes_com_transferencia, "tem_transferencia"),
        (ambiguas, "vinculo_uti_ambiguo"),
        (referencia_elegivel, "tem_referencia_elegivel"),
    ):
        dados = dados.merge(
            chaves.assign(**{marca: True}), on=CHAVE_INTERNACAO, how="left", validate="many_to_one",
        )
    chegada = hora_mimic(dados["chegada_ed"])
    saida = hora_mimic(dados["saida_ed"])
    espera = dados["primeira_entrada"] - chegada
    zero, limite = pd.Timedelta(0), pd.Timedelta(hours=24)

    dados["resultado"] = "sem_registro_uti_elegivel"
    dados.loc[~dados["tem_transferencia"].eq(True), "resultado"] = "internacao_sem_transferencias_vinculadas"
    dados.loc[dados["registros"].isna() & dados["tem_referencia_elegivel"].eq(True), "resultado"] = (
        "uti_somente_em_icustays"
    )
    dados.loc[espera.between(zero, limite, inclusive="both"), "resultado"] = "entrada_uti_ate_24h"
    dados.loc[espera.gt(limite), "resultado"] = "entrada_uti_apos_24h"
    dados.loc[espera.lt(zero), "resultado"] = "primeira_entrada_uti_antes_da_chegada"
    dados.loc[dados["horarios_validos"].lt(dados["registros"]), "resultado"] = (
        "horario_entrada_uti_indeterminado"
    )
    dados.loc[dados["vinculo_uti_ambiguo"].eq(True), "resultado"] = "vinculo_transferencia_uti_indeterminado"
    internacao_valida = dados["admittime"].lt(dados["dischtime"]) & ~chegada.gt(dados["dischtime"])
    dados.loc[~internacao_valida, "resultado"] = "intervalo_internacao_invalido"
    dados.loc[saida.isna() | saida.le(chegada), "resultado"] = "intervalo_ed_invalido"
    dados.loc[chegada.isna(), "resultado"] = "chegada_ed_indeterminada"
    return dados


def comparar_icustays(episodios, internacoes):
    referencia = ler_tabela(
        HOSP.parent / "icu/icustays.csv.gz",
        CHAVE_INTERNACAO + ["stay_id"],
        ["first_careunit", "last_careunit", "intime", "outtime"],
    )
    validar_unicidade(referencia, ["stay_id"], "icustays")
    referencia = referencia.merge(
        internacoes[CHAVE_INTERNACAO], on=CHAVE_INTERNACAO, how="left", validate="many_to_one",
        indicator="vinculo_internacao",
    )
    vinculadas = referencia["vinculo_internacao"].eq("both")
    inicio_uti = referencia["first_careunit"].isin(UNIDADES_UTI)
    fim_uti = referencia["last_careunit"].isin(UNIDADES_UTI)
    chaves = CHAVE_INTERNACAO + ["intime", "outtime"]
    for coluna in ["intime", "outtime"]:
        referencia[coluna] = hora_mimic(referencia[coluna])
    intervalo_valido = referencia["intime"].lt(referencia["outtime"])
    comparavel = referencia.loc[vinculadas & intervalo_valido, chaves]
    comparavel_unica = comparavel.drop_duplicates()
    confronto = episodios.merge(
        comparavel_unica, on=chaves, how="outer", validate="one_to_one", indicator=True,
    )
    referencia_elegivel = referencia.loc[vinculadas & (inicio_uti | fim_uti), CHAVE_INTERNACAO].drop_duplicates()
    return [
        ("episodios_icustays_referencia", "total", len(referencia)),
        ("episodios_icustays_sem_internacao_vinculada", "total", (~vinculadas).sum()),
        ("episodios_icustays_com_intervalo_invalido", "total", (~intervalo_valido).sum()),
        ("intervalos_icustays_repetidos_na_mesma_internacao", "total", len(comparavel) - len(comparavel_unica)),
        ("episodios_icustays_com_extremo_fora_da_lista_uti", "total", (~(inicio_uti & fim_uti)).sum()),
        ("episodios_iguais_nos_dois_arquivos", "total", confronto["_merge"].eq("both").sum()),
        ("episodios_sem_par_exato_em_icustays", "total", confronto["_merge"].eq("left_only").sum()),
        ("episodios_icustays_sem_par_exato_em_transfers", "total", confronto["_merge"].eq("right_only").sum()),
    ], referencia_elegivel


def extrair(horas_maximas=HORAS_MAXIMAS):
    if horas_maximas < 24 or horas_maximas % HORAS_TURNO:
        raise ValueError("O horizonte deve ser um múltiplo de 8 horas, com pelo menos 24 horas.")
    vinculos, internacoes, cobertura_inicial = cruzar_visitas()
    transferencias, internacoes_com_transferencia, ambiguas, contagens = carregar_transferencias_uti(internacoes)
    entrada_ausente = transferencias["intime"].isna()
    saida_ausente = transferencias["outtime"].isna()
    ordem_invalida = transferencias["outtime"].le(transferencias["intime"])
    periodo_invalido = fora_do_periodo_da_internacao(transferencias)
    intervalos_validos = ~(entrada_ausente | saida_ausente | ordem_invalida | periodo_invalido)
    incompletas = pd.concat([
        ambiguas, transferencias.loc[~intervalos_validos, CHAVE_INTERNACAO],
    ]).drop_duplicates()
    intervalos = transferencias.merge(
        incompletas.assign(incompleta=True), on=CHAVE_INTERNACAO, how="left", validate="many_to_one",
    )
    episodios = consolidar_intervalos(intervalos.loc[~intervalos["incompleta"].eq(True)])
    contagens.extend([
        ("transferencias_uti_com_inicio_ausente_ou_invalido", "total", entrada_ausente.sum()),
        ("transferencias_uti_com_fim_ausente_ou_invalido", "total", saida_ausente.sum()),
        ("transferencias_uti_com_fim_igual_ou_anterior_ao_inicio", "total", ordem_invalida.sum()),
        ("transferencias_uti_fora_do_periodo_da_internacao", "total", periodo_invalido.sum()),
        ("transferencias_uti_com_inicio_antes_da_admissao", "total",
         transferencias["intime"].lt(transferencias["admittime"]).sum()),
        ("transferencias_uti_com_fim_depois_da_alta", "total",
         transferencias["outtime"].gt(transferencias["dischtime"]).sum()),
        ("internacoes_excluidas_da_permanencia_por_intervalo_ou_vinculo", "total", len(incompletas)),
        ("episodios_uti_continuos", "total", len(episodios)),
    ])
    confronto, referencia = comparar_icustays(episodios, internacoes)
    contagens.extend(confronto)

    visitas = classificar_entradas(vinculos, transferencias, internacoes_com_transferencia, ambiguas, referencia)
    linhas = []
    for grupo, dados in grupos_de_visitas(visitas).items():
        resultados = dados["resultado"].value_counts()
        contagens.extend(
            (nome, grupo, resultados.get(nome, 0))
            for nome in RESULTADOS_AVALIAVEIS + RESULTADOS_INDETERMINADOS
        )
        numerador = resultados.get("entrada_uti_ate_24h", 0)
        denominador = sum(resultados.get(nome, 0) for nome in RESULTADOS_AVALIAVEIS)
        contagens.append(("visitas_avaliaveis_para_entrada_uti", grupo, denominador))
        contagens.append(("visitas_vinculadas_excluidas_por_qualidade", grupo, len(dados) - denominador))
        linhas.append(("solicitacao_uti_24h", grupo, None, None, numerador, denominador))

    duracoes = (episodios["outtime"] - episodios["intime"]).dt.total_seconds() / 3600
    for inicio in range(0, horas_maximas, HORAS_TURNO):
        fim = inicio + HORAS_TURNO
        linhas.append((
            "permanencia_uti", "total", inicio, fim,
            duracoes.gt(fim).sum(), duracoes.gt(inicio).sum(),
        ))

    parametros = pd.DataFrame(linhas, columns=[
        "evento", "grupo", "horas_inicio", "horas_fim", "numerador", "denominador",
    ]).astype({"horas_inicio": "Int64", "horas_fim": "Int64"})
    denominadores = parametros["denominador"]
    parametros["probabilidade"] = parametros["numerador"] / denominadores.where(denominadores.gt(0))
    cobertura = pd.concat([cobertura_inicial, tabela_de_cobertura(contagens)], ignore_index=True)
    return parametros, cobertura


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--horas-maximas", type=int, default=HORAS_MAXIMAS)
    args = parser.parse_args()
    try:
        parametros, cobertura = extrair(args.horas_maximas)
    except (FileNotFoundError, ValueError) as erro:
        parser.exit(1, f"Erro na extração: {erro}\n")
    PARAMETROS.parent.mkdir(parents=True, exist_ok=True)
    parametros.to_csv(PARAMETROS, index=False)
    cobertura.to_csv(COBERTURA, index=False)
    print(f"Parâmetros salvos em {PARAMETROS.name}. Cobertura salva em {COBERTURA.name}.")


if __name__ == "__main__":
    main()
