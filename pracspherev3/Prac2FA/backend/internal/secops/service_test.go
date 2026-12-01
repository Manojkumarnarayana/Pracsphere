package secops

import (
	"testing"
	"time"
)

func TestNormalizeIndicator(t *testing.T) {
	tests := []struct {
		kind  string
		value string
		want  string
	}{
		{IndicatorIP, "2001:0db8:0:0:0:0:0:1", "2001:db8::1"},
		{IndicatorCIDR, "10.20.1.7/24", "10.20.1.0/24"},
		{IndicatorEmail, "User@Example.COM", "user@example.com"},
	}

	for _, test := range tests {
		got, _, err := normalizeIndicator(test.kind, test.value)
		if err != nil {
			t.Fatalf("%s normalize failed: %v", test.kind, err)
		}
		if got != test.want {
			t.Fatalf("%s normalize = %q, want %q", test.kind, got, test.want)
		}
	}
}

func TestNormalizeIndicatorRejectsInvalid(t *testing.T) {
	if _, _, err := normalizeIndicator(IndicatorIP, "not-an-ip"); err == nil {
		t.Fatal("expected invalid IP to fail")
	}
	if _, _, err := normalizeIndicator(IndicatorIdentityID, "nope"); err == nil {
		t.Fatal("expected invalid UUID to fail")
	}
}

func TestSeverityOrdering(t *testing.T) {
	if got := strongestSeverity(SeverityWarning, SeverityCritical, SeverityHigh); got != SeverityCritical {
		t.Fatalf("strongest severity = %s", got)
	}
}

func TestExportCursorRoundTrip(t *testing.T) {
	original := exportCursor{
		Time:   time.Date(2026, 9, 5, 4, 30, 0, 123, time.UTC),
		Source: "SECURITY_EVENT",
		ID:     "11111111-1111-1111-1111-111111111111",
	}

	encoded, err := encodeExportCursor(original)
	if err != nil {
		t.Fatal(err)
	}
	decoded, err := decodeExportCursor(encoded)
	if err != nil {
		t.Fatal(err)
	}
	if !decoded.Time.Equal(original.Time) ||
		decoded.Source != original.Source ||
		decoded.ID != original.ID {
		t.Fatalf("cursor roundtrip mismatch: %#v", decoded)
	}
}

func TestKnownDetector(t *testing.T) {
	if !knownDetector(DetectorCredentialStuffing) {
		t.Fatal("credential stuffing detector should be known")
	}
	if knownDetector("UNKNOWN") {
		t.Fatal("unknown detector must not be accepted")
	}
}
