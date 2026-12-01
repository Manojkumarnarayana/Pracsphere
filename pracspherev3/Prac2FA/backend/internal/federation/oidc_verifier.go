package federation

import (
	"context"
	"crypto"
	"crypto/ecdsa"
	"crypto/ed25519"
	"crypto/elliptic"
	"crypto/rsa"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

type oidcTokenResponse struct {
	IDToken     string `json:"id_token"`
	AccessToken string `json:"access_token"`
	TokenType   string `json:"token_type"`
	ExpiresIn   int    `json:"expires_in"`
	Error       string `json:"error"`
	Description string `json:"error_description"`
}

type jwtHeader struct {
	Alg string `json:"alg"`
	Kid string `json:"kid"`
	Typ string `json:"typ"`
}

type oidcClaims struct {
	Iss           string         `json:"iss"`
	Sub           string         `json:"sub"`
	Aud           any            `json:"aud"`
	Azp           string         `json:"azp,omitempty"`
	Exp           int64          `json:"exp"`
	Iat           int64          `json:"iat"`
	Nbf           int64          `json:"nbf,omitempty"`
	Nonce         string         `json:"nonce"`
	Email         string         `json:"email,omitempty"`
	EmailVerified bool           `json:"email_verified,omitempty"`
	Raw           map[string]any `json:"-"`
}

type jwkSet struct {
	Keys []json.RawMessage `json:"keys"`
}

func validateRemoteURL(raw string, environment string) error {
	parsed, err := url.Parse(strings.TrimSpace(raw))
	if err != nil || parsed.Scheme == "" || parsed.Hostname() == "" {
		return fmt.Errorf("remote URL must be absolute")
	}
	if parsed.User != nil {
		return fmt.Errorf("remote URL must not contain userinfo")
	}
	production := strings.EqualFold(environment, "production")
	if production && parsed.Scheme != "https" {
		return fmt.Errorf("remote federation URL must use https in production")
	}
	if parsed.Scheme != "https" && parsed.Scheme != "http" {
		return fmt.Errorf("remote federation URL must use http or https")
	}
	if !production {
		return nil
	}

	ips, err := net.LookupIP(parsed.Hostname())
	if err != nil {
		return fmt.Errorf("resolve federation host: %w", err)
	}
	for _, ip := range ips {
		if ip.IsLoopback() ||
			ip.IsPrivate() ||
			ip.IsLinkLocalUnicast() ||
			ip.IsLinkLocalMulticast() ||
			ip.IsUnspecified() ||
			ip.IsMulticast() {
			return fmt.Errorf("remote federation URL resolves to a non-public address")
		}
	}
	return nil
}

func federationHTTPClient() *http.Client {
	return &http.Client{
		Timeout: 10 * time.Second,
		CheckRedirect: func(_ *http.Request, _ []*http.Request) error {
			return http.ErrUseLastResponse
		},
	}
}

func exchangeOIDCCode(
	ctx context.Context,
	provider Provider,
	clientSecret string,
	code string,
	redirectURI string,
	verifier string,
	environment string,
) (oidcTokenResponse, error) {
	if err := validateRemoteURL(provider.OIDCTokenEndpoint, environment); err != nil {
		return oidcTokenResponse{}, err
	}

	form := url.Values{
		"grant_type":    {"authorization_code"},
		"code":          {code},
		"redirect_uri":  {redirectURI},
		"client_id":     {provider.OIDCClientID},
		"code_verifier": {verifier},
	}
	req, err := http.NewRequestWithContext(
		ctx,
		http.MethodPost,
		provider.OIDCTokenEndpoint,
		strings.NewReader(form.Encode()),
	)
	if err != nil {
		return oidcTokenResponse{}, err
	}
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	switch provider.OIDCClientAuthMethod {
	case ClientAuthBasic:
		req.SetBasicAuth(provider.OIDCClientID, clientSecret)
	case ClientAuthPost:
		form.Set("client_secret", clientSecret)
		req.Body = io.NopCloser(strings.NewReader(form.Encode()))
		req.ContentLength = int64(len(form.Encode()))
	case ClientAuthNone:
	default:
		return oidcTokenResponse{}, fmt.Errorf("unsupported OIDC client authentication method")
	}

	resp, err := federationHTTPClient().Do(req)
	if err != nil {
		return oidcTokenResponse{}, fmt.Errorf("OIDC token exchange: %w", err)
	}
	defer resp.Body.Close()
	body, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if err != nil {
		return oidcTokenResponse{}, err
	}
	var token oidcTokenResponse
	if err := json.Unmarshal(body, &token); err != nil {
		return oidcTokenResponse{}, fmt.Errorf("decode OIDC token response: %w", err)
	}
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		if token.Error == "" {
			token.Error = "token_endpoint_error"
		}
		return oidcTokenResponse{}, fmt.Errorf("%s: %s", token.Error, token.Description)
	}
	if strings.TrimSpace(token.IDToken) == "" {
		return oidcTokenResponse{}, fmt.Errorf("OIDC token response did not contain id_token")
	}
	return token, nil
}

func verifyOIDCIDToken(
	ctx context.Context,
	provider Provider,
	rawToken string,
	expectedNonce string,
	environment string,
) (oidcClaims, error) {
	parts := strings.Split(rawToken, ".")
	if len(parts) != 3 {
		return oidcClaims{}, fmt.Errorf("id_token is not a compact JWT")
	}
	headerBytes, err := base64.RawURLEncoding.DecodeString(parts[0])
	if err != nil {
		return oidcClaims{}, err
	}
	payloadBytes, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return oidcClaims{}, err
	}
	signature, err := base64.RawURLEncoding.DecodeString(parts[2])
	if err != nil {
		return oidcClaims{}, err
	}

	var header jwtHeader
	if err := json.Unmarshal(headerBytes, &header); err != nil {
		return oidcClaims{}, err
	}
	switch header.Alg {
	case "RS256", "ES256", "EdDSA":
	default:
		return oidcClaims{}, fmt.Errorf("OIDC id_token algorithm %q is not allowed", header.Alg)
	}

	key, err := fetchJWK(ctx, provider.OIDCJWKSURI, header.Kid, header.Alg, environment)
	if err != nil {
		return oidcClaims{}, err
	}

	signingInput := []byte(parts[0] + "." + parts[1])
	digest := sha256.Sum256(signingInput)
	switch header.Alg {
	case "RS256":
		rsaKey, ok := key.(*rsa.PublicKey)
		if !ok {
			return oidcClaims{}, fmt.Errorf("JWKS key type does not match RS256")
		}
		if err := rsa.VerifyPKCS1v15(rsaKey, crypto.SHA256, digest[:], signature); err != nil {
			return oidcClaims{}, fmt.Errorf("OIDC signature verification failed")
		}
	case "ES256":
		ecKey, ok := key.(*ecdsa.PublicKey)
		if !ok || len(signature) != 64 {
			return oidcClaims{}, fmt.Errorf("JWKS key type does not match ES256")
		}
		r := new(big.Int).SetBytes(signature[:32])
		s := new(big.Int).SetBytes(signature[32:])
		if !ecdsa.Verify(ecKey, digest[:], r, s) {
			return oidcClaims{}, fmt.Errorf("OIDC signature verification failed")
		}
	case "EdDSA":
		edKey, ok := key.(ed25519.PublicKey)
		if !ok || !ed25519.Verify(edKey, signingInput, signature) {
			return oidcClaims{}, fmt.Errorf("OIDC signature verification failed")
		}
	}

	var raw map[string]any
	if err := json.Unmarshal(payloadBytes, &raw); err != nil {
		return oidcClaims{}, err
	}
	var claims oidcClaims
	if err := json.Unmarshal(payloadBytes, &claims); err != nil {
		return oidcClaims{}, err
	}
	claims.Raw = raw

	now := time.Now().UTC().Unix()
	if claims.Iss != provider.OIDCIssuer {
		return oidcClaims{}, fmt.Errorf("OIDC issuer mismatch")
	}
	if claims.Sub == "" {
		return oidcClaims{}, fmt.Errorf("OIDC subject is missing")
	}
	audiences := stringSliceClaim(claims.Aud)
	if !containsString(audiences, provider.OIDCClientID) {
		return oidcClaims{}, fmt.Errorf("OIDC audience mismatch")
	}
	if len(audiences) > 1 && claims.Azp != provider.OIDCClientID {
		return oidcClaims{}, fmt.Errorf("OIDC azp mismatch")
	}
	if claims.Exp == 0 || claims.Exp < now-30 {
		return oidcClaims{}, fmt.Errorf("OIDC id_token is expired")
	}
	if claims.Iat == 0 || claims.Iat > now+120 {
		return oidcClaims{}, fmt.Errorf("OIDC iat is invalid")
	}
	if claims.Nbf != 0 && claims.Nbf > now+30 {
		return oidcClaims{}, fmt.Errorf("OIDC id_token is not active yet")
	}
	if claims.Nonce != expectedNonce {
		return oidcClaims{}, fmt.Errorf("OIDC nonce mismatch")
	}
	return claims, nil
}

func fetchJWK(
	ctx context.Context,
	jwksURI string,
	kid string,
	alg string,
	environment string,
) (any, error) {
	if err := validateRemoteURL(jwksURI, environment); err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, jwksURI, nil)
	if err != nil {
		return nil, err
	}
	resp, err := federationHTTPClient().Do(req)
	if err != nil {
		return nil, fmt.Errorf("fetch JWKS: %w", err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("JWKS endpoint returned HTTP %d", resp.StatusCode)
	}
	body, err := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if err != nil {
		return nil, err
	}
	var set jwkSet
	if err := json.Unmarshal(body, &set); err != nil {
		return nil, fmt.Errorf("decode JWKS: %w", err)
	}

	for _, raw := range set.Keys {
		var meta struct {
			Kid string `json:"kid"`
			Alg string `json:"alg"`
			Kty string `json:"kty"`
			Use string `json:"use"`
		}
		if json.Unmarshal(raw, &meta) != nil {
			continue
		}
		if kid != "" && meta.Kid != kid {
			continue
		}
		if meta.Alg != "" && meta.Alg != alg {
			continue
		}
		if meta.Use != "" && meta.Use != "sig" {
			continue
		}
		key, err := parseJWK(raw, alg)
		if err == nil {
			return key, nil
		}
	}
	return nil, fmt.Errorf("matching OIDC signing key was not found")
}

func parseJWK(raw []byte, alg string) (any, error) {
	var common struct {
		Kty string `json:"kty"`
	}
	if err := json.Unmarshal(raw, &common); err != nil {
		return nil, err
	}
	switch common.Kty {
	case "RSA":
		var key struct {
			N string `json:"n"`
			E string `json:"e"`
		}
		if err := json.Unmarshal(raw, &key); err != nil {
			return nil, err
		}
		nBytes, err := base64.RawURLEncoding.DecodeString(key.N)
		if err != nil {
			return nil, err
		}
		eBytes, err := base64.RawURLEncoding.DecodeString(key.E)
		if err != nil {
			return nil, err
		}
		e := 0
		for _, b := range eBytes {
			e = e<<8 + int(b)
		}
		if e == 0 {
			return nil, fmt.Errorf("invalid RSA exponent")
		}
		return &rsa.PublicKey{N: new(big.Int).SetBytes(nBytes), E: e}, nil
	case "EC":
		if alg != "ES256" {
			return nil, fmt.Errorf("unsupported EC algorithm")
		}
		var key struct {
			Crv string `json:"crv"`
			X   string `json:"x"`
			Y   string `json:"y"`
		}
		if err := json.Unmarshal(raw, &key); err != nil {
			return nil, err
		}
		if key.Crv != "P-256" {
			return nil, fmt.Errorf("only P-256 is supported for ES256")
		}
		xBytes, err := base64.RawURLEncoding.DecodeString(key.X)
		if err != nil {
			return nil, err
		}
		yBytes, err := base64.RawURLEncoding.DecodeString(key.Y)
		if err != nil {
			return nil, err
		}
		return &ecdsa.PublicKey{
			Curve: elliptic.P256(),
			X:     new(big.Int).SetBytes(xBytes),
			Y:     new(big.Int).SetBytes(yBytes),
		}, nil
	case "OKP":
		if alg != "EdDSA" {
			return nil, fmt.Errorf("unsupported OKP algorithm")
		}
		var key struct {
			Crv string `json:"crv"`
			X   string `json:"x"`
		}
		if err := json.Unmarshal(raw, &key); err != nil {
			return nil, err
		}
		if key.Crv != "Ed25519" {
			return nil, fmt.Errorf("unsupported OKP curve")
		}
		x, err := base64.RawURLEncoding.DecodeString(key.X)
		if err != nil || len(x) != ed25519.PublicKeySize {
			return nil, fmt.Errorf("invalid Ed25519 JWK")
		}
		return ed25519.PublicKey(x), nil
	default:
		return nil, fmt.Errorf("unsupported JWK type %q", common.Kty)
	}
}

func stringSliceClaim(value any) []string {
	switch v := value.(type) {
	case string:
		return []string{v}
	case []any:
		out := make([]string, 0, len(v))
		for _, item := range v {
			if s, ok := item.(string); ok {
				out = append(out, s)
			}
		}
		return out
	case []string:
		return v
	default:
		return nil
	}
}

func containsString(values []string, target string) bool {
	for _, value := range values {
		if value == target {
			return true
		}
	}
	return false
}

func claimString(claims map[string]any, key string) string {
	value, ok := claims[key]
	if !ok {
		return ""
	}
	switch typed := value.(type) {
	case string:
		return strings.TrimSpace(typed)
	case float64:
		return strconv.FormatFloat(typed, 'f', -1, 64)
	default:
		return ""
	}
}
