package ratelimit

import "testing"

func TestSanitize(t *testing.T) {
	if got := sanitize(" api:key "); got != "api_key" {
		t.Fatalf("sanitize() = %q, want api_key", got)
	}

	if got := sanitize(""); got != "_" {
		t.Fatalf("sanitize(empty) = %q, want _", got)
	}
}
