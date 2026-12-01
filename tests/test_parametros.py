"""Valida a extração e a conversão com tabelas pequenas de dados fictícios."""

import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
from problog import get_evaluatable
from problog.program import PrologString


RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

import extrair_parametros as extracao
import gerar_parametros_problog as conversao
import verificar_cobertura as vinculos


INICIO = "2100-01-01 00:00:00"
UTI = "Medical Intensive Care Unit (MICU)"
INTERMEDIARIA = "Neuro Intermediate"


def hora(horas):
    return str(pd.Timestamp(INICIO) + pd.Timedelta(hours=horas))


def escrever_bruto(caminho, colunas, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(linhas, columns=colunas).to_csv(caminho, index=False)


class TesteExtracao(unittest.TestCase):
    def setUp(self):
        temporario = TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        raiz = Path(temporario.name)
        self.ed, self.hosp = raiz / "ed", raiz / "hosp"
        self.enterContext(patch.object(vinculos, "ED", self.ed))
        self.enterContext(patch.object(vinculos, "HOSP", self.hosp))
        self.enterContext(patch.object(extracao, "HOSP", self.hosp))

    def preparar_coorte(self):
        visitas = [(i, 100 + i, 200 + i, hora(0), hora(3)) for i in range(1, 16)]
        visitas[5] = (6, 106, 206, None, hora(3))
        visitas[6] = (7, 107, 207, hora(3), hora(0))
        visitas[7] = (8, 108, None, hora(0), hora(3))
        visitas[8] = (9, 109, 201, hora(0), hora(3))
        escrever_bruto(self.ed / "edstays.csv.gz",
                       ["subject_id", "stay_id", "hadm_id", "intime", "outtime"], visitas)
        triagens = [(i, 100 + i, 2 if i % 2 else 4) for i in range(1, 16)]
        triagens[2] = (3, 103, 4)
        triagens[9] = (10, 110, None)
        escrever_bruto(self.ed / "triage.csv.gz", ["subject_id", "stay_id", "acuity"], triagens)
        escrever_bruto(self.hosp / "admissions.csv.gz", ["subject_id", "hadm_id", "admittime", "dischtime"],
                       [(i, 200 + i, hora(-3), hora(100)) for i in range(1, 16)])
        escrever_bruto(self.hosp / "transfers.csv.gz",
                       ["subject_id", "hadm_id", "transfer_id", "careunit", "intime", "outtime"], [
                           (1, 201, 301, UTI, hora(24), hora(32)),
                           (1, 201, 302, UTI, hora(32), hora(40)),
                           (2, 202, 303, UTI, hora(25), hora(33)),
                           (3, 203, 304, INTERMEDIARIA, hora(0), hora(40)),
                           (4, 204, 305, UTI, None, hora(9)),
                           (5, 205, 306, UTI, hora(8), hora(7)),
                           (13, 213, 307, "Medicine", hora(0), hora(40)),
                           (13, None, 308, UTI, hora(8), hora(30)),
                           (14, 214, 309, UTI, hora(10), None),
                           (15, 215, 310, UTI, hora(-1), hora(1)),
                       ])
        escrever_bruto(self.hosp.parent / "icu/icustays.csv.gz",
                       ["subject_id", "hadm_id", "stay_id", "first_careunit", "last_careunit", "intime", "outtime"], [
                           (1, 201, 102, UTI, UTI, hora(24), hora(40)),
                           (3, 203, 103, INTERMEDIARIA, INTERMEDIARIA, hora(0), hora(40)),
                           (11, 211, 101, UTI, UTI, hora(5), hora(15)),
                       ])

    def test_extracao_com_ausencias_e_divergencias(self):
        self.preparar_coorte()
        parametros, cobertura = extracao.extrair(24)
        quantidades = cobertura.set_index(["indicador", "grupo"])["quantidade"]
        esperados = {
            "visitas_ed": 15,
            "triagens_sem_acuity": 1,
            "visitas_sem_hadm_id": 1,
            "visitas_com_hadm_id_sem_vinculo": 1,
            "internacoes_vinculadas": 12,
            "entrada_uti_ate_24h": 2,
            "entrada_uti_apos_24h": 1,
            "sem_registro_uti_elegivel": 1,
            "horario_entrada_uti_indeterminado": 2,
            "intervalo_ed_invalido": 1,
            "chegada_ed_indeterminada": 1,
            "uti_somente_em_icustays": 1,
            "internacao_sem_transferencias_vinculadas": 1,
            "vinculo_transferencia_uti_indeterminado": 1,
            "primeira_entrada_uti_antes_da_chegada": 1,
            "visitas_vinculadas_excluidas_por_qualidade": 8,
            "transferencias_uti_com_fim_ausente_ou_invalido": 1,
            "transferencias_uti_com_fim_igual_ou_anterior_ao_inicio": 1,
            "internacoes_excluidas_da_permanencia_por_intervalo_ou_vinculo": 4,
            "episodios_uti_continuos": 3,
            "episodios_iguais_nos_dois_arquivos": 1,
        }
        for indicador, quantidade in esperados.items():
            with self.subTest(indicador=indicador):
                self.assertEqual(quantidades[indicador, "total"], quantidade)
        pedidos = parametros.query("evento == 'solicitacao_uti_24h'").set_index("grupo")
        self.assertEqual(pedidos["probabilidade"].to_dict(), {"total": 0.5, "alta": 1.0, "padrao": 1 / 3})
        permanencias = parametros.query("evento == 'permanencia_uti'")
        self.assertEqual(list(zip(permanencias["numerador"], permanencias["denominador"])), [(1, 3), (0, 1), (0, 0)])
        self.assertTrue(pd.isna(permanencias.iloc[-1]["probabilidade"]))

    def test_rejeita_visita_duplicada(self):
        self.preparar_coorte()
        caminho = self.ed / "edstays.csv.gz"
        visitas = pd.read_csv(caminho)
        pd.concat([visitas, visitas.iloc[:1]]).to_csv(caminho, index=False)
        with self.assertRaisesRegex(ValueError, "duplicado em edstays"):
            extracao.extrair()

    def test_exclui_transferencia_inteiramente_fora_da_internacao(self):
        self.preparar_coorte()
        caminho = self.hosp / "transfers.csv.gz"
        transferencias = pd.read_csv(caminho)
        transferencias.loc[transferencias["transfer_id"].eq(303), ["intime", "outtime"]] = [hora(101), hora(102)]
        transferencias.to_csv(caminho, index=False)
        parametros, cobertura = extracao.extrair(24)
        quantidades = cobertura.set_index(["indicador", "grupo"])["quantidade"]
        self.assertEqual(quantidades["transferencias_uti_fora_do_periodo_da_internacao", "total"], 1)
        self.assertEqual(quantidades["horario_entrada_uti_indeterminado", "total"], 3)
        self.assertEqual(parametros.iloc[0]["denominador"], 3)

    def test_consolidacao_contigua_sobreposta_e_separada(self):
        intervalos = pd.DataFrame([
            (1, 201, hora(8), hora(14)),
            (1, 201, hora(4), hora(8)),
            (1, 201, hora(12), hora(20)),
            (1, 201, hora(21), hora(22)),
            (1, 202, hora(8), hora(10)),
        ], columns=["subject_id", "hadm_id", "intime", "outtime"])
        for coluna in ("intime", "outtime"):
            intervalos[coluna] = vinculos.hora_mimic(intervalos[coluna])
        episodios = extracao.consolidar_intervalos(intervalos)
        self.assertEqual(list(episodios.itertuples(index=False, name=None)), [
            (1, 201, pd.Timestamp(hora(4)), pd.Timestamp(hora(20))),
            (1, 201, pd.Timestamp(hora(21)), pd.Timestamp(hora(22))),
            (1, 202, pd.Timestamp(hora(8)), pd.Timestamp(hora(10))),
        ])


class TesteConversao(unittest.TestCase):
    def setUp(self):
        temporario = TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        raiz = Path(temporario.name)
        self.parametros = raiz / "parametros.csv"
        self.cobertura = raiz / "cobertura.csv"
        self.linhas = [
            ("solicitacao_uti_24h", "total", "", "", 10, 40, 0.25),
            ("solicitacao_uti_24h", "alta", "", "", 10, 32, 0.3125),
            ("solicitacao_uti_24h", "padrao", "", "", 0, 8, 0),
            ("permanencia_uti", "total", 0, 8, 30, 30, 1),
            ("permanencia_uti", "total", 8, 16, 30, 30, 1),
            ("permanencia_uti", "total", 16, 24, 0, 30, 0),
        ]
        self.contagens = [
            (indicador, grupo, valor)
            for indicador, valores in zip(conversao.INDICADORES, [(40, 32, 8)] * 3 + [(10, 10, 0)])
            for grupo, valor in zip(conversao.GRUPOS, valores)
        ]
        self.contagens.append((*conversao.EPISODIOS_CONTINUOS, 30))

    @staticmethod
    def escrever(caminho, cabecalho, linhas):
        with caminho.open("w", newline="", encoding="utf-8") as arquivo:
            escritor = csv.writer(arquivo)
            escritor.writerow(cabecalho)
            escritor.writerows(linhas)

    def converter(self, **opcoes):
        self.escrever(self.parametros,
                      ["evento", "grupo", "horas_inicio", "horas_fim", "numerador", "denominador", "probabilidade"],
                      self.linhas)
        self.escrever(self.cobertura, ["indicador", "grupo", "quantidade"], self.contagens)
        return conversao.gerar_fatos(self.parametros, self.cobertura, **{"horas_maximas": 24, **opcoes})

    def test_converte_e_consulta_no_problog(self):
        fatos = self.converter()
        self.assertIn("frequência geral por amostra insuficiente", fatos)
        modelo = PrologString(f"""
            :- consult('{(RAIZ / "model/evolucao.pl").as_posix()}').
            {fatos}
            chega_no_turno(novo, 1).
            prioridade_uti(novo, padrao).
            ocupacao_uti_fim_turno(novo, uti2, 1).
            ocupacao_inicial_uti(internado, uti1, 16).
            query(solicita_uti_no_turno(novo, 1)).
            query(presente_uti_apos(novo, 8)).
            query(saiu_uti_no_intervalo(internado, 24)).
        """)
        resultados = get_evaluatable().create_from(modelo).evaluate()
        self.assertEqual({str(termo): p for termo, p in resultados.items()}, {
            "solicita_uti_no_turno(novo,1)": 0.25,
            "presente_uti_apos(novo,8)": 1,
            "saiu_uti_no_intervalo(internado,24)": 1,
        })

    def test_rejeita_intervalo_com_denominador_zero(self):
        self.linhas.append(("permanencia_uti", "total", 24, 32, 0, 0, ""))
        with self.assertRaisesRegex(ValueError, "Amostra de permanência insuficiente"):
            self.converter(horas_maximas=32)

    def test_rejeita_cobertura_insuficiente(self):
        self.contagens[0] = (conversao.INDICADORES[0], "total", 68)
        self.contagens[2] = (conversao.INDICADORES[0], "padrao", 36)
        with self.assertRaisesRegex(ValueError, "Cobertura de vínculo e horários insuficiente"):
            self.converter()

    def test_rejeita_cobertura_de_permanencia_incompativel(self):
        self.contagens[-1] = (*conversao.EPISODIOS_CONTINUOS, 31)
        with self.assertRaisesRegex(ValueError, "divergem no total de episódios"):
            self.converter()

    def test_fatos_usam_frequencia_das_contagens(self):
        self.linhas[1] = (*self.linhas[1][:-1], 0.3125000001)
        self.linhas[-1] = (*self.linhas[-1][:-1], 1e-13)
        fatos = self.converter()
        self.assertIn("prob_solicitacao_uti(alta, 0.3125).", fatos)
        self.assertIn("prob_permanencia_uti(16, 24, 0.0).", fatos)
        self.assertNotIn("MIMIC-IV", fatos)

    def test_rejeita_valores_invalidos(self):
        for valor in ("NaN", "inf", "1.1", "-0.01", "0.9", ""):
            with self.subTest(valor=valor):
                self.linhas[-1] = (*self.linhas[-1][:-1], valor)
                with self.assertRaisesRegex(ValueError, "Probabilidade inconsistente"):
                    self.converter()

    def test_rejeita_parametro_duplicado(self):
        self.linhas.append(self.linhas[1])
        with self.assertRaisesRegex(ValueError, "Solicitação duplicada"):
            self.converter()

    def test_rejeita_parametro_ausente(self):
        self.linhas.pop()
        with self.assertRaisesRegex(ValueError, "Falta o intervalo"):
            self.converter()

    def test_rejeita_serie_de_permanencia_inconsistente(self):
        self.linhas[-1] = ("permanencia_uti", "total", 16, 24, 0, 28, 0)
        with self.assertRaisesRegex(ValueError, "Série de permanência descontínua ou inconsistente"):
            self.converter()
