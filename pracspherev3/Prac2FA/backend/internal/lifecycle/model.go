package lifecycle

import "time"

type Policy struct {
	Key             string
	Table           string
	DefaultDays     int
	MinDays         int
	MaxDays         int
	RequiredColumns []string
	Predicate       string
	OrderExpression string
}

type PolicySetting struct {
	Enabled       bool
	RetentionDays int
}

type Run struct {
	ID           string
	Mode         Mode
	Forced       bool
	DeleteBudget int
	RuntimeID    string
	StartedAt    time.Time
}

type ItemResult struct {
	ResourceKey   string
	TableName     string
	RetentionDays int
	Status        string
	CandidateRows int64
	DeletedRows   int64
	CutoffAt      time.Time
	Message       string
}

type Summary struct {
	PoliciesConsidered int
	CandidateRows      int64
	DeletedRows        int64
}
