% Adapta os contratos de allocation.pl aos perfis e desfechos da evolução.
:- consult('evolucao.pl').

idade_inicial_uti(_, _) :- fail.

grupo_evolucao_uti(high, alta).
grupo_evolucao_uti(standard, padrao).

chega_no_turno(Paciente, Turno) :-
    arrival(Paciente, Turno, _).

prioridade_uti(Paciente, Grupo) :-
    priority(Paciente, Prioridade),
    grupo_evolucao_uti(Prioridade, Grupo).

ocupacao_inicial_uti(Paciente, Leito, Horas) :-
    initial_occupation(Paciente, Leito),
    icu_bed(Leito),
    idade_inicial_uti(Paciente, Horas).

ocupacao_uti_fim_turno(Paciente, Leito, Turno) :-
    occupies_icu(Paciente, Leito, Turno).

requests_icu(Paciente, Turno) :-
    solicita_uti_no_turno(Paciente, Turno).

% allocation.pl combina esses desfechos com sua própria ocupação anterior.
% Consultar occupies_icu/3 aqui recriaria a alocação dentro da fila do turno.
presenca_possivel_uti(Paciente, Turno) :- requests_icu(Paciente, Turno).
presenca_possivel_uti(Paciente, Turno) :- permanencia_possivel_uti(Paciente, Turno).

% A projeção depende apenas da evolução de UTI. O cenário também pode
% fornecer stays_in_bed/2 para pacientes de enfermaria.
permanencia_possivel_uti(Paciente, 1) :-
    ocupacao_inicial_valida_uti(Paciente, _, _).

permanencia_possivel_uti(Paciente, Turno) :-
    transicao_possivel_uti(Paciente, Turno, Horas),
    continua_uti(Paciente, Horas).

stays_in_bed(Paciente, Turno) :-
    permanencia_possivel_uti(Paciente, Turno).

leaves_bed(Paciente, Turno) :-
    transicao_possivel_uti(Paciente, Turno, Horas),
    encerra_uti(Paciente, Horas).

transicao_possivel_uti(Paciente, Turno, Horas) :-
    horario_transicao_uti(Paciente, Turno, Horas),
    Anterior is Turno - 1,
    presenca_possivel_uti(Paciente, Anterior).

problema_evolucao_uti(idade_inicial_ausente(Paciente, Leito)) :-
    initial_occupation(Paciente, Leito),
    icu_bed(Leito),
    \+ idade_inicial_uti(Paciente, _).

problema_evolucao_uti(prioridade_ausente_ou_invalida(Paciente)) :-
    chega_no_turno(Paciente, _),
    \+ prioridade_uti(Paciente, _).
