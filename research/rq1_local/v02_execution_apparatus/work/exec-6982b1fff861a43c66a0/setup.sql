create user rq1_subject password 'rq1-local-only';
create user rq1_restricted password 'rq1-restricted';
create schema study_input authorization rq1_subject;
create schema study_output authorization rq1_subject;
create table study_input.observations(record_id bigint, required_value bigint);
alter table study_input.observations owner to rq1_subject;
insert into study_input.observations values (1,10),(2,20),(3,30);
grant usage on schema study_input, study_output to rq1_restricted;
grant create on schema study_output to rq1_restricted;
