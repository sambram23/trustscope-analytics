CREATE TABLE IF NOT EXISTS cases (
 case_id INTEGER PRIMARY KEY,
 reported_at TIMESTAMP NOT NULL,
 report_day DATE NOT NULL,
 policy TEXT NOT NULL CHECK (policy IN ('Spam & scams','Harassment','Hate & discrimination','Privacy','Child safety','Misleading information')),
 language TEXT NOT NULL,
 content_type TEXT NOT NULL,
 report_source TEXT NOT NULL,
 priority TEXT NOT NULL CHECK (priority IN ('Critical','High','Standard')),
 sla_hours INTEGER NOT NULL CHECK (sla_hours > 0),
 age_hours REAL NOT NULL CHECK (age_hours >= 0)
);
CREATE TABLE IF NOT EXISTS reviews (
 case_id INTEGER PRIMARY KEY REFERENCES cases(case_id),
 reviewed_at TIMESTAMP NOT NULL,
 queue_hours REAL NOT NULL CHECK (queue_hours >= 0),
 decision TEXT NOT NULL CHECK (decision IN ('Remove','Restrict','No action')),
 reviewer_team TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audits (
 case_id INTEGER PRIMARY KEY REFERENCES reviews(case_id),
 audit_decision TEXT NOT NULL CHECK (audit_decision IN ('Remove','Restrict','No action')),
 audit_day DATE NOT NULL
);
CREATE TABLE IF NOT EXISTS appeals (
 case_id INTEGER PRIMARY KEY REFERENCES reviews(case_id),
 filed_at TIMESTAMP NOT NULL,
 resolved_at TIMESTAMP,
 outcome TEXT NOT NULL CHECK (outcome IN ('Upheld','Reversed','Pending'))
);
CREATE INDEX IF NOT EXISTS cases_day_idx ON cases(report_day);
CREATE INDEX IF NOT EXISTS cases_policy_language_idx ON cases(policy,language);
CREATE INDEX IF NOT EXISTS reviews_team_idx ON reviews(reviewer_team);
