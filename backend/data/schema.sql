
PRAGMA foreign_keys = ON;
CREATE TABLE patients (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT '', sex TEXT NOT NULL, age INTEGER NOT NULL CHECK(age>=0), background TEXT NOT NULL
);
CREATE TABLE cases (
 id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL REFERENCES patients(id),
 opening TEXT NOT NULL, hard_opening TEXT, hard_behavior TEXT, unknown_response TEXT
);
CREATE TABLE diseases (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, code TEXT);
CREATE TABLE disease_aliases (
 disease_id INTEGER NOT NULL REFERENCES diseases(id), alias TEXT NOT NULL,
 PRIMARY KEY(disease_id,alias)
);
CREATE TABLE case_diagnoses (
 case_id INTEGER PRIMARY KEY REFERENCES cases(id), disease_id INTEGER NOT NULL REFERENCES diseases(id),
 note TEXT, differentiation TEXT
);
CREATE TABLE symptoms (id INTEGER PRIMARY KEY, description TEXT NOT NULL UNIQUE);
CREATE TABLE case_symptoms (
 case_id INTEGER NOT NULL REFERENCES cases(id), fact_key TEXT NOT NULL,
 symptom_id INTEGER NOT NULL REFERENCES symptoms(id), label TEXT NOT NULL,
 position INTEGER NOT NULL, opening_fact INTEGER NOT NULL DEFAULT 0 CHECK(opening_fact IN (0,1)),
 PRIMARY KEY(case_id,fact_key)
);
CREATE TABLE question_cues (
 case_id INTEGER NOT NULL, fact_key TEXT NOT NULL, position INTEGER NOT NULL, cue TEXT NOT NULL,
 PRIMARY KEY(case_id,fact_key,position),
 FOREIGN KEY(case_id,fact_key) REFERENCES case_symptoms(case_id,fact_key)
);
CREATE TABLE patient_history (
 patient_id INTEGER NOT NULL REFERENCES patients(id), position INTEGER NOT NULL,
 time_label TEXT NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(patient_id,position)
);
CREATE TABLE patient_context (
 patient_id INTEGER NOT NULL REFERENCES patients(id), position INTEGER NOT NULL, detail TEXT NOT NULL,
 PRIMARY KEY(patient_id,position)
);
CREATE TABLE patient_memories (
 patient_id INTEGER NOT NULL REFERENCES patients(id), kind TEXT NOT NULL CHECK(kind IN ('past_events','remembered_results')),
 position INTEGER NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(patient_id,kind,position)
);
CREATE TABLE case_behaviors (
 case_id INTEGER NOT NULL REFERENCES cases(id), position INTEGER NOT NULL, instruction TEXT NOT NULL,
 PRIMARY KEY(case_id,position)
);
CREATE TABLE case_sources (
 case_id INTEGER NOT NULL REFERENCES cases(id), field TEXT NOT NULL, value TEXT NOT NULL,
 PRIMARY KEY(case_id,field)
);
CREATE TABLE exams (id TEXT PRIMARY KEY);
CREATE TABLE exam_aliases (
 exam_id TEXT NOT NULL REFERENCES exams(id), alias TEXT NOT NULL,
 PRIMARY KEY(exam_id,alias)
);
CREATE TABLE actions (id TEXT PRIMARY KEY);
CREATE TABLE case_actions (
 case_id INTEGER NOT NULL REFERENCES cases(id), action_id TEXT NOT NULL REFERENCES actions(id),
 exam_id TEXT REFERENCES exams(id), label TEXT NOT NULL, title TEXT, result TEXT NOT NULL,
 source TEXT, note TEXT, finding TEXT, PRIMARY KEY(case_id,action_id)
);
CREATE TABLE indications (
 case_id INTEGER NOT NULL, exam_id TEXT NOT NULL REFERENCES exams(id), fact_key TEXT NOT NULL,
 position INTEGER NOT NULL, PRIMARY KEY(case_id,exam_id,fact_key),
 FOREIGN KEY(case_id,fact_key) REFERENCES case_symptoms(case_id,fact_key)
);
CREATE TABLE analytes (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT, unit TEXT NOT NULL,
 UNIQUE(name,unit)
);
CREATE TABLE lab_results (
 id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
 action_id TEXT REFERENCES actions(id), analyte_id INTEGER NOT NULL REFERENCES analytes(id),
 position INTEGER NOT NULL, value REAL NOT NULL, lower_bound REAL, upper_bound REAL,
 upper_exclusive INTEGER NOT NULL DEFAULT 0 CHECK(upper_exclusive IN (0,1))
);
