package lifecycle

import "testing"

func TestCatalogNeverTargetsProtectedTables(t *testing.T) {
	for _, policy := range Catalog() {
		if IsProtectedTable(policy.Table) {
			t.Fatalf(
				"lifecycle policy %s targets protected table %s",
				policy.Key,
				policy.Table,
			)
		}
	}
}

func TestCatalogKeysAreUnique(t *testing.T) {
	seen := map[string]bool{}
	for _, policy := range Catalog() {
		if seen[policy.Key] {
			t.Fatalf("duplicate lifecycle policy key: %s", policy.Key)
		}
		seen[policy.Key] = true
	}
}

func TestRetentionGuardrails(t *testing.T) {
	for _, policy := range Catalog() {
		if policy.MinDays < 1 {
			t.Fatalf("%s min retention must be >= 1 day", policy.Key)
		}
		if policy.DefaultDays < policy.MinDays || policy.DefaultDays > policy.MaxDays {
			t.Fatalf(
				"%s default retention %d outside [%d,%d]",
				policy.Key,
				policy.DefaultDays,
				policy.MinDays,
				policy.MaxDays,
			)
		}
	}
}

func TestCriticalEvidenceTablesProtected(t *testing.T) {
	expected := []string{
		"audit_logs",
		"security_events",
		"secops_findings",
		"secops_cases",
		"secops_case_events",
		"oidc_signing_keys",
		"step_up_transactions",
		"transaction_signing_keys",
		"identities",
		"devices",
		"passkeys",
	}

	for _, table := range expected {
		if !IsProtectedTable(table) {
			t.Fatalf("critical evidence table is not protected: %s", table)
		}
	}
}
