package keymanager

import (
	"context"
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"encoding/base64"
	"fmt"
	"io"
)

type LocalProvider struct {
	currentKeyID string
	keys         map[string]cipher.AEAD
}

func NewLocalProvider(
	keyID string,
	encodedMasterKey string,
) (*LocalProvider, error) {
	return NewLocalProviderWithKeyring(
		keyID,
		encodedMasterKey,
		nil,
	)
}

func NewLocalProviderWithKeyring(
	currentKeyID string,
	encodedCurrentKey string,
	keyring map[string]string,
) (*LocalProvider, error) {
	if currentKeyID == "" {
		currentKeyID = "local-v1"
	}

	keys := make(map[string]cipher.AEAD)

	add := func(keyID string, encoded string) error {
		if keyID == "" || encoded == "" {
			return nil
		}

		key, err := base64.StdEncoding.DecodeString(encoded)
		if err != nil {
			return fmt.Errorf("decode local master key %q: %w", keyID, err)
		}
		if len(key) != 32 {
			return fmt.Errorf(
				"local master key %q must decode to exactly 32 bytes",
				keyID,
			)
		}

		block, err := aes.NewCipher(key)
		if err != nil {
			return fmt.Errorf("create local master AES cipher %q: %w", keyID, err)
		}

		aead, err := cipher.NewGCM(block)
		if err != nil {
			return fmt.Errorf("create local master AES-GCM %q: %w", keyID, err)
		}

		keys[keyID] = aead
		return nil
	}

	if err := add(currentKeyID, encodedCurrentKey); err != nil {
		return nil, err
	}

	for keyID, encoded := range keyring {
		if _, exists := keys[keyID]; exists {
			continue
		}
		if err := add(keyID, encoded); err != nil {
			return nil, err
		}
	}

	if _, ok := keys[currentKeyID]; !ok {
		return nil, fmt.Errorf("current local master key %q is unavailable", currentKeyID)
	}

	return &LocalProvider{
		currentKeyID: currentKeyID,
		keys:         keys,
	}, nil
}

func (p *LocalProvider) Name() string {
	return "LOCAL"
}

func (p *LocalProvider) GenerateDataKey(ctx context.Context) (DataKey, error) {
	_ = ctx

	aead, ok := p.keys[p.currentKeyID]
	if !ok {
		return DataKey{}, fmt.Errorf("current local master key is unavailable")
	}

	plaintext := make([]byte, 32)
	if _, err := io.ReadFull(rand.Reader, plaintext); err != nil {
		return DataKey{}, fmt.Errorf("generate data key: %w", err)
	}

	nonce := make([]byte, aead.NonceSize())
	if _, err := io.ReadFull(rand.Reader, nonce); err != nil {
		return DataKey{}, fmt.Errorf("generate wrap nonce: %w", err)
	}

	wrappedCiphertext := aead.Seal(
		nil,
		nonce,
		plaintext,
		[]byte(p.currentKeyID),
	)

	wrapped := append(
		append([]byte(nil), nonce...),
		wrappedCiphertext...,
	)

	return DataKey{
		Plaintext: plaintext,
		Wrapped:   wrapped,
		KeyID:     p.currentKeyID,
		Provider:  p.Name(),
	}, nil
}

func (p *LocalProvider) DecryptDataKey(
	ctx context.Context,
	wrapped []byte,
	keyID string,
) ([]byte, error) {
	_ = ctx

	aead, ok := p.keys[keyID]
	if !ok {
		return nil, fmt.Errorf(
			"local master key %q is not present in LOCAL_MASTER_KEY_RING",
			keyID,
		)
	}

	nonceSize := aead.NonceSize()
	if len(wrapped) <= nonceSize {
		return nil, fmt.Errorf("wrapped data key is malformed")
	}

	plaintext, err := aead.Open(
		nil,
		wrapped[:nonceSize],
		wrapped[nonceSize:],
		[]byte(keyID),
	)
	if err != nil {
		return nil, fmt.Errorf("unwrap local data key %q: %w", keyID, err)
	}

	return plaintext, nil
}
