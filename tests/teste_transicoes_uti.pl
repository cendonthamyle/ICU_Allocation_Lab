% Cenário isolado com probabilidades fictícias para os testes automatizados.
:- consult('../model/evolucao.pl').

ocupacao_inicial_uti(antigo, uti1, 8).
ocupacao_inicial_uti(limites, uti2, 24).

chega_no_turno(novo, 2).
chega_no_turno(novo, 2).
prioridade_uti(novo, alta).
chega_no_turno(sem_leito, 1).
prioridade_uti(sem_leito, padrao).

prob_solicitacao_uti(alta, 0.5).
prob_solicitacao_uti(padrao, 0.2).
prob_permanencia_uti(0, 8, 0.25).
prob_permanencia_uti(8, 16, 0.5).
prob_permanencia_uti(16, 24, 0.8).
prob_permanencia_uti(24, 32, 1).
prob_permanencia_uti(32, 40, 0).
prob_permanencia_uti(40, 48, 1).

ocupacao_uti_fim_turno(novo, uti3, 2) :- solicita_uti_no_turno(novo, 2).
ocupacao_uti_fim_turno(Paciente, Leito, Turno) :- mantem_leito_uti(Paciente, Leito, Turno).

solicitacao_conjunta :- solicita_uti(novo), solicita_uti_no_turno(novo, 2).
saida_e_permanencia :- libera_leito_uti(antigo, uti1, 2), mantem_leito_uti(antigo, uti1, 2).
reaparece :- libera_leito_uti(antigo, uti1, 2), mantem_leito_uti(antigo, uti1, 3).

query(solicita_uti_no_turno(novo, 1)).
query(solicita_uti_no_turno(novo, 2)).
query(solicita_uti_no_turno(novo, 3)).
query(solicita_uti_no_turno(sem_leito, 1)).
query(solicitacao_conjunta).
query(presente_uti_apos(sem_leito, 0)).
query(presente_uti_apos(antigo, 16)).
query(presente_uti_apos(antigo, 24)).
query(saiu_uti_no_intervalo(antigo, 16)).
query(saiu_uti_no_intervalo(antigo, 24)).
query(presente_uti_apos(novo, 0)).
query(presente_uti_apos(novo, 8)).
query(mantem_leito_uti(antigo, uti1, 1)).
query(mantem_leito_uti(antigo, uti1, 2)).
query(mantem_leito_uti(antigo, uti1, 3)).
query(libera_leito_uti(antigo, uti1, 2)).
query(libera_leito_uti(antigo, uti1, 3)).
query(libera_leito_uti(novo, uti3, 3)).
query(mantem_leito_uti(limites, uti2, 2)).
query(mantem_leito_uti(limites, uti2, 4)).
query(libera_leito_uti(limites, uti2, 2)).
query(libera_leito_uti(limites, uti2, 3)).
query(libera_leito_uti(limites, uti2, 4)).
query(saida_e_permanencia).
query(reaparece).
