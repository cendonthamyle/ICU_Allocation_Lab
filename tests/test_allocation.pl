% Unit and integration tests for model/allocation.pl.
% Note: allocation_policies_stub.pl mirrors model/policies.pl from tcendon's branch.
% After merging tcendon's branch into main, replace it with:
%   :- consult('../model/policies.pl').

:- consult('allocation_policies_stub.pl').
:- consult('../model/allocation.pl').
:- consult('allocation_scenario.pl').

% 1) Initial occupation and continuing stay in Shift 1
query(occupies_icu(p0, Bed, 1)).

% 2) Reservation block in Shift 1 (standard blocked from reserved icu2)
query(transferred(bob, 1, Reason)).

% 3) Isolation transfer in Shift 1 (ward1 free, ward2 occupied, carol needs isolation)
query(transferred(carol, 1, Reason)).

% 4) Shift 2 after departures: alice (high) gets icu2, dave (standard, arr 1) gets icu1,
%    eve (standard, arr 2) transferred by capacity, frank gets freed ward2
query(occupies_icu(alice, Bed, 2)).
query(occupies_icu(dave, Bed, 2)).
query(transferred(eve, 2, Reason)).
query(occupies_ward(frank, Bed, 2)).

% 5) Shift 3 probabilistic inference: 0.5 x 0.5 competing for 1 free bed -> 0.25
query(occupies_icu(grace, icu1, 3)).
query(occupies_icu(henry, icu1, 3)).
query(transferred(henry, 3, capacity)).
query(high_priority_without_icu(3)).

% 6) Shift 4 (no double bed per patient):
%    - alice stays in icu2 and also emits a ward request while ward1 is free -> stays only in icu2 (no transfer)
%    - ivan has probabilistic ICU (0.5) and ward (0.5) requests while icu1 and ward1 are free:
%      gets icu1 (0.5), gets ward1 only when he does not request ICU (0.25), never both
query(occupies_icu(alice, icu2, 4)).
query(occupies_ward(alice, Bed, 4)).
query(transferred(alice, 4, Reason)).
query(occupies_icu(ivan, icu1, 4)).
query(occupies_ward(ivan, ward1, 4)).

% 7) Invariants: neither two patients in one bed nor one patient in two beds
query(double_occupancy(_, _)).
query(patient_double_occupancy(_, _)).
