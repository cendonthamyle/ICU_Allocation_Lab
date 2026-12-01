% O cenário fornece perfis e a ocupação. A extração fornece os parâmetros.
% Os cenários antigos também podem declarar diretamente os marcos e sorteios.
chega_no_turno(_, _) :- fail.
prioridade_uti(_, _) :- fail.
ocupacao_inicial_uti(_, _, _) :- fail.
ocupacao_uti_fim_turno(_, _, _) :- fail.
prob_solicitacao_uti(_, _) :- fail.
prob_permanencia_uti(_, _, _) :- fail.

% A regra probabilística depende da identidade do paciente e de sua chance.
% O turno é usado somente para disponibilizar o resultado do sorteio.
P::solicita_uti(Paciente) :-
    chance_solicitacao_uti(Paciente, P).

chance_solicitacao_uti(Paciente, P) :-
    chegada_simulada_uti(Paciente, _),
    prioridade_uti(Paciente, Grupo),
    \+ prioridade_uti_conflitante(Paciente),
    prob_solicitacao_uti(Grupo, P),
    probabilidade_valida_uti(P),
    \+ parametro_solicitacao_conflitante_uti(Grupo).

chegada_simulada_uti(Paciente, Turno) :-
    chega_no_turno(Paciente, Turno),
    turno_de_chegada_valido_uti(Turno),
    \+ chegada_uti_conflitante(Paciente),
    \+ ocupacao_inicial_uti(Paciente, _, _).

chegada_uti_conflitante(Paciente) :-
    chega_no_turno(Paciente, Turno),
    chega_no_turno(Paciente, Outro),
    Turno \= Outro.

prioridade_uti_conflitante(Paciente) :-
    prioridade_uti(Paciente, Grupo),
    prioridade_uti(Paciente, Outro),
    Grupo \= Outro.

solicita_uti_no_turno(Paciente, Turno) :-
    chegada_simulada_uti(Paciente, Turno),
    solicita_uti(Paciente).

% Os dois desfechos são complementares para o mesmo paciente e intervalo.
P::continua_uti(Paciente, Inicio); Q::encerra_uti(Paciente, Inicio) :-
    chance_permanencia_uti(Paciente, Inicio, P),
    Q is 1 - P.

chance_permanencia_uti(Paciente, Inicio, P) :-
    perfil_uti(Paciente),
    parametro_permanencia_valido_uti(Inicio, _, P).

perfil_uti(Paciente) :- chegada_simulada_uti(Paciente, _).
perfil_uti(Paciente) :- ocupacao_inicial_valida_uti(Paciente, _, _).

proximo_marco_uti(Inicio, Fim) :-
    parametro_permanencia_valido_uti(Inicio, Fim, _).

parametro_permanencia_valido_uti(Inicio, Fim, P) :-
    prob_permanencia_uti(Inicio, Fim, P),
    intervalo_valido_uti(Inicio, Fim),
    probabilidade_valida_uti(P),
    \+ parametro_permanencia_conflitante_uti(Inicio).

intervalo_valido_uti(Inicio, Fim) :-
    marco_valido_uti(Inicio),
    integer(Fim),
    Fim =:= Inicio + 8.

probabilidade_valida_uti(P) :-
    number(P),
    P >= 0,
    P =< 1.

parametro_solicitacao_conflitante_uti(Grupo) :-
    prob_solicitacao_uti(Grupo, P),
    prob_solicitacao_uti(Grupo, Outra),
    P \= Outra.

parametro_permanencia_conflitante_uti(Inicio) :-
    prob_permanencia_uti(Inicio, Fim, P),
    prob_permanencia_uti(Inicio, OutroFim, Outra),
    faixa(Fim, P) \= faixa(OutroFim, Outra).

marco_valido_uti(Horas) :-
    integer(Horas),
    Horas >= 0,
    Horas mod 8 =:= 0.

ocupacao_inicial_valida_uti(Paciente, Leito, Horas) :-
    ocupacao_inicial_uti(Paciente, Leito, Horas),
    marco_valido_uti(Horas),
    \+ ocupacao_inicial_conflitante_uti(Paciente),
    \+ chega_no_turno(Paciente, _).

ocupacao_inicial_conflitante_uti(Paciente) :-
    ocupacao_inicial_uti(Paciente, Leito, Horas),
    ocupacao_inicial_uti(Paciente, OutroLeito, OutrasHoras),
    ocupacao(Leito, Horas) \= ocupacao(OutroLeito, OutrasHoras).

% O marco inicial é observado no começo do turno 1 ou na admissão à UTI.
% Cada marco posterior indica que o episódio ultrapassou esse total de horas.
marco_inicial_uti(Paciente, Horas) :-
    ocupacao_inicial_valida_uti(Paciente, _, Horas).

marco_inicial_uti(Paciente, 0) :-
    chegada_simulada_uti(Paciente, Turno),
    ocupacao_uti_fim_turno(Paciente, _, Turno).

presente_uti_apos(Paciente, Horas) :-
    marco_inicial_uti(Paciente, Horas).

presente_uti_apos(Paciente, HorasFim) :-
    proximo_marco_uti(HorasInicio, HorasFim),
    presente_uti_apos(Paciente, HorasInicio),
    continua_uti(Paciente, HorasInicio).

saiu_uti_no_intervalo(Paciente, HorasFim) :-
    proximo_marco_uti(HorasInicio, HorasFim),
    presente_uti_apos(Paciente, HorasInicio),
    encerra_uti(Paciente, HorasInicio).

% A ocupação inicial é conhecida no início do turno 1. A fronteira 4 permite
% observar o fim do turno 3 sem criar um turno adicional de alocação.
mantem_leito_uti(Paciente, Leito, 1) :-
    ocupacao_inicial_valida_uti(Paciente, Leito, _).

mantem_leito_uti(Paciente, Leito, Turno) :-
    ocupante_uti_anterior(Paciente, Leito, Turno, Horas),
    continua_uti(Paciente, Horas).

libera_leito_uti(Paciente, Leito, Turno) :-
    ocupante_uti_anterior(Paciente, Leito, Turno, Horas),
    encerra_uti(Paciente, Horas).

ocupante_uti_anterior(Paciente, Leito, Turno, Horas) :-
    horario_transicao_uti(Paciente, Turno, Horas),
    Anterior is Turno - 1,
    ocupacao_uti_fim_turno(Paciente, Leito, Anterior).

horario_transicao_uti(Paciente, Turno, Horas) :-
    between(2, 4, Turno),
    Anterior is Turno - 1,
    horas_uti_no_turno(Paciente, Anterior, Horas).

horas_uti_no_turno(Paciente, Turno, Horas) :-
    ocupacao_inicial_valida_uti(Paciente, _, HorasIniciais),
    Horas is HorasIniciais + 8 * (Turno - 1).

horas_uti_no_turno(Paciente, Turno, Horas) :-
    chegada_simulada_uti(Paciente, Chegada),
    Chegada =< Turno,
    Horas is 8 * (Turno - Chegada).

turno_de_chegada_valido_uti(Turno) :-
    integer(Turno),
    between(1, 3, Turno).

% Consultas de validação para cenários com parâmetros externos.
config_evolucao_uti_invalida :- problema_evolucao_uti(_).

problema_evolucao_uti(prioridades_conflitantes(Paciente)) :-
    prioridade_uti_conflitante(Paciente).

problema_evolucao_uti(chegadas_conflitantes(Paciente)) :-
    chegada_uti_conflitante(Paciente).

problema_evolucao_uti(chegada_fora_do_horizonte(Paciente, Turno)) :-
    chega_no_turno(Paciente, Turno),
    \+ turno_de_chegada_valido_uti(Turno).

problema_evolucao_uti(internado_com_chegada(Paciente)) :-
    ocupacao_inicial_uti(Paciente, _, _),
    chega_no_turno(Paciente, _).

problema_evolucao_uti(ocupacao_inicial_conflitante(Paciente)) :-
    ocupacao_inicial_conflitante_uti(Paciente).

problema_evolucao_uti(idade_inicial_invalida(Paciente, Leito)) :-
    ocupacao_inicial_uti(Paciente, Leito, Horas),
    \+ marco_valido_uti(Horas).

problema_evolucao_uti(solicitacao_ausente(Paciente, Grupo)) :-
    chega_no_turno(Paciente, _),
    prioridade_uti(Paciente, Grupo),
    \+ prob_solicitacao_uti(Grupo, _).

problema_evolucao_uti(probabilidade_solicitacao_invalida(Grupo, P)) :-
    prob_solicitacao_uti(Grupo, P),
    \+ probabilidade_valida_uti(P).

problema_evolucao_uti(parametro_solicitacao_conflitante(Grupo)) :-
    parametro_solicitacao_conflitante_uti(Grupo).

problema_evolucao_uti(intervalo_permanencia_invalido(Inicio, Fim)) :-
    prob_permanencia_uti(Inicio, Fim, _),
    \+ intervalo_valido_uti(Inicio, Fim).

problema_evolucao_uti(probabilidade_permanencia_invalida(Inicio, Fim, P)) :-
    prob_permanencia_uti(Inicio, Fim, P),
    \+ probabilidade_valida_uti(P).

problema_evolucao_uti(parametro_permanencia_conflitante(Inicio)) :-
    parametro_permanencia_conflitante_uti(Inicio).

problema_evolucao_uti(permanencia_ausente(Paciente, Turno, Horas)) :-
    horario_transicao_uti(Paciente, Turno, Horas),
    Fim is Horas + 8,
    \+ prob_permanencia_uti(Horas, Fim, _).
