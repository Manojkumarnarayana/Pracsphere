package mobileauth

import "testing"

func TestNormalizeBeginInput(t *testing.T) {
	input, err := NormalizeBeginInput(
		BeginInput{
			APIBase:    "http://192.168.1.50:8082/",
			DeviceName: " Pixel ",
		},
		"development",
	)
	if err != nil {
		t.Fatalf("NormalizeBeginInput() error = %v", err)
	}

	if input.APIBase != "http://192.168.1.50:8082" {
		t.Fatalf("APIBase = %q", input.APIBase)
	}

	if input.DeviceName != "Pixel" {
		t.Fatalf("DeviceName = %q", input.DeviceName)
	}
}

func TestProductionRequiresHTTPS(t *testing.T) {
	_, err := NormalizeBeginInput(
		BeginInput{
			APIBase: "http://api.example.com",
		},
		"production",
	)
	if err == nil {
		t.Fatal("expected production HTTP api_base to be rejected")
	}
}

func TestSecretHelpers(t *testing.T) {
	first, err := generateSecret("p2fa_dev_")
	if err != nil {
		t.Fatal(err)
	}

	second, err := generateSecret("p2fa_dev_")
	if err != nil {
		t.Fatal(err)
	}

	if first == second {
		t.Fatal("generated secrets must be unique")
	}

	if len(hashBytes(first)) != 32 {
		t.Fatal("token hash must be SHA-256")
	}

	if tokenPrefix(first) == first {
		t.Fatal("long device token prefix should not contain full token")
	}
}
