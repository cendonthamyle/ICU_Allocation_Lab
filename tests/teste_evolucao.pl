:- consult('../model/evolucao.pl').

% Um paciente novo só pode solicitar UTI no turno de chegada.
chega_no_turno(paciente2, 2).
0.5::solicita_uti(paciente2).

% O paciente fictício já ultrapassou 8 horas em UTI.
marco_inicial_uti(paciente1, 8).
proximo_marco_uti(8, 16).
proximo_marco_uti(16, 24).

% Em cada intervalo, permanecer e sair são alternativas do mesmo sorteio.
% As probabilidades são fictícias e condicionadas à presença no marco inicial.
0.5::continua_uti(paciente1, 8); 0.5::encerra_uti(paciente1, 8).
0.8::continua_uti(paciente1, 16); 0.2::encerra_uti(paciente1, 16).

reaparece_apos_saida :-
    saiu_uti_no_intervalo(paciente1, 16),
    presente_uti_apos(paciente1, 24).

% Neste caso isolado, o paciente ocupa o leito 1 até sair.
leito_liberado_no_intervalo(leito1, HorasFim) :-
    saiu_uti_no_intervalo(paciente1, HorasFim).

query(solicita_uti_no_turno(paciente2, 1)).
query(solicita_uti_no_turno(paciente2, 2)).
query(presente_uti_apos(paciente1, 16)).
query(presente_uti_apos(paciente1, 24)).
query(saiu_uti_no_intervalo(paciente1, 16)).
query(saiu_uti_no_intervalo(paciente1, 24)).
query(reaparece_apos_saida).
query(leito_liberado_no_intervalo(leito1, 16)).
