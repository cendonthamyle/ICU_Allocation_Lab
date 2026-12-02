% Author: Pedro Gomide
% Date: 2026-11-28
% Description: ICU and ward bed allocation rules per shift.
%
% Scenario inputs:
%   icu_bed(Bed).                   % e.g., icu1, icu2
%   ward_bed(Bed).                  % e.g., ward1, ward2
%   reserved_bed(Bed).              % exactly one ICU bed reserved under with_reservation
%   isolation_bed(Bed).             % beds compatible with patients needing isolation
%   shift(Shift).                   % 1, 2, 3
%   priority(Patient, Group).       % high | standard
%   needs_isolation(Patient).       % declared when patient requires isolation
%   arrival(Patient, Shift, Order). % arrival shift and tie-breaking order
%   active_policy(Policy).          % no_reservation | with_reservation
%
% Evolution inputs (Pessoa 2 - align exact names on integration):
%   initial_occupation(Patient, Bed).
%   stays_in_bed(Patient, Shift).
%   leaves_bed(Patient, Shift).
%   requests_icu(Patient, Shift).
%   requests_ward(Patient, Shift).
%
% Policy inputs (Pessoa 3 - model/policies.pl):
%   eligible_under_policy(Policy, Patient, Bed, Shift).
%   prevented_by_reservation(Policy, Patient, Shift).
%
% Outputs provided by this module:
%   candidate_bed(Patient, Bed, Shift).        % free & compatible at decision moment (unhoused patient)
%   occupies_icu(Patient, Bed, Shift).         % patient occupies ICU bed in shift
%   occupies_ward(Patient, Bed, Shift).        % patient occupies ward bed in shift
%   transferred(Patient, Shift, Reason).       % Reason: reservation | isolation | capacity
%   high_priority_without_icu(Shift).          % true if high-priority ICU requester transferred
%   double_occupancy(Bed, Shift).              % safety check: two patients in same bed (should never hold)
%   patient_double_occupancy(Patient, Shift).  % safety check: one patient in two beds (should never hold)

:- use_module(library(lists)).

% Fallback clauses so ProbLog does not fail with UnknownClause when a scenario
% omits optional facts (e.g., no isolation patients or no departures).
ward_bed(_) :- fail.
reserved_bed(_) :- fail.
isolation_bed(_) :- fail.
needs_isolation(_) :- fail.
initial_occupation(_, _) :- fail.
stays_in_bed(_, _) :- fail.
leaves_bed(_, _) :- fail.
requests_icu(_, _) :- fail.
requests_ward(_, _) :- fail.
arrival(_, _, _) :- fail.

% ===========================================================================
% Step 2: Bed types and isolation compatibility
% ===========================================================================

bed_type(Bed, icu) :-
    icu_bed(Bed).

bed_type(Bed, ward) :-
    ward_bed(Bed).

% A patient needing isolation is compatible only with beds marked isolation_bed.
compatible_bed(Patient, Bed) :-
    needs_isolation(Patient),
    bed_type(Bed, _),
    isolation_bed(Bed).

% A patient not needing isolation is compatible with any ICU or ward bed.
compatible_bed(Patient, Bed) :-
    priority(Patient, _),
    \+ needs_isolation(Patient),
    bed_type(Bed, _).

% ===========================================================================
% Step 3: Shift occupation update (keep stayers, release departed beds)
% ===========================================================================

continuing_entry(1, Patient-Bed) :-
    initial_occupation(Patient, Bed),
    stays_in_bed(Patient, 1),
    \+ leaves_bed(Patient, 1).

continuing_entry(Shift, Patient-Bed) :-
    shift(Shift),
    Shift > 1,
    PrevShift is Shift - 1,
    occupied_at_end(PrevShift, Patient, Bed),
    stays_in_bed(Patient, Shift),
    \+ leaves_bed(Patient, Shift).

continuing_occupants(Shift, Pairs) :-
    shift(Shift),
    findall(Pair, continuing_entry(Shift, Pair), Raw),
    sort(Raw, Pairs).

beds_from_pairs([], []).
beds_from_pairs([_-Bed | Rest], [Bed | Beds]) :-
    beds_from_pairs(Rest, Beds).

% ===========================================================================
% Step 4: Ordered request queue per shift (priority -> arrival -> patient ID)
% ===========================================================================

priority_rank(Patient, 1) :-
    priority(Patient, high).

priority_rank(Patient, 2) :-
    priority(Patient, standard).

arrival_order(Patient, Shift, Order) :-
    arrival(Patient, Shift, Order).

arrival_order(Patient, Shift, 999999) :-
    shift(Shift),
    priority(Patient, _),
    \+ arrival(Patient, Shift, _).

request_item(Shift, req(Rank, Order, Patient, icu)) :-
    requests_icu(Patient, Shift),
    priority_rank(Patient, Rank),
    arrival_order(Patient, Shift, Order).

request_item(Shift, req(Rank, Order, Patient, ward)) :-
    requests_ward(Patient, Shift),
    priority_rank(Patient, Rank),
    arrival_order(Patient, Shift, Order).

ordered_requests(Shift, Ordered) :-
    shift(Shift),
    findall(Item, request_item(Shift, Item), Raw),
    sort(Raw, Ordered).

% ===========================================================================
% Step 5: Sequential allocation (unique bed and patient) + policy integration
% ===========================================================================

shift_trace(Policy, Shift, OccPairsOut, Outcomes) :-
    continuing_occupants(Shift, InitialPairs),
    beds_from_pairs(InitialPairs, InitialBeds),
    ordered_requests(Shift, Queue),
    process_queue(Policy, Shift, Queue, InitialPairs, InitialBeds, OccPairsOut, Outcomes).

process_queue(_, _, [], Pairs, _, Pairs, []).
process_queue(
    Policy,
    Shift,
    [req(_, _, Patient, Unit) | Rest],
    PairsIn,
    BedsIn,
    PairsOut,
    [outcome(Patient, Unit, BedsIn, Decision) | OutcomesRest]
) :-
    decide_patient(Policy, Patient, Shift, Unit, BedsIn, Decision, NewBeds, PairsIn, NewPairs),
    process_queue(Policy, Shift, Rest, NewPairs, NewBeds, PairsOut, OutcomesRest).

% Choose the best free, compatible, policy-eligible bed (if one exists).
preferred_bed(Policy, Patient, Shift, Unit, BedsIn, Bed) :-
    findall(pref(Score, B), scored_eligible_bed(Policy, Patient, Shift, Unit, BedsIn, Score, B), Raw),
    sort(Raw, [pref(_, Bed) | _]).

scored_eligible_bed(Policy, Patient, Shift, icu, BedsIn, Score, Bed) :-
    icu_bed(Bed),
    \+ member(Bed, BedsIn),
    compatible_bed(Patient, Bed),
    eligible_under_policy(Policy, Patient, Bed, Shift),
    icu_preference_score(Policy, Patient, Bed, Score).

scored_eligible_bed(_, Patient, _, ward, BedsIn, Score, Bed) :-
    ward_bed(Bed),
    \+ member(Bed, BedsIn),
    compatible_bed(Patient, Bed),
    ward_preference_score(Patient, Bed, Score).

% Under with_reservation, high priority prefers the reserved bed first when free
% so the non-reserved ICU bed stays available for standard-priority patients.
icu_preference_score(with_reservation, Patient, Bed, 0) :-
    priority(Patient, high),
    reserved_bed(Bed),
    \+ isolation_bed(Bed).

icu_preference_score(with_reservation, Patient, Bed, 1) :-
    priority(Patient, high),
    reserved_bed(Bed),
    isolation_bed(Bed).

icu_preference_score(_, Patient, Bed, 2) :-
    priority(Patient, _),
    \+ reserved_bed(Bed),
    \+ isolation_bed(Bed).

icu_preference_score(_, Patient, Bed, 3) :-
    priority(Patient, _),
    \+ reserved_bed(Bed),
    isolation_bed(Bed).

icu_preference_score(no_reservation, Patient, Bed, 4) :-
    priority(Patient, _),
    reserved_bed(Bed).

icu_preference_score(with_reservation, Patient, Bed, 4) :-
    priority(Patient, standard),
    reserved_bed(Bed).

% Keep regular ward beds preferred before consuming the isolation room.
ward_preference_score(Patient, Bed, 0) :-
    \+ needs_isolation(Patient),
    \+ isolation_bed(Bed).

ward_preference_score(Patient, Bed, 1) :-
    \+ needs_isolation(Patient),
    isolation_bed(Bed).

ward_preference_score(Patient, Bed, 0) :-
    needs_isolation(Patient),
    isolation_bed(Bed).

patient_has_bed(Patient, [Patient-_ | _]).
patient_has_bed(Patient, [Other-_ | Rest]) :-
    Other \= Patient,
    patient_has_bed(Patient, Rest).

% Never allocate a second bed if the patient already occupies one in this shift.
decide_patient(_, Patient, _, _, BedsIn, already_allocated, BedsIn, PairsIn, PairsIn) :-
    patient_has_bed(Patient, PairsIn).

decide_patient(Policy, Patient, Shift, Unit, BedsIn, allocated(Bed), [Bed | BedsIn], PairsIn, [Patient-Bed | PairsIn]) :-
    \+ patient_has_bed(Patient, PairsIn),
    preferred_bed(Policy, Patient, Shift, Unit, BedsIn, Bed).

decide_patient(Policy, Patient, Shift, Unit, BedsIn, unallocated, BedsIn, PairsIn, PairsIn) :-
    \+ patient_has_bed(Patient, PairsIn),
    \+ preferred_bed(Policy, Patient, Shift, Unit, BedsIn, _).

% Expose candidate_bed/3 required by model/policies.pl without circular dependency.
candidate_bed(Patient, Bed, Shift) :-
    active_policy(Policy),
    shift_trace(Policy, Shift, _, Outcomes),
    member(outcome(Patient, Unit, BedsIn, Decision), Outcomes),
    Decision \= already_allocated,
    bed_type(Bed, Unit),
    \+ member(Bed, BedsIn),
    compatible_bed(Patient, Bed).

% ===========================================================================
% Step 6: Final occupation, transfer reason classification, and invariants
% ===========================================================================

has_free_unit_bed(Unit, BedsIn) :-
    bed_type(Bed, Unit),
    \+ member(Bed, BedsIn).

has_free_compatible_bed(Patient, Unit, BedsIn) :-
    bed_type(Bed, Unit),
    \+ member(Bed, BedsIn),
    compatible_bed(Patient, Bed).

classify_transfer(Policy, Patient, Shift, icu, _, reservation) :-
    prevented_by_reservation(Policy, Patient, Shift).

classify_transfer(Policy, Patient, Shift, icu, BedsIn, isolation) :-
    \+ prevented_by_reservation(Policy, Patient, Shift),
    has_free_unit_bed(icu, BedsIn),
    \+ has_free_compatible_bed(Patient, icu, BedsIn).

classify_transfer(Policy, Patient, Shift, icu, BedsIn, capacity) :-
    \+ prevented_by_reservation(Policy, Patient, Shift),
    \+ (has_free_unit_bed(icu, BedsIn), \+ has_free_compatible_bed(Patient, icu, BedsIn)).

classify_transfer(_, Patient, _, ward, BedsIn, isolation) :-
    has_free_unit_bed(ward, BedsIn),
    \+ has_free_compatible_bed(Patient, ward, BedsIn).

classify_transfer(_, Patient, _, ward, BedsIn, capacity) :-
    \+ (has_free_unit_bed(ward, BedsIn), \+ has_free_compatible_bed(Patient, ward, BedsIn)).

occupied_at_end(Shift, Patient, Bed) :-
    active_policy(Policy),
    shift_trace(Policy, Shift, OccPairsOut, _),
    member(Patient-Bed, OccPairsOut).

occupies_icu(Patient, Bed, Shift) :-
    occupied_at_end(Shift, Patient, Bed),
    icu_bed(Bed).

occupies_ward(Patient, Bed, Shift) :-
    occupied_at_end(Shift, Patient, Bed),
    ward_bed(Bed).

transferred(Patient, Shift, Reason) :-
    active_policy(Policy),
    shift_trace(Policy, Shift, _, Outcomes),
    member(outcome(Patient, Unit, BedsIn, unallocated), Outcomes),
    classify_transfer(Policy, Patient, Shift, Unit, BedsIn, Reason).

high_priority_without_icu(Shift) :-
    transferred(Patient, Shift, _),
    priority(Patient, high),
    requests_icu(Patient, Shift).

double_occupancy(Bed, Shift) :-
    occupied_at_end(Shift, P1, Bed),
    occupied_at_end(Shift, P2, Bed),
    P1 \= P2.

patient_double_occupancy(Patient, Shift) :-
    occupied_at_end(Shift, Patient, Bed1),
    occupied_at_end(Shift, Patient, Bed2),
    Bed1 \= Bed2.
