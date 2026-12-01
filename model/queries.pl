:- use_module(library(lists)).

evaluation_shift(Shift) :-
    shift(Shift),
    Shift >= 1,
    Shift =< 3.

icu_compatible_patient(Patient) :-
    icu_bed(Bed),
    compatible_bed(Patient, Bed).

icu_demand_patient(Patient, Shift) :-
    continuing_entry(Shift, Patient-Bed),
    icu_bed(Bed).

icu_demand_patient(Patient, Shift) :-
    requests_icu(Patient, Shift),
    icu_compatible_patient(Patient).

icu_demand_exceeds_capacity(Shift) :-
    evaluation_shift(Shift),
    findall(Bed, icu_bed(Bed), RawBeds),
    sort(RawBeds, Beds),
    length(Beds, Capacity),
    findall(Patient, icu_demand_patient(Patient, Shift), RawPatients),
    sort(RawPatients, Patients),
    length(Patients, Demand),
    Demand > Capacity.

patient_in_icu(Patient, Shift) :-
    occupies_icu(Patient, _, Shift).

compatible_high_priority_without_icu(Shift) :-
    evaluation_shift(Shift),
    requests_icu(Patient, Shift),
    priority(Patient, high),
    icu_compatible_patient(Patient),
    \+ patient_in_icu(Patient, Shift).

transfer_reason(capacity).
transfer_reason(reservation).
transfer_reason(isolation).

any_transfer(Shift) :-
    evaluation_shift(Shift),
    transferred(_, Shift, _).

transfer_by_reason(Shift, Reason) :-
    evaluation_shift(Shift),
    transfer_reason(Reason),
    transferred(_, Shift, Reason).

icu_bed_occupied(Bed, Shift) :-
    evaluation_shift(Shift),
    icu_bed(Bed),
    occupies_icu(_, Bed, Shift).

query(icu_demand_exceeds_capacity(Shift)) :-
    evaluation_shift(Shift).

query(compatible_high_priority_without_icu(Shift)) :-
    evaluation_shift(Shift).

query(any_transfer(Shift)) :-
    evaluation_shift(Shift).

query(transfer_by_reason(Shift, Reason)) :-
    evaluation_shift(Shift),
    transfer_reason(Reason).

query(icu_bed_occupied(Bed, Shift)) :-
    evaluation_shift(Shift),
    icu_bed(Bed).