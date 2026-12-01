package keymanager

import "context"

type DataKey struct {
	Plaintext []byte
	Wrapped   []byte
	KeyID     string
	Provider  string
}

type Provider interface {
	Name() string
	GenerateDataKey(ctx context.Context) (DataKey, error)
	DecryptDataKey(ctx context.Context, wrapped []byte, keyID string) ([]byte, error)
}
