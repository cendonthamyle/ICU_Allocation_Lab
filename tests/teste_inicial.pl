0.5::solicita_uti(paciente1).
0.5::solicita_uti(paciente2).

demanda_excedida :-
    solicita_uti(paciente1),
    solicita_uti(paciente2).

query(demanda_excedida).