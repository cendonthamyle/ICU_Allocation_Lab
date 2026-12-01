"""Valida as estimativas agregadas e gera os parâmetros usados pelo ProbLog."""

import argparse
import csv
from math import isclose, isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

from extrair_parametros import HORAS_MAXIMAS, HORAS_TURNO, PARAMETROS
from verificar_cobertura import COBERTURA


FATOS = PARAMETROS.with_name("parametros_uti.pl")
GRUPOS = ("total", "alta", "padrao")
COLUNAS = {
    "evento", "grupo", "horas_inicio", "horas_fim", "numerador", "denominador", "probabilidade",
}
INDICADORES = (
    "visitas_candidatas_vinculo", "internacoes_vinculadas",
    "visitas_avaliaveis_para_entrada_uti", "entrada_uti_ate_24h",
)
EPISODIOS_CONTINUOS = ("episodios_uti_continuos", "total")


class Estimativa(NamedTuple):
    numerador: int
    denominador: int
    probabilidade: float | None


def linhas_csv(caminho, colunas):
    with caminho.open(newline="", encoding="utf-8") as arquivo:
        leitor = csv.DictReader(arquivo)
        cabecalho = leitor.fieldnames or []
        if set(cabecalho) != colunas or len(cabecalho) != len(colunas):
            raise ValueError(f"Cabeçalho inválido em {caminho.name}.")
        for numero, linha in enumerate(leitor, start=2):
            if None in linha or None in linha.values():
                raise ValueError(f"Linha {numero} incompleta ou excedente em {caminho.name}.")
            yield numero, linha


def ler_parametros(caminho):
    solicitacoes, permanencias = {}, {}
    for numero, linha in linhas_csv(caminho, COLUNAS):
        try:
            numerador, denominador = int(linha["numerador"]), int(linha["denominador"])
            valor = linha["probabilidade"]
            probabilidade = float(valor) if valor else None
        except ValueError:
            raise ValueError(f"Valor numérico inválido em parâmetros, linha {numero}.") from None
        if not 0 <= numerador <= denominador:
            raise ValueError(f"Contagens inconsistentes em parâmetros, linha {numero}.")
        if denominador:
            if (
                probabilidade is None or not 0 <= probabilidade <= 1
                or not isclose(probabilidade, numerador / denominador, rel_tol=1e-9, abs_tol=1e-12)
            ):
                raise ValueError(f"Probabilidade inconsistente em parâmetros, linha {numero}.")
        elif probabilidade is not None:
            raise ValueError(f"Probabilidade com denominador zero, linha {numero}.")

        evento, grupo = linha["evento"], linha["grupo"]
        inicio, fim = linha["horas_inicio"], linha["horas_fim"]
        frequencia = numerador / denominador if denominador else None
        estimativa = Estimativa(numerador, denominador, frequencia)
        if evento == "solicitacao_uti_24h" and grupo in GRUPOS and not (inicio or fim):
            if grupo in solicitacoes:
                raise ValueError(f"Solicitação duplicada para {grupo}.")
            solicitacoes[grupo] = estimativa
        elif evento == "permanencia_uti" and grupo == "total":
            if not inicio.isascii() or not inicio.isdecimal() or not fim.isascii() or not fim.isdecimal():
                raise ValueError(f"Marco inválido em parâmetros, linha {numero}.")
            inicio, fim = int(inicio), int(fim)
            if inicio % HORAS_TURNO or fim != inicio + HORAS_TURNO or inicio in permanencias:
                raise ValueError(f"Intervalo inválido ou duplicado em parâmetros, linha {numero}.")
            permanencias[inicio] = estimativa
        else:
            raise ValueError(f"Evento, grupo ou marcos inválidos em parâmetros, linha {numero}.")

    if solicitacoes.keys() != set(GRUPOS):
        raise ValueError("Faltam estimativas de solicitação por grupo ou total.")
    for inicio in sorted(permanencias):
        if inicio > 0:
            anterior = permanencias.get(inicio - HORAS_TURNO)
            if anterior is None or anterior.numerador != permanencias[inicio].denominador:
                raise ValueError(f"Série de permanência descontínua ou inconsistente em {inicio} horas.")
    return solicitacoes, permanencias


def ler_cobertura(caminho):
    cobertura = {}
    for numero, linha in linhas_csv(caminho, {"indicador", "grupo", "quantidade"}):
        chave = (linha["indicador"], linha["grupo"])
        try:
            quantidade = int(linha["quantidade"])
        except ValueError:
            raise ValueError(f"Contagem inválida em cobertura, linha {numero}.") from None
        if chave in cobertura or quantidade < 0:
            raise ValueError(f"Contagem inválida ou duplicada em cobertura, linha {numero}.")
        cobertura[chave] = quantidade
    for indicador in INDICADORES:
        if any((indicador, grupo) not in cobertura for grupo in GRUPOS):
            raise ValueError(f"Cobertura ausente para {indicador}.")
        if cobertura[indicador, "total"] != cobertura[indicador, "alta"] + cobertura[indicador, "padrao"]:
            raise ValueError(f"Total inconsistente na cobertura de {indicador}.")
    if EPISODIOS_CONTINUOS not in cobertura:
        raise ValueError("Cobertura ausente para episódios de UTI contínuos.")
    return cobertura


def gerar_fatos(parametros, cobertura, *, minimo_solicitacao=30, minimo_permanencia=30,
                cobertura_minima=0.8, horas_maximas=HORAS_MAXIMAS):
    if minimo_solicitacao < 1 or minimo_permanencia < 1:
        raise ValueError("Os mínimos de amostra devem ser positivos.")
    if not isfinite(cobertura_minima) or not 0 < cobertura_minima <= 1:
        raise ValueError("A cobertura mínima deve ser maior que 0 e no máximo 1.")
    if horas_maximas < 24 or horas_maximas % HORAS_TURNO:
        raise ValueError("O horizonte deve ser um múltiplo de 8 horas, com pelo menos 24 horas.")

    solicitacoes, permanencias = ler_parametros(parametros)
    contagens = ler_cobertura(cobertura)
    if 0 in permanencias and permanencias[0].denominador != contagens[EPISODIOS_CONTINUOS]:
        raise ValueError("Parâmetros e cobertura divergem no total de episódios contínuos de UTI.")
    geral = solicitacoes["total"]
    if geral.denominador < minimo_solicitacao:
        raise ValueError("A amostra geral de solicitações é insuficiente para gerar o modelo.")
    linhas = ["% Parâmetros gerados a partir das contagens agregadas dos CSVs de entrada.",
              f"% Mínimos: solicitação {minimo_solicitacao}, permanência {minimo_permanencia}, "
              f"cobertura {cobertura_minima}.",
              f"% Solicitação geral observada: {geral.numerador}/{geral.denominador}."]
    for grupo in GRUPOS:
        candidatas, vinculadas, avaliaveis, entradas = (contagens[i, grupo] for i in INDICADORES)
        observada = solicitacoes[grupo]
        if (
            not candidatas >= vinculadas >= avaliaveis >= entradas
            or (observada.numerador, observada.denominador) != (entradas, avaliaveis)
        ):
            raise ValueError(f"Parâmetros e cobertura de solicitação inconsistentes para {grupo}.")
        if candidatas and avaliaveis / candidatas < cobertura_minima:
            raise ValueError(f"Cobertura de vínculo e horários insuficiente para {grupo}: {avaliaveis}/{candidatas}.")
        if grupo != "total":
            usa_geral = observada.denominador < minimo_solicitacao
            adotada = geral if usa_geral else observada
            origem = "frequência geral por amostra insuficiente" if usa_geral else "frequência do grupo"
            linhas.append(f"% {grupo}: {observada.numerador}/{observada.denominador}, usa {origem} "
                          f"({adotada.numerador}/{adotada.denominador}).")
            linhas.append(f"prob_solicitacao_uti({grupo}, {adotada.probabilidade}).")

    for inicio in range(0, horas_maximas, HORAS_TURNO):
        fim = inicio + HORAS_TURNO
        estimativa = permanencias.get(inicio)
        if estimativa is None:
            raise ValueError(f"Falta o intervalo de permanência {inicio}–{fim} h.")
        if estimativa.denominador < minimo_permanencia:
            raise ValueError(f"Amostra de permanência insuficiente em {inicio}–{fim} h: "
                             f"{estimativa.denominador} episódio(s) em risco.")
        linhas.append(f"% {estimativa.numerador}/{estimativa.denominador} episódios.")
        linhas.append(f"prob_permanencia_uti({inicio}, {fim}, {estimativa.probabilidade}).")
    return "\n".join(linhas) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parametros", type=Path, default=PARAMETROS)
    parser.add_argument("--cobertura", type=Path, default=COBERTURA)
    parser.add_argument("--saida", type=Path, default=FATOS)
    parser.add_argument("--minimo-solicitacao", type=int, default=30)
    parser.add_argument("--minimo-permanencia", type=int, default=30)
    parser.add_argument("--cobertura-minima", type=float, default=0.8)
    parser.add_argument("--horas-maximas", type=int, default=HORAS_MAXIMAS)
    args = parser.parse_args()
    try:
        fatos = gerar_fatos(
            args.parametros, args.cobertura, minimo_solicitacao=args.minimo_solicitacao,
            minimo_permanencia=args.minimo_permanencia, cobertura_minima=args.cobertura_minima,
            horas_maximas=args.horas_maximas,
        )
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.saida.parent, delete=False) as arquivo:
            temporario = Path(arquivo.name)
            try:
                arquivo.write(fatos)
                arquivo.close()
                temporario.replace(args.saida)
            finally:
                temporario.unlink(missing_ok=True)
    except (OSError, ValueError) as erro:
        parser.exit(1, f"Erro ao gerar parâmetros ProbLog: {erro}\n")
    print(f"Parâmetros ProbLog gerados em {args.saida.name}.")


if __name__ == "__main__":
    main()
