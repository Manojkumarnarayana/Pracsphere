package federation

import (
	"encoding/xml"
	"fmt"
	"net/http"
	"net/url"
	"strings"

	"github.com/crewjam/saml"
	"github.com/crewjam/saml/samlsp"
)

func validateSAMLMetadata(raw string) error {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return fmt.Errorf("saml_metadata_xml is required")
	}
	metadata, err := samlsp.ParseMetadata([]byte(raw))
	if err != nil {
		return fmt.Errorf("parse SAML IdP metadata: %w", err)
	}
	if strings.TrimSpace(metadata.EntityID) == "" {
		return fmt.Errorf("SAML IdP metadata has no entityID")
	}
	if len(metadata.IDPSSODescriptors) == 0 {
		return fmt.Errorf("SAML IdP metadata has no IDPSSODescriptor")
	}
	return nil
}

func samlNameIDFormat(value string) saml.NameIDFormat {
	switch strings.TrimSpace(value) {
	case string(saml.EmailAddressNameIDFormat):
		return saml.EmailAddressNameIDFormat
	case string(saml.TransientNameIDFormat):
		return saml.TransientNameIDFormat
	case string(saml.UnspecifiedNameIDFormat):
		return saml.UnspecifiedNameIDFormat
	default:
		return saml.PersistentNameIDFormat
	}
}

func buildSAMLServiceProvider(
	provider Provider,
	publicOrigin string,
) (*saml.ServiceProvider, error) {
	metadata, err := samlsp.ParseMetadata([]byte(provider.SAMLMetadataXML))
	if err != nil {
		return nil, fmt.Errorf("parse SAML metadata: %w", err)
	}
	origin := strings.TrimRight(publicOrigin, "/")
	entityID := origin + "/api/v1/federation/saml/" + provider.ID + "/metadata"
	metadataURL, _ := url.Parse(entityID)
	acsURL, _ := url.Parse(
		origin + "/api/v1/federation/callback/saml/" + provider.ID,
	)
	sp := &saml.ServiceProvider{
		EntityID:          entityID,
		MetadataURL:       *metadataURL,
		AcsURL:            *acsURL,
		IDPMetadata:       metadata,
		AuthnNameIDFormat: samlNameIDFormat(provider.SAMLNameIDFormat),
		AllowIDPInitiated: false,
	}
	return sp, nil
}

func startSAML(
	provider Provider,
	publicOrigin string,
	relayState string,
) (authorizationURL string, requestID string, err error) {
	sp, err := buildSAMLServiceProvider(provider, publicOrigin)
	if err != nil {
		return "", "", err
	}
	idpURL := sp.GetSSOBindingLocation(saml.HTTPRedirectBinding)
	if strings.TrimSpace(idpURL) == "" {
		return "", "", fmt.Errorf("SAML IdP metadata must expose HTTP-Redirect SSO binding")
	}
	req, err := sp.MakeAuthenticationRequest(
		idpURL,
		saml.HTTPRedirectBinding,
		saml.HTTPPostBinding,
	)
	if err != nil {
		return "", "", err
	}
	redirect, err := req.Redirect(relayState, sp)
	if err != nil {
		return "", "", err
	}
	return redirect.String(), req.ID, nil
}

func parseSAMLResponse(
	provider Provider,
	publicOrigin string,
	r *http.Request,
	expectedRequestID string,
) (ExternalIdentity, error) {
	sp, err := buildSAMLServiceProvider(provider, publicOrigin)
	if err != nil {
		return ExternalIdentity{}, err
	}
	if err := r.ParseForm(); err != nil {
		return ExternalIdentity{}, fmt.Errorf("parse SAML response form: %w", err)
	}
	assertion, err := sp.ParseResponse(r, []string{expectedRequestID})
	if err != nil {
		return ExternalIdentity{}, fmt.Errorf("validate SAML response: %w", err)
	}
	if assertion.Subject == nil || assertion.Subject.NameID == nil {
		return ExternalIdentity{}, fmt.Errorf("SAML assertion has no NameID")
	}
	subject := strings.TrimSpace(assertion.Subject.NameID.Value)
	if subject == "" {
		return ExternalIdentity{}, fmt.Errorf("SAML NameID is empty")
	}

	claims := map[string]any{
		"NameID": subject,
	}
	for _, statement := range assertion.AttributeStatements {
		for _, attribute := range statement.Attributes {
			if len(attribute.Values) == 0 {
				continue
			}
			values := make([]string, 0, len(attribute.Values))
			for _, value := range attribute.Values {
				if strings.TrimSpace(value.Value) != "" {
					values = append(values, strings.TrimSpace(value.Value))
				}
			}
			if len(values) == 0 {
				continue
			}
			if len(values) == 1 {
				claims[attribute.Name] = values[0]
				if attribute.FriendlyName != "" {
					claims[attribute.FriendlyName] = values[0]
				}
			} else {
				claims[attribute.Name] = values
				if attribute.FriendlyName != "" {
					claims[attribute.FriendlyName] = values
				}
			}
		}
	}

	mappingValue := subject
	if strings.TrimSpace(provider.IdentityClaim) != "" &&
		!strings.EqualFold(provider.IdentityClaim, "NameID") {
		mappingValue = claimString(claims, provider.IdentityClaim)
	}
	email := firstSAMLClaim(claims, "email", "mail",
		"http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress")
	if provider.MappingMode == MappingEmail {
		mappingValue = email
	}

	return ExternalIdentity{
		Subject:       subject,
		MappingValue:  mappingValue,
		Email:         email,
		EmailVerified: true,
		Claims:        claims,
	}, nil
}

func firstSAMLClaim(claims map[string]any, names ...string) string {
	for _, name := range names {
		if value := claimString(claims, name); value != "" {
			return value
		}
	}
	return ""
}

func samlMetadataXML(
	provider Provider,
	publicOrigin string,
) ([]byte, error) {
	sp, err := buildSAMLServiceProvider(provider, publicOrigin)
	if err != nil {
		return nil, err
	}
	body, err := xml.MarshalIndent(sp.Metadata(), "", "  ")
	if err != nil {
		return nil, err
	}
	return append([]byte(xml.Header), body...), nil
}
