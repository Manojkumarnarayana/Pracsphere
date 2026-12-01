package securestore

import (
	"bytes"
	"encoding/base64"
	"testing"
)

func TestAESGCMRoundTrip(t *testing.T) {
	key := bytes.Repeat([]byte{0x42}, 32)

	protector, err := NewAESGCM(
		base64.StdEncoding.EncodeToString(key),
	)
	if err != nil {
		t.Fatalf("NewAESGCM() error = %v", err)
	}

	plaintext := []byte("JBSWY3DPEHPK3PXP")
	aad := []byte("totp:factor-id")

	ciphertext, nonce, err := protector.Encrypt(plaintext, aad)
	if err != nil {
		t.Fatalf("Encrypt() error = %v", err)
	}

	if bytes.Equal(ciphertext, plaintext) {
		t.Fatal("ciphertext must not equal plaintext")
	}

	decrypted, err := protector.Decrypt(
		ciphertext,
		nonce,
		aad,
	)
	if err != nil {
		t.Fatalf("Decrypt() error = %v", err)
	}

	if !bytes.Equal(decrypted, plaintext) {
		t.Fatalf(
			"Decrypt() = %q, want %q",
			decrypted,
			plaintext,
		)
	}
}

func TestAESGCMRejectsWrongAAD(t *testing.T) {
	key := bytes.Repeat([]byte{0x24}, 32)

	protector, err := NewAESGCM(
		base64.StdEncoding.EncodeToString(key),
	)
	if err != nil {
		t.Fatalf("NewAESGCM() error = %v", err)
	}

	ciphertext, nonce, err := protector.Encrypt(
		[]byte("secret"),
		[]byte("totp:one"),
	)
	if err != nil {
		t.Fatalf("Encrypt() error = %v", err)
	}

	if _, err := protector.Decrypt(
		ciphertext,
		nonce,
		[]byte("totp:two"),
	); err == nil {
		t.Fatal("expected decryption failure for incorrect AAD")
	}
}
