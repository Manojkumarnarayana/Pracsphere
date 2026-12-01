package webhook

import (
	"strings"
	"testing"
)

func TestGenerateSecret(t *testing.T) {
	one, err := GenerateSecret()
	if err != nil {
		t.Fatalf("GenerateSecret() error = %v", err)
	}
	two, err := GenerateSecret()
	if err != nil {
		t.Fatalf("GenerateSecret() second error = %v", err)
	}
	if one == two {
		t.Fatal("webhook secrets must be unique")
	}
	if !strings.HasPrefix(one, "whsec_") {
		t.Fatalf("secret = %q, expected whsec_ prefix", one)
	}
	if len(one) < 45 {
		t.Fatalf("secret length = %d, expected high entropy", len(one))
	}
}

func TestNormalizeEventTypes(t *testing.T) {
	got, err := NormalizeEventTypes([]string{
		" challenge.approved ",
		"security.alert",
		"challenge.approved",
	})
	if err != nil {
		t.Fatalf("NormalizeEventTypes() error = %v", err)
	}
	if len(got) != 2 || got[0] != "challenge.approved" || got[1] != "security.alert" {
		t.Fatalf("NormalizeEventTypes() = %#v", got)
	}

	wildcard, err := NormalizeEventTypes([]string{"*", "factor.changed"})
	if err != nil {
		t.Fatalf("wildcard error = %v", err)
	}
	if len(wildcard) != 1 || wildcard[0] != "*" {
		t.Fatalf("wildcard normalized = %#v", wildcard)
	}

	if _, err := NormalizeEventTypes([]string{"made.up"}); err == nil {
		t.Fatal("expected unsupported event type error")
	}
}

func TestSignAndVerify(t *testing.T) {
	secret := "whsec_test_secret"
	body := []byte(`{"hello":"world"}`)
	header := Sign(secret, 1700000000, "delivery-1", body)
	if !VerifySignature(secret, header, "delivery-1", body) {
		t.Fatal("valid webhook signature did not verify")
	}
	if VerifySignature(secret, header, "delivery-2", body) {
		t.Fatal("signature must bind delivery id")
	}
	if VerifySignature(secret, header, "delivery-1", []byte(`{"hello":"tampered"}`)) {
		t.Fatal("signature must bind body")
	}
}

func TestValidateURL(t *testing.T) {
	if err := validateURL("http://127.0.0.1:18083/events", "development"); err != nil {
		t.Fatalf("development localhost should be allowed: %v", err)
	}
	if err := validateURL("ftp://example.com/a", "development"); err == nil {
		t.Fatal("ftp must be rejected")
	}
	if err := validateURL("http://example.com/a", "production"); err == nil {
		t.Fatal("production HTTP must be rejected")
	}
}

func TestBackoffSchedule(t *testing.T) {
	if got := backoffForAttempt(1).Seconds(); got != 5 {
		t.Fatalf("attempt 1 backoff = %.0f", got)
	}
	if got := backoffForAttempt(2).Seconds(); got != 30 {
		t.Fatalf("attempt 2 backoff = %.0f", got)
	}
}
