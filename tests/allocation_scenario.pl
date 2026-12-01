% Deterministic scenario for testing allocation.pl constraints and policies.
% Covers:
%   1) No double occupancy (two high-priority patients competing for 1 free ICU bed)
%   2) Departure releasing a bed for the next allocation in shift 2
%   3) Isolation transfer when a regular ward bed is free but incompatible
%   4) Reservation block (standard patient blocked from icu2 under with_reservation)
%   5) Tie-breaking by arrival order on equal priority

icu_bed(icu1).
icu_bed(icu2).
reserved_bed(icu2).

ward_bed(ward1).
ward_bed(ward2).
isolation_bed(ward2).

shift(1).
shift(2).
shift(3).
shift(4).

active_policy(with_reservation).

% Initial ICU occupation: p0 occupies icu1 in shift 1, then leaves at shift 2.
initial_occupation(p0, icu1).
stays_in_bed(p0, 1).
leaves_bed(p0, 2).

% Initial ward occupation: p_iso0 occupies ward2 (isolation room) in shift 1, leaves at shift 2.
initial_occupation(p_iso0, ward2).
stays_in_bed(p_iso0, 1).
leaves_bed(p_iso0, 2).

% Shift 1:
% - bob (standard) requests ICU; icu1 is occupied and icu2 is reserved -> transferred(bob, 1, reservation)
priority(bob, standard).
requests_icu(bob, 1).
arrival(bob, 1, 1).

% - carol (standard, needs isolation) requests ward; ward1 is free, ward2 is occupied -> transferred(carol, 1, isolation)
priority(carol, standard).
needs_isolation(carol).
requests_ward(carol, 1).
arrival(carol, 1, 1).

% Shift 2:
% - p0 and p_iso0 depart at shift 2, freeing icu1 and ward2.
% - Three ICU requesters arrive for 2 ICU beds (icu1 and icu2):
%   * alice (high, arrival 2) -> gets reserved bed icu2
%   * dave (standard, arrival 1) -> gets icu1 (ahead of eve by arrival order)
%   * eve (standard, arrival 2) -> transferred(eve, 2, capacity)
priority(alice, high).
requests_icu(alice, 2).
arrival(alice, 2, 2).

priority(dave, standard).
requests_icu(dave, 2).
arrival(dave, 2, 1).

priority(eve, standard).
requests_icu(eve, 2).
arrival(eve, 2, 2).

% - frank (standard, needs isolation) requests ward in shift 2 -> gets freed ward2!
priority(frank, standard).
needs_isolation(frank).
requests_ward(frank, 2).
arrival(frank, 2, 1).

% Shift 3 (probabilistic capacity test):
% - alice stays in icu2; dave and frank depart, freeing icu1 and ward2.
% - Two independent high-priority requests (0.5 each) compete for the 1 free ICU bed (icu1).
% - Expected probability of capacity transfer for henry (and high_priority_without_icu(3)): 0.25.
stays_in_bed(alice, 3).
leaves_bed(dave, 3).
leaves_bed(frank, 3).

priority(grace, high).
priority(henry, high).
0.5::requests_icu(grace, 3).
0.5::requests_icu(henry, 3).
arrival(grace, 3, 1).
arrival(henry, 3, 2).

% Shift 4 (no double bed per patient):
% - grace and henry do not stay in shift 4, freeing icu1; alice stays in icu2 and also emits
%   requests_ward(alice, 4) while ward1 is free -> must keep only icu2 (no second bed, no transfer).
% - ivan (standard) independently requests ICU (0.5) and ward (0.5) while both icu1 and ward1
%   are free -> gets icu1 (0.5), or ward1 only when he does not request ICU (0.25), never both.
stays_in_bed(alice, 4).
requests_ward(alice, 4).
arrival(alice, 4, 1).

priority(ivan, standard).
0.5::requests_icu(ivan, 4).
0.5::requests_ward(ivan, 4).
arrival(ivan, 4, 2).
