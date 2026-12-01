package keymanager

import (
	"context"
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
)

const envelopeVersion = 1

type Envelope struct {
	Version    int    `json:"version"`
	Provider   string `json:"provider"`
	KeyID      string `json:"key_id"`
	WrappedKey string `json:"wrapped_key"`
	Nonce      string `json:"nonce"`
	Ciphertext string `json:"ciphertext"`
	AADHash    string `json:"aad_sha256"`
}

type Cipher struct {
	provider Provider
}

func ParseEnvelope(encoded []byte) (Envelope, error) {
	var envelope Envelope
	if err := json.Unmarshal(encoded, &envelope); err != nil {
		return Envelope{}, fmt.Errorf("decode envelope: %w", err)
	}

	if envelope.Version != envelopeVersion {
		return Envelope{}, fmt.Errorf(
			"unsupported envelope version %d",
			envelope.Version,
		)
	}

	if envelope.Provider == "" || envelope.KeyID == "" {
		return Envelope{}, fmt.Errorf("envelope key metadata is incomplete")
	}

	return envelope, nil
}

func NewCipher(provider Provider) *Cipher {
	return &Cipher{provider: provider}
}

func (c *Cipher) Encrypt(
	ctx context.Context,
	plaintext []byte,
	aad []byte,
) ([]byte, error) {
	dataKey, err := c.provider.GenerateDataKey(ctx)
	if err != nil {
		return nil, err
	}
	defer zero(dataKey.Plaintext)

	block, err := aes.NewCipher(dataKey.Plaintext)
	if err != nil {
		return nil, fmt.Errorf("create data-key AES cipher: %w", err)
	}

	aead, err := cipher.NewGCM(block)
	if err != nil {
		return nil, fmt.Errorf("create data-key AES-GCM: %w", err)
	}

	nonce := make([]byte, aead.NonceSize())
	if _, err := io.ReadFull(rand.Reader, nonce); err != nil {
		return nil, fmt.Errorf("generate envelope nonce: %w", err)
	}

	ciphertext := aead.Seal(nil, nonce, plaintext, aad)
	aadHash := sha256.Sum256(aad)

	envelope := Envelope{
		Version:    envelopeVersion,
		Provider:   dataKey.Provider,
		KeyID:      dataKey.KeyID,
		WrappedKey: base64.RawURLEncoding.EncodeToString(dataKey.Wrapped),
		Nonce:      base64.RawURLEncoding.EncodeToString(nonce),
		Ciphertext: base64.RawURLEncoding.EncodeToString(ciphertext),
		AADHash:    base64.RawURLEncoding.EncodeToString(aadHash[:]),
	}

	output, err := json.Marshal(envelope)
	if err != nil {
		return nil, fmt.Errorf("encode envelope: %w", err)
	}

	return output, nil
}

func (c *Cipher) Decrypt(
	ctx context.Context,
	encoded []byte,
	aad []byte,
) ([]byte, error) {
	envelope, err := ParseEnvelope(encoded)
	if err != nil {
		return nil, err
	}

	if envelope.Provider != c.provider.Name() {
		return nil, fmt.Errorf(
			"envelope provider %q does not match configured provider %q",
			envelope.Provider,
			c.provider.Name(),
		)
	}

	aadHash := sha256.Sum256(aad)
	expectedAADHash := base64.RawURLEncoding.EncodeToString(aadHash[:])
	if envelope.AADHash != expectedAADHash {
		return nil, fmt.Errorf("envelope AAD mismatch")
	}

	wrapped, err := base64.RawURLEncoding.DecodeString(envelope.WrappedKey)
	if err != nil {
		return nil, fmt.Errorf("decode wrapped data key: %w", err)
	}

	dataKey, err := c.provider.DecryptDataKey(ctx, wrapped, envelope.KeyID)
	if err != nil {
		return nil, err
	}
	defer zero(dataKey)

	nonce, err := base64.RawURLEncoding.DecodeString(envelope.Nonce)
	if err != nil {
		return nil, fmt.Errorf("decode envelope nonce: %w", err)
	}

	ciphertext, err := base64.RawURLEncoding.DecodeString(envelope.Ciphertext)
	if err != nil {
		return nil, fmt.Errorf("decode envelope ciphertext: %w", err)
	}

	block, err := aes.NewCipher(dataKey)
	if err != nil {
		return nil, fmt.Errorf("create decrypt AES cipher: %w", err)
	}

	aead, err := cipher.NewGCM(block)
	if err != nil {
		return nil, fmt.Errorf("create decrypt AES-GCM: %w", err)
	}

	if len(nonce) != aead.NonceSize() {
		return nil, fmt.Errorf("invalid envelope nonce size")
	}

	plaintext, err := aead.Open(nil, nonce, ciphertext, aad)
	if err != nil {
		return nil, fmt.Errorf("decrypt envelope: %w", err)
	}

	return plaintext, nil
}

func (c *Cipher) Reencrypt(
	ctx context.Context,
	encoded []byte,
	aad []byte,
	target Provider,
) ([]byte, error) {
	plaintext, err := c.Decrypt(ctx, encoded, aad)
	if err != nil {
		return nil, err
	}
	defer zero(plaintext)

	return NewCipher(target).Encrypt(ctx, plaintext, aad)
}

func zero(value []byte) {
	for i := range value {
		value[i] = 0
	}
}
