package sso

import "testing"

func TestNormalizePolicy(t *testing.T) {
	enabled := true
	sameUA := false
	item, err := NormalizePolicy(PolicyInput{
		Enabled:                &enabled,
		IdleTimeoutSeconds:     1200,
		AbsoluteTimeoutSeconds: 7200,
		MaxAuthAgeSeconds:      1800,
		RequireSameUserAgent:   &sameUA,
		RememberAfterMethods:   []string{"passkey", "push", "PASSKEY"},
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(item.RememberAfterMethods) != 2 || item.RememberAfterMethods[0] != "PASSKEY" {
		t.Fatalf("unexpected methods: %#v", item.RememberAfterMethods)
	}
}

func TestPolicyRejectsAbsoluteLessThanIdle(t *testing.T) {
	_, err := NormalizePolicy(PolicyInput{
		IdleTimeoutSeconds:     1800,
		AbsoluteTimeoutSeconds: 900,
		MaxAuthAgeSeconds:      600,
	})
	if err == nil {
		t.Fatal("expected invalid timeout relationship")
	}
}

func TestRecoveryNotRememberedByDefault(t *testing.T) {
	p := DefaultPolicy()
	if MethodRemembered(p, "RECOVERY") {
		t.Fatal("recovery should not create a remembered browser session by default")
	}
	if !MethodRemembered(p, "PASSKEY") {
		t.Fatal("passkey should be remembered by default")
	}
}
