"""Verifica probabilidades e contratos com o mecanismo ProbLog."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from problog import get_evaluatable
from problog.program import PrologFile, PrologString

from scripts.executar_integracao import Integracao


RAIZ = Path(__file__).resolve().parents[1]
TESTES = RAIZ / "tests"
MODELOS = RAIZ / "model"


def inferir(programa):
    return {str(consulta): valor for consulta, valor in get_evaluatable().create_from(programa).evaluate().items()}


def consultar(caminhos, corpo=""):
    consultas = [f":- consult('{caminho.as_posix()}')." for caminho in caminhos]
    return inferir(PrologString("\n".join([*consultas, corpo])))


class TesteEvolucao(unittest.TestCase):
    def conferir(self, resultado, esperadas):
        self.assertEqual(set(resultado), set(esperadas))
        for consulta, probabilidade in esperadas.items():
            with self.subTest(consulta=consulta):
                self.assertAlmostEqual(resultado[consulta], probabilidade, places=10)

    def modelos_da_equipe(self):
        pasta = Path(os.environ.get("ICU_MODELOS_EQUIPE", MODELOS)).resolve()
        equipe = [pasta / arquivo for arquivo in ("allocation.pl", "policies.pl")]
        if not all(arquivo.is_file() for arquivo in equipe):
            self.skipTest("Informe ICU_MODELOS_EQUIPE com allocation.pl e policies.pl para testar a integração.")
        return [MODELOS / "evolucao_alocacao.pl", *equipe]

    def test_solicitacoes_independentes_entre_pacientes(self):
        self.conferir(inferir(PrologFile(str(TESTES / "teste_inicial.pl"))), {"demanda_excedida": 0.25})

    def test_interface_legada(self):
        self.conferir(inferir(PrologFile(str(TESTES / "teste_evolucao.pl"))), {
            "solicita_uti_no_turno(paciente2,1)": 0,
            "solicita_uti_no_turno(paciente2,2)": 0.5,
            "presente_uti_apos(paciente1,16)": 0.5,
            "presente_uti_apos(paciente1,24)": 0.4,
            "saiu_uti_no_intervalo(paciente1,16)": 0.5,
            "saiu_uti_no_intervalo(paciente1,24)": 0.1,
            "leito_liberado_no_intervalo(leito1,16)": 0.5,
            "reaparece_apos_saida": 0,
        })

    def test_transicoes_condicionais(self):
        resultado = inferir(PrologFile(str(TESTES / "teste_transicoes_uti.pl")))
        self.conferir(resultado, {
            "solicita_uti_no_turno(novo,1)": 0,
            "solicita_uti_no_turno(novo,2)": 0.5,
            "solicita_uti_no_turno(novo,3)": 0,
            "solicita_uti_no_turno(sem_leito,1)": 0.2,
            "solicitacao_conjunta": 0.5,
            "presente_uti_apos(sem_leito,0)": 0,
            "presente_uti_apos(antigo,16)": 0.5,
            "presente_uti_apos(antigo,24)": 0.4,
            "saiu_uti_no_intervalo(antigo,16)": 0.5,
            "saiu_uti_no_intervalo(antigo,24)": 0.1,
            "presente_uti_apos(novo,0)": 0.5,
            "presente_uti_apos(novo,8)": 0.125,
            "mantem_leito_uti(antigo,uti1,1)": 1,
            "mantem_leito_uti(antigo,uti1,2)": 0.5,
            "mantem_leito_uti(antigo,uti1,3)": 0.4,
            "libera_leito_uti(antigo,uti1,2)": 0.5,
            "libera_leito_uti(antigo,uti1,3)": 0.1,
            "libera_leito_uti(novo,uti3,3)": 0.375,
            "mantem_leito_uti(limites,uti2,2)": 1,
            "mantem_leito_uti(limites,uti2,4)": 0,
            "libera_leito_uti(limites,uti2,2)": 0,
            "libera_leito_uti(limites,uti2,3)": 1,
            "libera_leito_uti(limites,uti2,4)": 0,
            "saida_e_permanencia": 0,
            "reaparece": 0,
        })
        self.assertAlmostEqual(resultado["presente_uti_apos(antigo,24)"] / resultado["presente_uti_apos(antigo,16)"], 0.8)

    def test_cenario_com_parametros_ausentes(self):
        resultado = consultar([MODELOS / "evolucao.pl"], """
            chega_no_turno(novo, 3).
            prioridade_uti(novo, alta).
            query(problema_evolucao_uti(_)).
        """)
        self.conferir(resultado, {
            "problema_evolucao_uti(solicitacao_ausente(novo,alta))": 1,
            "problema_evolucao_uti(permanencia_ausente(novo,4,0))": 1,
        })

    def test_perfil_com_prioridades_conflitantes(self):
        resultado = consultar([MODELOS / "evolucao.pl"], """
            chega_no_turno(novo, 3).
            prioridade_uti(novo, alta).
            prioridade_uti(novo, padrao).
            prob_solicitacao_uti(alta, 0.5).
            prob_solicitacao_uti(padrao, 0.2).
            query(solicita_uti(novo)).
            query(problema_evolucao_uti(prioridades_conflitantes(novo))).
        """)
        self.conferir(resultado, {
            "solicita_uti(novo)": 0,
            "problema_evolucao_uti(prioridades_conflitantes(novo))": 1,
        })

    def test_idades_iniciais_conflitantes_nao_geram_dois_desfechos(self):
        resultado = consultar([MODELOS / "evolucao.pl"], """
            ocupacao_inicial_uti(p, uti1, 0).
            ocupacao_inicial_uti(p, uti1, 8).
            ocupacao_uti_fim_turno(p, uti1, 1).
            prob_permanencia_uti(0, 8, 0).
            prob_permanencia_uti(8, 16, 1).
            prob_permanencia_uti(16, 24, 1).
            prob_permanencia_uti(24, 32, 1).
            query(problema_evolucao_uti(ocupacao_inicial_conflitante(p))).
            query(mantem_leito_uti(p, uti1, 2)).
            query(libera_leito_uti(p, uti1, 2)).
        """)
        self.conferir(resultado, {
            "problema_evolucao_uti(ocupacao_inicial_conflitante(p))": 1,
            "mantem_leito_uti(p,uti1,2)": 0,
            "libera_leito_uti(p,uti1,2)": 0,
        })

    def test_fatos_probabilisticos_conflitantes_nao_sorteiam(self):
        resultado = consultar([MODELOS / "evolucao.pl"], """
            chega_no_turno(p, 3).
            prioridade_uti(p, alta).
            prob_solicitacao_uti(alta, 0.5).
            prob_solicitacao_uti(alta, 0.2).
            prob_permanencia_uti(0, 8, 1).
            prob_permanencia_uti(0, 8, 0).
            query(problema_evolucao_uti(parametro_solicitacao_conflitante(alta))).
            query(problema_evolucao_uti(parametro_permanencia_conflitante(0))).
            query(solicita_uti(p)).
            query(continua_uti(p, 0)).
            query(encerra_uti(p, 0)).
        """)
        self.conferir(resultado, {
            "problema_evolucao_uti(parametro_solicitacao_conflitante(alta))": 1,
            "problema_evolucao_uti(parametro_permanencia_conflitante(0))": 1,
            "solicita_uti(p)": 0,
            "continua_uti(p,0)": 0,
            "encerra_uti(p,0)": 0,
        })

    def test_fatos_invalidos_sao_diagnosticados_antes_do_sorteio(self):
        resultado = consultar([MODELOS / "evolucao.pl"], """
            chega_no_turno(p, 3).
            prioridade_uti(p, alta).
            prob_solicitacao_uti(alta, 1.1).
            prob_permanencia_uti(0, 7, 0.5).
            prob_permanencia_uti(8, 16, ausente).
            query(config_evolucao_uti_invalida).
            query(problema_evolucao_uti(intervalo_permanencia_invalido(0, 7))).
            query(problema_evolucao_uti(probabilidade_permanencia_invalida(8, 16, ausente))).
            query(solicita_uti(p)).
            query(continua_uti(p, 0)).
            query(encerra_uti(p, 8)).
        """)
        self.conferir(resultado, {
            "config_evolucao_uti_invalida": 1,
            "problema_evolucao_uti(intervalo_permanencia_invalido(0,7))": 1,
            "problema_evolucao_uti(probabilidade_permanencia_invalida(8,16,ausente))": 1,
            "solicita_uti(p)": 0,
            "continua_uti(p,0)": 0,
            "encerra_uti(p,8)": 0,
        })

    def test_permanencia_da_enfermaria_nao_inicia_episodio_uti(self):
        resultado = consultar(self.modelos_da_equipe(), """
            shift(1). shift(2). shift(3).
            active_policy(no_reservation).
            icu_bed(icu1). ward_bed(ward1).
            arrival(p, 1, 1). priority(p, standard).
            requests_ward(p, 1).
            stays_in_bed(p, 2). stays_in_bed(p, 3).
            prob_solicitacao_uti(padrao, 0).
            prob_permanencia_uti(0, 8, 1).
            prob_permanencia_uti(8, 16, 0).
            prob_permanencia_uti(16, 24, 1).
            query(occupies_ward(p, ward1, 3)).
            query(leaves_bed(p, 3)).
        """)
        self.conferir(resultado, {
            "occupies_ward(p,ward1,3)": 1,
            "leaves_bed(p,3)": 0,
        })

    def test_coleta_ordenada_preserva_provas_sobrepostas_e_lista_vazia(self):
        with TemporaryDirectory() as pasta:
            alocacao = Path(pasta) / "allocation.pl"
            alocacao.write_text("""
                shift(1). shift(2).
                0.3::a. 0.4::b.
                continuing_entry(1, p1-l1) :- a.
                continuing_entry(1, p1-l1) :- b.
                continuing_entry(1, p2-l2) :- a.
                continuing_occupants(T, Pares) :-
                    shift(T),
                    findall(Par, continuing_entry(T,Par), L),
                    sort(L,Pares).
                query(continuing_occupants(1, [])).
                query(continuing_occupants(1, [p1-l1])).
                query(continuing_occupants(1, [p1-l1,p2-l2])).
                query(continuing_occupants(1, [p2-l2])).
                query(continuing_occupants(2, [])).
            """, encoding="utf-8")
            esperadas = {
                "continuing_occupants(1,[])": 0.42,
                "continuing_occupants(1,[p1-l1])": 0.28,
                "continuing_occupants(1,[p1-l1, p2-l2])": 0.3,
                "continuing_occupants(1,[p2-l2])": 0,
                "continuing_occupants(2,[])": 1,
            }
            for otimizar in (False, True):
                with self.subTest(otimizar=otimizar):
                    self.conferir(inferir(Integracao(alocacao, (), otimizar=otimizar)), esperadas)

    def test_cenario_misto_terceiro_turno_nas_duas_politicas(self):
        _, alocacao, politicas = self.modelos_da_equipe()
        with TemporaryDirectory() as pasta:
            parametros = Path(pasta) / "parametros.pl"
            parametros.write_text("""
                % Parâmetros fictícios para esta regressão.
                prob_solicitacao_uti(alta, 0.4).
                prob_solicitacao_uti(padrao, 0.15).
                prob_permanencia_uti(0, 8, 0.9).
                prob_permanencia_uti(8, 16, 0.8).
                prob_permanencia_uti(16, 24, 0.7).
                prob_permanencia_uti(24, 32, 0.6).
            """, encoding="utf-8")
            for politica in ("no_reservation", "with_reservation"):
                with self.subTest(politica=politica):
                    processo = subprocess.run([
                        sys.executable, RAIZ / "scripts/executar_integracao.py",
                        "--alocacao", alocacao, "--politica", politica, politicas,
                        parametros, TESTES / "cenario_misto_terceiro_turno.pl",
                    ], capture_output=True, text=True, timeout=20)
                    self.assertEqual(processo.returncode, 0, processo.stderr)
                    linhas = (linha.rsplit(": ", 1) for linha in processo.stdout.splitlines())
                    reserva = politica == "with_reservation"
                    self.conferir({consulta: float(valor) for consulta, valor in linhas}, {
                        "config_evolucao_uti_invalida": 0,
                        "occupies_ward(alice,ward2,2)": 0.6,
                        "occupies_ward(alice,ward2,3)": 0.6,
                        "occupies_icu(alice,icu1,2)": 0,
                        "transferred(alice,2,isolation)": 0.4,
                        "occupies_icu(bob,icu2,2)": 0 if reserva else 0.12,
                        "transferred(bob,2,reservation)": 0.12 if reserva else 0,
                    })

    def test_com_modulos_da_equipe_nas_duas_politicas(self):
        adaptador, alocacao, politicas = self.modelos_da_equipe()
        cenario = TESTES / "cenario_integracao_evolucao.pl"
        for politica in ("no_reservation", "with_reservation"):
            with self.subTest(politica=politica):
                sem_reserva = politica == "no_reservation"
                esperadas = {
                    "requests_icu(novo,2)": 1,
                    "ocupou_leito_liberado": 0.5 if sem_reserva else 0,
                    "ocupou_leito_retido": 0,
                    "double_occupancy(icu2,2)": 0,
                    "occupies_icu(antigo,icu2,2)": 0.5,
                    "occupies_icu(antigo,icu2,3)": 0.4,
                    "occupies_icu(novo,icu2,2)": 0.5 if sem_reserva else 0,
                    "occupies_icu(novo,icu2,3)": 0.5 if sem_reserva else 0,
                    "libera_leito_uti(antigo,icu2,2)": 0.5,
                    "libera_leito_uti(antigo,icu2,3)": 0.1,
                    "libera_leito_uti(novo,icu2,4)": 0.25 if sem_reserva else 0,
                    "presente_uti_apos(novo,8)": 0.5 if sem_reserva else 0,
                    "transferred(novo,2,capacity)": 0.5,
                    "transferred(novo,2,reservation)": 0 if sem_reserva else 0.5,
                    "high_priority_without_icu(2)": 0,
                    "config_evolucao_uti_invalida": 0,
                }
                original = consultar((adaptador, alocacao, politicas, cenario), f"active_policy({politica}).")
                otimizado = inferir(Integracao(alocacao, (politicas, cenario), politica))
                self.conferir(original, esperadas)
                self.conferir(otimizado, original)
