% Os dois testes de política reutilizam estes perfis e probabilidades fictícias.
shift(1).
shift(2).
shift(3).
icu_bed(icu1).
icu_bed(icu2).
reserved_bed(icu2).

priority(antigo, high).
priority(fixo, high).
priority(novo, standard).
initial_occupation(antigo, icu2).
idade_inicial_uti(antigo, 8).
initial_occupation(fixo, icu1).
idade_inicial_uti(fixo, 24).
arrival(novo, 2, 1).

prob_solicitacao_uti(padrao, 1).
prob_permanencia_uti(0, 8, 1).
prob_permanencia_uti(8, 16, 0.5).
prob_permanencia_uti(16, 24, 0.8).
prob_permanencia_uti(24, 32, 1).
prob_permanencia_uti(32, 40, 1).
prob_permanencia_uti(40, 48, 1).

ocupou_leito_liberado :-
    ocupa_novo,
    libera_leito_uti(antigo, icu2, 2).

ocupou_leito_retido :-
    ocupa_novo,
    mantem_leito_uti(antigo, icu2, 2).

ocupa_novo :- occupies_icu(novo, icu2, 2).

query(requests_icu(novo, 2)).
query(ocupou_leito_liberado).
query(ocupou_leito_retido).
query(double_occupancy(icu2, 2)).
query(occupies_icu(antigo, icu2, 2)).
query(occupies_icu(antigo, icu2, 3)).
query(occupies_icu(novo, icu2, 2)).
query(occupies_icu(novo, icu2, 3)).
query(libera_leito_uti(antigo, icu2, 2)).
query(libera_leito_uti(antigo, icu2, 3)).
query(libera_leito_uti(novo, icu2, 4)).
query(presente_uti_apos(novo, 8)).
query(transferred(novo, 2, capacity)).
query(transferred(novo, 2, reservation)).
query(high_priority_without_icu(2)).
query(config_evolucao_uti_invalida).
