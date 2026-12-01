package push

import "testing"

func TestNormalizeDecision(t *testing.T) {
	decision, err := NormalizeDecision(" approve ")
	if err != nil {
		t.Fatalf("NormalizeDecision() error = %v", err)
	}
	if decision != DecisionApprove {
		t.Fatalf("decision = %q", decision)
	}

	if _, err := NormalizeDecision("MAYBE"); err == nil {
		t.Fatal("expected invalid decision error")
	}
}

func TestNormalizeNumberMatch(t *testing.T) {
	value, err := NormalizeNumberMatch(" 123 ")
	if err != nil {
		t.Fatalf("NormalizeNumberMatch() error = %v", err)
	}
	if value != "123" {
		t.Fatalf("number match = %q", value)
	}

	for _, invalid := range []string{"12", "1234", "12A"} {
		if _, err := NormalizeNumberMatch(invalid); err == nil {
			t.Fatalf("expected %q to be rejected", invalid)
		}
	}
}

func TestResponseSigningPayload(t *testing.T) {
	got := ResponseSigningPayload(
		"request",
		"challenge",
		"device",
		"nonce",
		"321",
		DecisionApprove,
	)
	want := "prac2fa-push-response:v1:request:challenge:device:nonce:321:APPROVE"
	if got != want {
		t.Fatalf("payload = %q, want %q", got, want)
	}
}
