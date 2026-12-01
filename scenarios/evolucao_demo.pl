% Perfis fictícios com frequências agregadas geradas da MIMIC-IV Demo.
% A admissão exemplificada é um fato do cenário isolado.
:- consult('../model/evolucao.pl').
:- consult('../data/processed/parametros_uti.pl').

ocupacao_inicial_uti(internado, uti1, 24).
chega_no_turno(chegada, 2).
prioridade_uti(chegada, alta).

ocupacao_uti_fim_turno(chegada, uti2, 2) :- solicita_uti_no_turno(chegada, 2).
ocupacao_uti_fim_turno(Paciente, Leito, Turno) :- mantem_leito_uti(Paciente, Leito, Turno).

query(solicita_uti_no_turno(chegada, 2)).
query(libera_leito_uti(internado, uti1, 2)).
query(mantem_leito_uti(internado, uti1, 3)).
query(mantem_leito_uti(internado, uti1, 4)).
query(mantem_leito_uti(chegada, uti2, 3)).
query(config_evolucao_uti_invalida).
