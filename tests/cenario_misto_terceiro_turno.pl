% Perfis fictícios do caso de regressão. Os parâmetros são carregados à parte.
shift(1).
shift(2).
shift(3).
icu_bed(icu1).
icu_bed(icu2).
reserved_bed(icu2).
ward_bed(ward1).
ward_bed(ward2).
isolation_bed(ward2).

priority(antigo, high).
priority(alice, high).
priority(bob, standard).
initial_occupation(antigo, icu1).
idade_inicial_uti(antigo, 8).
initial_occupation(em_enfermaria, ward2).
stays_in_bed(em_enfermaria, 1).
leaves_bed(em_enfermaria, 2).

arrival(alice, 2, 1).
arrival(bob, 2, 2).
needs_isolation(alice).

requests_ward(Paciente, 2) :-
    arrival(Paciente, 2, _),
    \+ requests_icu(Paciente, 2).

stays_in_bed(Paciente, 3) :- requests_ward(Paciente, 2).

query(occupies_ward(alice, ward2, 2)).
query(occupies_ward(alice, ward2, 3)).
query(occupies_icu(alice, icu1, 2)).
query(transferred(alice, 2, isolation)).
query(occupies_icu(bob, icu2, 2)).
query(transferred(bob, 2, reservation)).
query(config_evolucao_uti_invalida).
