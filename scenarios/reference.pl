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

priority(ward_incumbent, standard).
initial_occupation(ward_incumbent, ward1).
stays_in_bed(ward_incumbent, 1).
stays_in_bed(ward_incumbent, 2).
stays_in_bed(ward_incumbent, 3).

priority(bob, standard).
arrival(bob, 1, 1).

priority(alice, high).
arrival(alice, 2, 1).

priority(carol, standard).
arrival(carol, 3, 1).

priority(dave, standard).
arrival(dave, 3, 2).

requests_ward(Patient, Shift) :-
    arrival(Patient, Shift, _),
    \+ requests_icu(Patient, Shift).

stays_in_bed(Patient, Shift) :-
    requests_ward(Patient, Admission),
    Admission < Shift,
    Shift =< 3.

query(config_evolucao_uti_invalida).
