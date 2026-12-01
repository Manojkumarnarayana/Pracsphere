package securityevent

import "testing"

func TestNormalizeSeverity(t *testing.T) {
	if got := normalizeSeverity(" high "); got != "HIGH" {
		t.Fatalf("normalizeSeverity() = %q", got)
	}

	if got := normalizeSeverity("unknown"); got != "INFO" {
		t.Fatalf("unknown severity should fail safe to INFO, got %q", got)
	}
}
