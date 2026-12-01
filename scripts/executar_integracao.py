"""Executa o modelo integrado com a coleta de ocupantes otimizada."""

import argparse
from pathlib import Path

from problog import get_evaluatable
from problog.errors import ProbLogError
from problog.logic import And, Clause, Term, Var
from problog.program import PrologFile, PrologString


MODELOS = Path(__file__).resolve().parents[1] / "model"
POLITICAS = ("no_reservation", "with_reservation")
COLETA_COM_ORDENACAO = next(iter(PrologString("""
    continuing_occupants(V0, V1) :-
        shift(V0),
        findall(V2, continuing_entry(V0, V2), V3),
        sort(V3, V1).
""")))


def otimizar_coleta(clausula):
    if not isinstance(clausula, Clause) or clausula.head.signature != "continuing_occupants/2":
        return clausula
    nomes = {variavel: Var(f"V{i}") for i, variavel in enumerate(clausula.variables())}
    if clausula.apply(nomes) != COLETA_COM_ORDENACAO:
        return clausula

    # A lista temporária só passa por sort/2, que elimina ordem e duplicatas.
    # all_or_none/3 reúne provas da mesma solução e também permite a lista vazia.
    turno, coleta, ordenacao = clausula.body.to_list()
    por_ocupante = Term("all_or_none", *coleta.args, location=coleta.location)
    return Clause(clausula.head, And.from_list([turno, por_ocupante, ordenacao]), location=clausula.location)


class Integracao(PrologFile):
    def __init__(self, alocacao, arquivos, politica=None, *, otimizar=True):
        super().__init__(str(Path(alocacao).resolve()))
        self.arquivos = (MODELOS / "evolucao_alocacao.pl", *arquivos)
        self.politica = politica
        self.otimizar = otimizar

    def __iter__(self):
        for clausula in super().__iter__():
            yield otimizar_coleta(clausula) if self.otimizar else clausula
        for arquivo in self.arquivos:
            yield Clause(Term("_directive"), Term("consult", Term(str(Path(arquivo).resolve()))))
        if self.politica is not None:
            yield Term("active_policy", Term(self.politica))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alocacao", type=Path, default=MODELOS / "allocation.pl")
    parser.add_argument("--politica", choices=POLITICAS, help="Use se o cenário ainda não declara active_policy/1.")
    parser.add_argument("--sem-otimizacao", action="store_true", help="Executa a coleta original para comparação.")
    parser.add_argument("arquivos", nargs="+", type=Path, help="Módulo de políticas, parâmetros e cenário com consultas.")
    args = parser.parse_args()
    try:
        programa = Integracao(args.alocacao, args.arquivos, args.politica, otimizar=not args.sem_otimizacao)
        resultado = get_evaluatable().create_from(programa).evaluate()
    except (OSError, ProbLogError) as erro:
        parser.exit(1, f"Erro na integração: {erro}\n")
    for consulta, valor in sorted(resultado.items(), key=lambda item: str(item[0])):
        print(f"{consulta}: {valor:.15g}")


if __name__ == "__main__":
    main()
