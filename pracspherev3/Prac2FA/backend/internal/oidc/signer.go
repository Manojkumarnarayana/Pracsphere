package oidc

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"strings"
	"sync"
	"time"

	"github.com/pracsphere/prac2fa/internal/secretvault"
)

type Signer struct {
	repo   *Repository
	vault  *secretvault.Protector
	issuer string
	mu     sync.Mutex
}

func NewSigner(
	repo *Repository,
	vault *secretvault.Protector,
	issuer string,
) *Signer {
	return &Signer{
		repo:   repo,
		vault:  vault,
		issuer: strings.TrimRight(issuer, "/"),
	}
}

func (s *Signer) EnsureActiveKey(ctx context.Context) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	if _, err := s.repo.GetActiveSigningKey(ctx); err == nil {
		return nil
	} else if err != ErrSigningKeyUnavailable {
		return err
	}

	key, err := s.generateKey(ctx)
	if err != nil {
		return err
	}

	_, err = s.repo.CreateSigningKey(
		ctx,
		key.KID,
		key.PublicKey,
		key.PrivateKeyCiphertext,
		key.PrivateKeyNonce,
		key.PrivateKeyEnvelope,
		key.PrivateKeyEnvelopeProvider,
		key.PrivateKeyEnvelopeKeyID,
	)
	if err == nil {
		return nil
	}

	// Multiple API instances may start at the same time after the migration.
	// If another instance won the unique ACTIVE-key race, accept that key
	// rather than failing healthy replicas during deployment.
	if _, existingErr := s.repo.GetActiveSigningKey(ctx); existingErr == nil {
		return nil
	}

	return err
}

func (s *Signer) Rotate(ctx context.Context) (SigningKey, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	key, err := s.generateKey(ctx)
	if err != nil {
		return SigningKey{}, err
	}

	if err := s.repo.RotateSigningKey(ctx, key); err != nil {
		return SigningKey{}, err
	}
	return s.repo.GetActiveSigningKey(ctx)
}

func (s *Signer) generateKey(ctx context.Context) (SigningKey, error) {
	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		return SigningKey{}, fmt.Errorf("generate oidc signing key: %w", err)
	}

	kidBytes := make([]byte, 12)
	if _, err := rand.Read(kidBytes); err != nil {
		return SigningKey{}, fmt.Errorf("generate oidc kid: %w", err)
	}
	kid := "p2fa-" + base64.RawURLEncoding.EncodeToString(kidBytes)

	protected, err := s.vault.Protect(
		ctx,
		privateKey,
		signingKeyAAD(kid),
	)
	if err != nil {
		return SigningKey{}, fmt.Errorf("protect oidc signing key: %w", err)
	}

	return SigningKey{
		KID:                        kid,
		Algorithm:                  "EdDSA",
		PublicKey:                  publicKey,
		PrivateKeyCiphertext:       protected.LegacyCiphertext,
		PrivateKeyNonce:            protected.LegacyNonce,
		PrivateKeyEnvelope:         protected.Envelope,
		PrivateKeyEnvelopeProvider: protected.EnvelopeProvider,
		PrivateKeyEnvelopeKeyID:    protected.EnvelopeKeyID,
		Status:                     "ACTIVE",
		NotBefore:                  time.Now().UTC(),
	}, nil
}

func (s *Signer) JWKS(ctx context.Context) (JWKS, error) {
	keys, err := s.repo.ListPublishedSigningKeys(ctx)
	if err != nil {
		return JWKS{}, err
	}

	result := JWKS{Keys: make([]JWK, 0, len(keys))}
	for _, key := range keys {
		if len(key.PublicKey) != ed25519.PublicKeySize {
			continue
		}

		result.Keys = append(result.Keys, JWK{
			Kty: "OKP",
			Crv: "Ed25519",
			Use: "sig",
			Alg: "EdDSA",
			Kid: key.KID,
			X:   base64.RawURLEncoding.EncodeToString(key.PublicKey),
		})
	}
	return result, nil
}

func (s *Signer) SignIDToken(
	ctx context.Context,
	claims map[string]any,
) (string, error) {
	key, err := s.repo.GetActiveSigningKey(ctx)
	if err != nil {
		return "", err
	}

	privateBytes, err := s.vault.Decrypt(
		ctx,
		key.PrivateKeyCiphertext,
		key.PrivateKeyNonce,
		key.PrivateKeyEnvelope,
		signingKeyAAD(key.KID),
	)
	if err != nil {
		return "", fmt.Errorf("decrypt oidc signing key: %w", err)
	}
	defer zeroBytes(privateBytes)

	if len(privateBytes) != ed25519.PrivateKeySize {
		return "", fmt.Errorf("invalid oidc signing private-key size")
	}

	header := map[string]any{
		"alg": "EdDSA",
		"kid": key.KID,
		"typ": "JWT",
	}

	headerJSON, err := json.Marshal(header)
	if err != nil {
		return "", err
	}
	claimsJSON, err := json.Marshal(claims)
	if err != nil {
		return "", err
	}

	unsigned := base64.RawURLEncoding.EncodeToString(headerJSON) +
		"." +
		base64.RawURLEncoding.EncodeToString(claimsJSON)

	signature := ed25519.Sign(
		ed25519.PrivateKey(privateBytes),
		[]byte(unsigned),
	)

	return unsigned + "." +
		base64.RawURLEncoding.EncodeToString(signature), nil
}

func signingKeyAAD(kid string) []byte {
	return []byte("prac2fa:oidc-signing-key:v1:" + kid)
}

func zeroBytes(value []byte) {
	for i := range value {
		value[i] = 0
	}
}

func (s *Signer) VerifyIDTokenHint(
	ctx context.Context,
	token string,
) (map[string]any, error) {
	parts := strings.Split(strings.TrimSpace(token), ".")
	if len(parts) != 3 {
		return nil, fmt.Errorf("invalid id_token_hint")
	}

	headerBytes, err := base64.RawURLEncoding.DecodeString(parts[0])
	if err != nil {
		return nil, fmt.Errorf("decode id_token_hint header: %w", err)
	}
	payloadBytes, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return nil, fmt.Errorf("decode id_token_hint payload: %w", err)
	}
	signature, err := base64.RawURLEncoding.DecodeString(parts[2])
	if err != nil {
		return nil, fmt.Errorf("decode id_token_hint signature: %w", err)
	}

	var header struct {
		Alg string `json:"alg"`
		Kid string `json:"kid"`
	}
	if err := json.Unmarshal(headerBytes, &header); err != nil {
		return nil, fmt.Errorf("parse id_token_hint header: %w", err)
	}
	if header.Alg != "EdDSA" || strings.TrimSpace(header.Kid) == "" {
		return nil, fmt.Errorf("unsupported id_token_hint signing key")
	}

	keys, err := s.repo.ListPublishedSigningKeys(ctx)
	if err != nil {
		return nil, err
	}
	var publicKey ed25519.PublicKey
	for _, key := range keys {
		if key.KID == header.Kid && len(key.PublicKey) == ed25519.PublicKeySize {
			publicKey = ed25519.PublicKey(key.PublicKey)
			break
		}
	}
	if len(publicKey) != ed25519.PublicKeySize {
		return nil, fmt.Errorf("id_token_hint signing key is not published")
	}

	unsigned := parts[0] + "." + parts[1]
	if !ed25519.Verify(publicKey, []byte(unsigned), signature) {
		return nil, fmt.Errorf("invalid id_token_hint signature")
	}

	var claims map[string]any
	if err := json.Unmarshal(payloadBytes, &claims); err != nil {
		return nil, fmt.Errorf("parse id_token_hint claims: %w", err)
	}
	issuer, _ := claims["iss"].(string)
	if issuer != s.issuer {
		return nil, fmt.Errorf("id_token_hint issuer mismatch")
	}
	return claims, nil
}
