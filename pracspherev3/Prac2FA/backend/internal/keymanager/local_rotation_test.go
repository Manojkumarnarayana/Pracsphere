package keymanager

import (
	"bytes"
	"context"
	"encoding/base64"
	"testing"
)

func TestLocalProviderKeyringDecryptsPreviousKey(t *testing.T) {
	oldKey := base64.StdEncoding.EncodeToString(bytes.Repeat([]byte{0x31}, 32))
	newKey := base64.StdEncoding.EncodeToString(bytes.Repeat([]byte{0x32}, 32))

	oldProvider, err := NewLocalProvider("local-old", oldKey)
	if err != nil {
		t.Fatal(err)
	}

	oldCipher := NewCipher(oldProvider)
	envelope, err := oldCipher.Encrypt(
		context.Background(),
		[]byte("rotate-me"),
		[]byte("resource:1"),
	)
	if err != nil {
		t.Fatal(err)
	}

	currentProvider, err := NewLocalProviderWithKeyring(
		"local-new",
		newKey,
		map[string]string{
			"local-old": oldKey,
		},
	)
	if err != nil {
		t.Fatal(err)
	}

	plaintext, err := NewCipher(currentProvider).Decrypt(
		context.Background(),
		envelope,
		[]byte("resource:1"),
	)
	if err != nil {
		t.Fatalf("decrypt previous key envelope: %v", err)
	}

	if string(plaintext) != "rotate-me" {
		t.Fatalf("plaintext = %q", plaintext)
	}
}
