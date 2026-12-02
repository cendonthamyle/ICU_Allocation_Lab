shift(1).
shift(2).
shift(3).

icu_bed(icu1).
icu_bed(icu2).
reserved_bed(icu2).

priority(incumbent, high).
initial_occupation(incumbent, icu1).
idade_inicial_uti(incumbent, 0).

priority(bob, standard).
arrival(bob, 1, 1).

priority(alice, high).
arrival(alice, 2, 1).

prob_solicitacao_uti(alta, 1).
prob_solicitacao_uti(padrao, 1).

prob_permanencia_uti(0, 8, 1).
prob_permanencia_uti(8, 16, 1).
prob_permanencia_uti(16, 24, 1).


query(config_evolucao_uti_invalida).

query(occupies_icu(incumbent, icu1, 1)).
query(occupies_icu(incumbent, icu1, 2)).
query(occupies_icu(incumbent, icu1, 3)).

query(occupies_icu(bob, icu2, 1)).
query(occupies_icu(bob, icu2, 2)).
query(occupies_icu(bob, icu2, 3)).

query(occupies_icu(alice, icu2, 2)).
query(occupies_icu(alice, icu2, 3)).

query(transferred(bob, 1, reservation)).
query(transferred(alice, 2, capacity)).

bed_conflict :-
    shift(Shift),
    icu_bed(Bed),
    double_occupancy(Bed, Shift).

patient_conflict :-
    shift(Shift),
    priority(Patient, _),
    patient_double_occupancy(Patient, Shift).

query(bed_conflict).
query(patient_conflict).