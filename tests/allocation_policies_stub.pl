% Temporary mirror of model/policies.pl from origin/tcendon/reservation_policies_and_evaluation
% so tests/test_allocation.pl runs standalone on phgomide/bed_allocation.
% After merging tcendon's branch into main, switch test_allocation.pl to consult('../model/policies.pl').

priority_group(high).
priority_group(standard).

eligible_under_policy(no_reservation, Patient, Bed, Shift) :-
    priority(Patient, Group),
    priority_group(Group),
    icu_bed(Bed),
    shift(Shift).

eligible_under_policy(with_reservation, Patient, Bed, Shift) :-
    priority(Patient, high),
    icu_bed(Bed),
    shift(Shift).

eligible_under_policy(with_reservation, Patient, Bed, Shift) :-
    priority(Patient, standard),
    icu_bed(Bed),
    shift(Shift),
    \+ reserved_bed(Bed).

blocked_by_reservation(with_reservation, Patient, Bed, Shift) :-
    priority(Patient, standard),
    icu_bed(Bed),
    reserved_bed(Bed),
    shift(Shift).

has_allowed_bed(Policy, Patient, Shift) :-
    candidate_bed(Patient, Bed, Shift),
    eligible_under_policy(Policy, Patient, Bed, Shift).

has_blocked_bed(Policy, Patient, Shift) :-
    candidate_bed(Patient, Bed, Shift),
    blocked_by_reservation(Policy, Patient, Bed, Shift).

prevented_by_reservation(Policy, Patient, Shift) :-
    has_blocked_bed(Policy, Patient, Shift),
    \+ has_allowed_bed(Policy, Patient, Shift).
