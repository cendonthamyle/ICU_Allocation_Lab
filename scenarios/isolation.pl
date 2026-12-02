shift(1).
shift(2).
shift(3).

icu_bed(icu1).
icu_bed(icu2).
reserved_bed(icu2).

ward_bed(ward1).
ward_bed(ward2).
isolation_bed(ward2).

priority(incumbent, high).
initial_occupation(incumbent, icu1).
idade_inicial_uti(incumbent, 8).

priority(isolation_incumbent, standard).
initial_occupation(isolation_incumbent, ward2).
stays_in_bed(isolation_incumbent, 1).
stays_in_bed(isolation_incumbent, 2).
stays_in_bed(isolation_incumbent, 3).

priority(alice, high).
needs_isolation(alice).
arrival(alice, 2, 1).

priority(bob, standard).
arrival(bob, 3, 1).

priority(carol, high).
arrival(carol, 3, 2).

priority(dave, standard).
arrival(dave, 3, 3).

requests_ward(Patient, Shift) :-
    arrival(Patient, Shift, _),
    \+ requests_icu(Patient, Shift).

stays_in_bed(Patient, Shift) :-
    requests_ward(Patient, Admission),
    Admission < Shift,
    Shift =< 3.

query(config_evolucao_uti_invalida).