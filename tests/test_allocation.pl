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

% 6) Invariant: no bed ever holds two distinct patients in the same shift
query(double_occupancy(_, _)).
