package server

import (
	"context"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/redis/go-redis/v9"

	"github.com/pracsphere/prac2fa/internal/adminrbac"
	"github.com/pracsphere/prac2fa/internal/apikey"
	"github.com/pracsphere/prac2fa/internal/application"
	"github.com/pracsphere/prac2fa/internal/audit"
	"github.com/pracsphere/prac2fa/internal/challenge"
	"github.com/pracsphere/prac2fa/internal/conditionalaccess"
	"github.com/pracsphere/prac2fa/internal/config"
	"github.com/pracsphere/prac2fa/internal/device"
	"github.com/pracsphere/prac2fa/internal/factors"
	emailfactor "github.com/pracsphere/prac2fa/internal/factors/email"
	recoveryfactor "github.com/pracsphere/prac2fa/internal/factors/recovery"
	smsfactor "github.com/pracsphere/prac2fa/internal/factors/sms"
	totpfactor "github.com/pracsphere/prac2fa/internal/factors/totp"
	"github.com/pracsphere/prac2fa/internal/federation"
	"github.com/pracsphere/prac2fa/internal/governance"
	"github.com/pracsphere/prac2fa/internal/hostedauth"
	"github.com/pracsphere/prac2fa/internal/identity"
	"github.com/pracsphere/prac2fa/internal/keymanager"
	"github.com/pracsphere/prac2fa/internal/mailer"
	mobileauth "github.com/pracsphere/prac2fa/internal/mobileauth"
	"github.com/pracsphere/prac2fa/internal/observability"
	"github.com/pracsphere/prac2fa/internal/oidc"
	passkeyauth "github.com/pracsphere/prac2fa/internal/passkey"
	"github.com/pracsphere/prac2fa/internal/policy"
	"github.com/pracsphere/prac2fa/internal/portalsession"
	pushauth "github.com/pracsphere/prac2fa/internal/push"
	pushtransport "github.com/pracsphere/prac2fa/internal/pushtransport"
	"github.com/pracsphere/prac2fa/internal/ratelimit"
	"github.com/pracsphere/prac2fa/internal/risk"
	"github.com/pracsphere/prac2fa/internal/scim"
	"github.com/pracsphere/prac2fa/internal/secops"
	"github.com/pracsphere/prac2fa/internal/secretvault"
	"github.com/pracsphere/prac2fa/internal/securityevent"
	securityhardening "github.com/pracsphere/prac2fa/internal/securityhardening"
	"github.com/pracsphere/prac2fa/internal/sso"
	"github.com/pracsphere/prac2fa/internal/tenant"
	"github.com/pracsphere/prac2fa/internal/transactionauth"
	"github.com/pracsphere/prac2fa/internal/webhook"
)

type contextKey string

const (
	principalContextKey       contextKey = "prac2fa-principal"
	mobilePrincipalContextKey contextKey = "prac2fa-mobile-principal"
	adminPrincipalContextKey  contextKey = "prac2fa-admin-principal"
	requestIDContextKey       contextKey = "prac2fa-request-id"
)

type Server struct {
	config        config.Config
	router        *chi.Mux
	db            *pgxpool.Pool
	redis         *redis.Client
	hardening     *securityhardening.Guard
	observability *observability.Service

	tenants           *tenant.Repository
	applications      *application.Repository
	apiKeys           *apikey.Repository
	identities        *identity.Repository
	factors           *factors.Repository
	audit             *audit.Repository
	securityEvent     *securityevent.Repository
	secOps            *secops.Service
	challenges        *challenge.Service
	totp              *totpfactor.Service
	emailOTP          *emailfactor.Service
	emailRepo         *emailfactor.Repository
	smsOTP            *smsfactor.Service
	smsRepo           *smsfactor.Repository
	mailer            mailer.Mailer
	recovery          *recoveryfactor.Service
	devices           *device.Service
	push              *pushauth.Service
	pushTransport     *pushtransport.Service
	passkeys          *passkeyauth.Service
	policies          *policy.Service
	rateLimiter       *ratelimit.Limiter
	risk              *risk.Service
	conditionalAccess *conditionalaccess.Service
	transactions      *transactionauth.Service
	federation        *federation.Service
	scim              *scim.Service
	governance        *governance.Service
	adminRBAC         *adminrbac.Service
	oidc              *oidc.Service
	hosted            *hostedauth.Service
	sso               *sso.Service
	webhooks          *webhook.Service
	mobile            *mobileauth.Service
}

func New(
	workerContext context.Context,
	cfg config.Config,
	db *pgxpool.Pool,
	redisClient *redis.Client,
	legacyProtector secretvault.LegacyCipher,
) (*Server, error) {
	hardeningGuard, err := securityhardening.New(cfg.Environment)
	if err != nil {
		return nil, fmt.Errorf("security hardening configuration: %w", err)
	}

	if err := hardeningGuard.ValidateStartup(); err != nil {
		return nil, fmt.Errorf("security hardening startup validation: %w", err)
	}

	observabilityService, err := observability.New(cfg.Environment, db)
	if err != nil {
		return nil, fmt.Errorf("observability configuration: %w", err)
	}

	keyProvider, err := keymanager.FromEnvironment(workerContext)
	if err != nil {
		return nil, fmt.Errorf("secret key provider: %w", err)
	}

	standardVault, err := secretvault.New(legacyProtector, keyProvider)
	if err != nil {
		return nil, fmt.Errorf("secret vault: %w", err)
	}

	challengeRepository := challenge.NewRepository(db)
	challengeCache := challenge.NewCache(redisClient)
	totpRepository := totpfactor.NewRepository(db)
	recoveryRepository := recoveryfactor.NewRepository(db)
	deviceService := device.NewService(
		device.NewRepository(db),
		redisClient,
	)
	challengeService := challenge.NewService(
		challengeRepository,
		challengeCache,
	)

	mailTransport, err := newMailer(cfg)
	if err != nil {
		return nil, fmt.Errorf("mail transport: %w", err)
	}
	otpKey, err := emailOTPKey(cfg)
	if err != nil {
		return nil, fmt.Errorf("e-mail OTP key: %w", err)
	}
	emailRepository := emailfactor.NewRepository(db)
	emailService, err := emailfactor.NewService(emailRepository, mailTransport, otpKey, cfg.SMTPFromName)
	if err != nil {
		return nil, fmt.Errorf("e-mail factor service: %w", err)
	}
	log.Printf("mail transport: %s", mailTransport.Transport())

	smsGateway, err := newSMSGateway(cfg)
	if err != nil {
		return nil, fmt.Errorf("sms transport: %w", err)
	}
	smsRepository := smsfactor.NewRepository(db)
	smsService, err := smsfactor.NewService(smsRepository, smsGateway, otpKey)
	if err != nil {
		return nil, fmt.Errorf("sms factor service: %w", err)
	}
	log.Printf("sms transport: %s", smsGateway.Transport())

	passkeyService, err := passkeyauth.NewService(
		passkeyauth.NewRepository(db, standardVault),
		redisClient,
		challengeService,
		cfg.WebAuthnRPID,
		cfg.WebAuthnRPOrigins,
		cfg.WebAuthnRPDisplayName,
	)
	if err != nil {
		return nil, err
	}

	webhookService := webhook.NewService(
		webhook.NewRepository(db),
		standardVault,
		cfg.Environment,
	)

	pushTransportService, err := pushtransport.NewService(
		db,
		cfg.Environment,
	)
	if err != nil {
		return nil, err
	}

	riskService := risk.NewService(
		risk.NewRepository(db),
		redisClient,
	)

	conditionalAccessService := conditionalaccess.NewService(
		conditionalaccess.NewRepository(db),
	)

	secOpsService := secops.NewService(
		secops.NewRepository(db),
		securityevent.NewRepository(db),
	)

	transactionService := transactionauth.NewService(
		transactionauth.NewRepository(db, standardVault),
		challengeService,
		os.Getenv("OIDC_ISSUER"),
	)

	hostedOrigin := strings.TrimSpace(os.Getenv("HOSTED_AUTH_ORIGIN"))
	if hostedOrigin == "" {
		hostedOrigin = cfg.WebOrigin
	}
	governanceService, err := governance.NewService(
		governance.NewRepository(db),
		hostedOrigin,
	)
	if err != nil {
		return nil, fmt.Errorf("oidc governance service: %w", err)
	}

	oidcService, err := oidc.NewService(
		workerContext,
		oidc.NewRepository(db),
		standardVault,
		application.NewRepository(db),
		identity.NewRepository(db),
		challengeService,
		governanceService,
		cfg.Environment,
	)
	if err != nil {
		return nil, fmt.Errorf("oidc service: %w", err)
	}

	hostedService, err := hostedauth.NewService(
		hostedauth.NewRepository(db),
		cfg.Environment,
	)
	if err != nil {
		return nil, fmt.Errorf("hosted authentication service: %w", err)
	}

	federationService, err := federation.NewService(
		federation.NewRepository(db, standardVault),
		hostedService,
		cfg.Environment,
	)
	if err != nil {
		return nil, fmt.Errorf("federation service: %w", err)
	}

	ssoService := sso.NewService(sso.NewRepository(db))

	adminRBACService := adminrbac.NewService(
		adminrbac.NewRepository(db),
		application.NewRepository(db),
		identity.NewRepository(db),
		challengeService,
	)

	s := &Server{
		config:        cfg,
		router:        chi.NewRouter(),
		db:            db,
		redis:         redisClient,
		hardening:     hardeningGuard,
		observability: observabilityService,
		tenants:       tenant.NewRepository(db),
		applications:  application.NewRepository(db),
		apiKeys:       apikey.NewRepository(db),
		identities:    identity.NewRepository(db),
		factors:       factors.NewRepository(db),
		audit:         audit.NewRepository(db),
		securityEvent: securityevent.NewRepository(db),
		secOps:        secOpsService,
		challenges:    challengeService,
		emailOTP:      emailService,
		emailRepo:     emailRepository,
		smsOTP:        smsService,
		smsRepo:       smsRepository,
		mailer:        mailTransport,
		totp: totpfactor.NewService(
			totpRepository,
			standardVault,
			cfg.TOTPIssuer,
		),
		recovery: recoveryfactor.NewService(
			recoveryRepository,
		),
		devices: deviceService,
		push: pushauth.NewService(
			pushauth.NewRepository(db),
			deviceService,
			challengeService,
		),
		pushTransport: pushTransportService,
		passkeys:      passkeyService,
		policies: policy.NewService(
			policy.NewRepository(db),
			redisClient,
		),
		rateLimiter:       ratelimit.New(redisClient),
		risk:              riskService,
		conditionalAccess: conditionalAccessService,
		transactions:      transactionService,
		federation:        federationService,
		scim:              scim.NewService(scim.NewRepository(db)),
		governance:        governanceService,
		adminRBAC:         adminRBACService,
		oidc:              oidcService,
		hosted:            hostedService,
		sso:               ssoService,
		webhooks:          webhookService,
		mobile: mobileauth.NewService(
			mobileauth.NewRepository(db),
			redisClient,
			deviceService,
			cfg.Environment,
		),
	}

	s.startAPIOwnedBackgroundWorker("webhook-delivery", func() { webhookService.Start(workerContext) })
	s.startAPIOwnedBackgroundWorker("push-delivery", func() { pushTransportService.Start(workerContext) })
	s.startAPIOwnedBackgroundWorker("secops-detection", func() { secOpsService.Start(workerContext) })
	s.routes()

	return s, nil
}

func (s *Server) routes() {
	s.router.Use(s.requestID)
	s.router.Use(s.observability.TraceContext)
	s.router.Use(s.observability.HTTPMetrics)
	s.router.Use(s.recoverer)
	s.router.Use(s.hardening.SecurityHeaders)
	s.router.Use(s.hardening.BodyLimit)
	s.router.Use(s.cors)

	s.router.Get("/", s.root)
	s.router.Get("/health", s.health)
	s.router.Get("/live", s.live)
	s.router.Get("/ready", s.ready)
	s.router.Get("/metrics", s.observability.MetricsHandler)
	s.router.Get("/transaction-signing/jwks/{applicationID}.json", s.transactionSigningJWKS)

	s.router.Get("/.well-known/openid-configuration", s.oidcDiscovery)
	s.router.Get("/.well-known/oauth-authorization-server", s.oidcDiscovery)
	s.router.Get("/oauth2/jwks.json", s.oidcJWKS)
	s.router.With(s.oidcPublicRateLimit).Get("/oauth2/authorize", s.oidcAuthorize)
	s.router.With(s.oidcPublicRateLimit).Post("/oauth2/token", s.oidcToken)
	s.router.With(s.oidcPublicRateLimit).Get("/oauth2/userinfo", s.oidcUserInfo)
	s.router.With(s.oidcPublicRateLimit).Post("/oauth2/userinfo", s.oidcUserInfo)
	s.router.With(s.oidcPublicRateLimit).Post("/oauth2/introspect", s.oidcIntrospect)
	s.router.With(s.oidcPublicRateLimit).Post("/oauth2/revoke", s.oidcRevoke)
	s.router.With(s.oidcPublicRateLimit).Get("/oauth2/logout", s.oidcLogout)
	s.router.With(s.oidcPublicRateLimit).Post("/oauth2/logout", s.oidcLogout)

	s.router.Route("/scim/v2/{connectorID}", func(scimRouter chi.Router) {
		scimRouter.Use(s.scimAuth)

		scimRouter.Get("/ServiceProviderConfig", s.scimServiceProviderConfig)
		scimRouter.Get("/ResourceTypes", s.scimResourceTypes)
		scimRouter.Get("/Schemas", s.scimSchemas)

		scimRouter.Get("/Users", s.scimListUsers)
		scimRouter.Post("/Users", s.scimCreateUser)
		scimRouter.Get("/Users/{resourceID}", s.scimGetUser)
		scimRouter.Put("/Users/{resourceID}", s.scimReplaceUser)
		scimRouter.Patch("/Users/{resourceID}", s.scimPatchUser)
		scimRouter.Delete("/Users/{resourceID}", s.scimDeleteUser)

		scimRouter.Get("/Groups", s.scimListGroups)
		scimRouter.Post("/Groups", s.scimCreateGroup)
		scimRouter.Get("/Groups/{resourceID}", s.scimGetGroup)
		scimRouter.Put("/Groups/{resourceID}", s.scimReplaceGroup)
		scimRouter.Patch("/Groups/{resourceID}", s.scimPatchGroup)
		scimRouter.Delete("/Groups/{resourceID}", s.scimDeleteGroup)
	})

	s.router.Get(
		"/api/v1/federation/saml/{providerID}/metadata",
		s.samlFederationMetadata,
	)
	s.router.Get(
		"/api/v1/federation/sessions/{sessionID}/start",
		s.startFederationSession,
	)
	s.router.Get(
		"/api/v1/federation/callback/oidc/{providerID}",
		s.oidcFederationCallback,
	)
	s.router.Post(
		"/api/v1/federation/callback/saml/{providerID}",
		s.samlFederationCallback,
	)

	s.router.Route("/api/v1", func(r chi.Router) {
		r.Get("/health", s.health)
		r.Get("/live", s.live)
		r.Get("/ready", s.ready)

		r.Get("/consent/requests/{requestID}", s.getConsentRequest)
		r.Post("/consent/requests/{requestID}/approve", s.approveConsentRequest)
		r.Post("/consent/requests/{requestID}/deny", s.denyConsentRequest)

		r.Get("/hosted/sessions/{sessionID}", s.getHostedAuthSession)
		r.Post("/hosted/sessions/{sessionID}/sso", s.resumeHostedSSO)
		r.Post("/hosted/sessions/{sessionID}/challenge", s.startHostedAuthChallenge)
		r.Post("/hosted/sessions/{sessionID}/verify/totp", s.verifyHostedTOTP)
		r.Post("/hosted/sessions/{sessionID}/verify/email", s.verifyHostedEmail)
		r.Post("/hosted/sessions/{sessionID}/email/resend", s.resendHostedEmail)
		r.Post("/hosted/sessions/{sessionID}/verify/sms", s.verifyHostedSMS)
		r.Post("/hosted/sessions/{sessionID}/sms/resend", s.resendHostedSMS)
		r.Post("/hosted/sessions/{sessionID}/verify/recovery", s.verifyHostedRecovery)
		r.Post(
			"/hosted/sessions/{sessionID}/passkey/{ceremonyID}/finish",
			s.finishHostedPasskey,
		)
		r.Post("/hosted/sessions/{sessionID}/retry", s.retryHostedAuth)
		r.Post("/hosted/sessions/{sessionID}/complete", s.completeHostedAuth)
		r.Post("/hosted/sessions/{sessionID}/cancel", s.cancelHostedAuth)

		r.With(s.oidcPublicRateLimit).
			Get("/admin-access/invitations/{invitationID}", s.getAdminInvitation)
		r.With(s.oidcPublicRateLimit).
			Post("/admin-access/invitations/{invitationID}/accept", s.acceptAdminInvitation)
		r.With(s.oidcPublicRateLimit).
			Post("/admin-access/login", s.adminAccessLogin)

		r.With(s.mobileEnrollmentRateLimit).
			Post("/mobile/enrollments/{enrollmentID}/claim", s.claimMobileEnrollment)

		r.With(s.mobileEnrollmentRateLimit).
			Post("/mobile/enrollments/{enrollmentID}/complete", s.completeMobileEnrollment)

		r.Group(func(mobile chi.Router) {
			mobile.Use(s.mobileDeviceAuth)
			mobile.Use(s.mobileDeviceRateLimit)

			mobile.Get("/mobile/me", s.mobileMe)
			mobile.Get("/mobile/push/requests", s.mobilePendingPushRequests)
			mobile.Post(
				"/mobile/push/requests/{pushRequestID}/respond",
				s.mobileRespondToPushRequest,
			)
			mobile.Post("/mobile/credential/revoke", s.revokeMobileCredential)
			mobile.Get("/mobile/push-endpoint", s.getMobilePushEndpoint)
			mobile.Put("/mobile/push-endpoint", s.upsertMobilePushEndpoint)
			mobile.Delete("/mobile/push-endpoint", s.deleteMobilePushEndpoint)
			mobile.Get("/mobile/push-deliveries", s.mobilePushDeliveries)
		})

		r.Route("/admin", func(admin chi.Router) {
			admin.Use(s.adminAuth)
			admin.Use(s.adminRBACAuthorization)

			admin.Get("/rbac/me", s.adminRBACMe)
			admin.Post("/rbac/me/logout", s.adminRBACLogout)
			admin.Get("/rbac/roles", s.listAdminRoles)
			admin.Get("/rbac/invitations", s.listAdminInvitations)
			admin.Post("/rbac/invitations", s.createAdminInvitation)
			admin.Post("/rbac/invitations/{invitationID}/revoke", s.revokeAdminInvitation)
			admin.Get("/rbac/memberships", s.listAdminMemberships)
			admin.Post("/rbac/memberships/{membershipID}/revoke", s.revokeAdminMembership)
			admin.Get("/rbac/sessions", s.listDelegatedAdminSessions)
			admin.Post("/rbac/sessions/{sessionID}/revoke", s.revokeDelegatedAdminSession)
			admin.Get("/rbac/privileged-actions", s.listPrivilegedActions)
			admin.Post("/rbac/privileged-actions", s.createPrivilegedAction)
			admin.Post("/rbac/privileged-actions/{actionID}/approve", s.approvePrivilegedAction)
			admin.Post("/rbac/privileged-actions/{actionID}/deny", s.denyPrivilegedAction)

			admin.Get("/security/runtime-report", s.securityRuntimeReport)
			admin.Get("/security/request-context", s.securityRequestContext)
			admin.Get("/security/secret-storage", s.secretStorageReport)
			admin.Get("/operations/observability", s.observabilityReport)
			admin.Get("/operations/mail", s.adminMailStatus)
			admin.Post("/operations/mail/test", s.adminMailTest)
			admin.Get("/operations/sms", s.adminSMSStatus)

			admin.Get("/tenants", s.listTenants)
			admin.Post("/tenants", s.createTenant)
			admin.Get("/tenants/{tenantID}", s.getTenant)
			admin.Patch("/tenants/{tenantID}/status", s.updateTenantStatus)

			admin.Get(
				"/tenants/{tenantID}/applications",
				s.listApplications,
			)
			admin.Post(
				"/tenants/{tenantID}/applications",
				s.createApplication,
			)
			admin.Get(
				"/applications/{applicationID}",
				s.getApplication,
			)
			admin.Patch(
				"/applications/{applicationID}/status",
				s.updateApplicationStatus,
			)

			admin.Get(
				"/applications/{applicationID}/policy",
				s.getApplicationPolicy,
			)
			admin.Put(
				"/applications/{applicationID}/policy",
				s.updateApplicationPolicy,
			)

			admin.Get(
				"/applications/{applicationID}/risk-policy",
				s.getApplicationRiskPolicy,
			)
			admin.Put(
				"/applications/{applicationID}/risk-policy",
				s.updateApplicationRiskPolicy,
			)
			admin.Get(
				"/applications/{applicationID}/risk-assessments",
				s.listAdminRiskAssessments,
			)
			admin.Get(
				"/applications/{applicationID}/risk-summary",
				s.adminRiskSummary,
			)
			admin.Get(
				"/applications/{applicationID}/risk-network-rules",
				s.listRiskNetworkRules,
			)
			admin.Post(
				"/applications/{applicationID}/risk-network-rules",
				s.createRiskNetworkRule,
			)
			admin.Delete(
				"/applications/{applicationID}/risk-network-rules/{ruleID}",
				s.deleteRiskNetworkRule,
			)

			admin.Get(
				"/applications/{applicationID}/security-operations/dashboard",
				s.adminSecOpsDashboard,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/detection-rules",
				s.adminListSecOpsRules,
			)
			admin.Put(
				"/applications/{applicationID}/security-operations/detection-rules/{detectorKey}",
				s.adminUpdateSecOpsRule,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/analyze",
				s.adminRunSecOpsDetections,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/findings",
				s.adminListSecOpsFindings,
			)
			admin.Patch(
				"/applications/{applicationID}/security-operations/findings/{findingID}",
				s.adminUpdateSecOpsFinding,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/campaigns",
				s.adminListSecOpsCampaigns,
			)
			admin.Patch(
				"/applications/{applicationID}/security-operations/campaigns/{campaignID}",
				s.adminUpdateSecOpsCampaign,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/indicators",
				s.adminListSecOpsIndicators,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/indicators",
				s.adminCreateSecOpsIndicator,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/indicators/{indicatorID}/revoke",
				s.adminRevokeSecOpsIndicator,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/cases",
				s.adminListSecOpsCases,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/cases",
				s.adminCreateSecOpsCase,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/cases/{caseID}",
				s.adminGetSecOpsCase,
			)
			admin.Patch(
				"/applications/{applicationID}/security-operations/cases/{caseID}",
				s.adminUpdateSecOpsCase,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/cases/{caseID}/findings",
				s.adminAttachSecOpsFinding,
			)
			admin.Post(
				"/applications/{applicationID}/security-operations/cases/{caseID}/notes",
				s.adminAddSecOpsCaseNote,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/timeline",
				s.adminSecOpsTimeline,
			)
			admin.Get(
				"/applications/{applicationID}/security-operations/export",
				s.adminSecOpsExport,
			)

			admin.Get(
				"/applications/{applicationID}/conditional-access/policies",
				s.listAdminConditionalAccessPolicies,
			)
			admin.Post(
				"/applications/{applicationID}/conditional-access/policies",
				s.createAdminConditionalAccessPolicy,
			)
			admin.Put(
				"/applications/{applicationID}/conditional-access/policies/{policyID}",
				s.updateAdminConditionalAccessPolicy,
			)
			admin.Delete(
				"/applications/{applicationID}/conditional-access/policies/{policyID}",
				s.deleteAdminConditionalAccessPolicy,
			)
			admin.Post(
				"/applications/{applicationID}/conditional-access/simulate",
				s.simulateAdminConditionalAccess,
			)
			admin.Get(
				"/applications/{applicationID}/conditional-access/evaluations",
				s.listAdminConditionalAccessEvaluations,
			)

			admin.Get(
				"/applications/{applicationID}/transaction-signing/policy",
				s.getAdminTransactionPolicy,
			)
			admin.Put(
				"/applications/{applicationID}/transaction-signing/policy",
				s.updateAdminTransactionPolicy,
			)
			admin.Get(
				"/applications/{applicationID}/transaction-signing/keys",
				s.listAdminTransactionSigningKeys,
			)
			admin.Post(
				"/applications/{applicationID}/transaction-signing/keys/rotate",
				s.rotateAdminTransactionSigningKey,
			)
			admin.Get(
				"/applications/{applicationID}/transactions",
				s.listAdminTransactions,
			)
			admin.Get(
				"/applications/{applicationID}/transactions/{transactionID}",
				s.getAdminTransaction,
			)
			admin.Get(
				"/applications/{applicationID}/identities/{identityID}/assurance",
				s.getAdminIdentityAssurance,
			)
			admin.Put(
				"/applications/{applicationID}/identities/{identityID}/assurance",
				s.updateAdminIdentityAssurance,
			)

			admin.Get(
				"/audit-logs",
				s.listAdminAuditEvents,
			)
			admin.Get(
				"/audit-logs/{auditID}",
				s.getAdminAuditEvent,
			)
			admin.Get(
				"/tenants/{tenantID}/audit-chain/verify",
				s.verifyTenantAuditChain,
			)

			admin.Get(
				"/security-events",
				s.listAdminSecurityEvents,
			)
			admin.Get(
				"/security-events/summary",
				s.adminSecurityEventSummary,
			)
			admin.Get(
				"/security-events/{eventID}",
				s.getAdminSecurityEvent,
			)
			admin.Put(
				"/security-events/{eventID}/review",
				s.reviewSecurityEvent,
			)

			admin.Get(
				"/applications/{applicationID}/security-retention",
				s.getSecurityRetention,
			)
			admin.Put(
				"/applications/{applicationID}/security-retention",
				s.updateSecurityRetention,
			)

			admin.Get(
				"/applications/{applicationID}/scim-connectors",
				s.listAdminSCIMConnectors,
			)
			admin.Post(
				"/applications/{applicationID}/scim-connectors",
				s.createAdminSCIMConnector,
			)
			admin.Post(
				"/applications/{applicationID}/scim-connectors/{connectorID}/rotate-token",
				s.rotateAdminSCIMConnectorToken,
			)
			admin.Post(
				"/applications/{applicationID}/scim-connectors/{connectorID}/revoke",
				s.revokeAdminSCIMConnector,
			)
			admin.Get(
				"/applications/{applicationID}/scim-connectors/{connectorID}/events",
				s.listAdminSCIMSyncEvents,
			)

			admin.Get(
				"/applications/{applicationID}/federation-providers",
				s.listAdminFederationProviders,
			)
			admin.Post(
				"/applications/{applicationID}/federation-providers",
				s.createAdminFederationProvider,
			)
			admin.Patch(
				"/applications/{applicationID}/federation-providers/{providerID}",
				s.updateAdminFederationProvider,
			)
			admin.Get(
				"/applications/{applicationID}/federation-events",
				s.listAdminFederationEvents,
			)

			admin.Get(
				"/applications/{applicationID}/api-keys",
				s.listAPIKeys,
			)
			admin.Post(
				"/applications/{applicationID}/api-keys",
				s.createAPIKey,
			)
			admin.Post(
				"/api-keys/{apiKeyID}/revoke",
				s.revokeAPIKey,
			)

			admin.Get(
				"/applications/{applicationID}/oidc-clients",
				s.listAdminOIDCClients,
			)
			admin.Post(
				"/applications/{applicationID}/oidc-clients",
				s.createOIDCClient,
			)
			admin.Patch(
				"/applications/{applicationID}/oidc-clients/{oidcClientID}",
				s.updateOIDCClient,
			)
			admin.Post(
				"/applications/{applicationID}/oidc-clients/{oidcClientID}/rotate-secret",
				s.rotateOIDCClientSecret,
			)
			admin.Post(
				"/oidc/signing-keys/rotate",
				s.rotateOIDCSigningKey,
			)

			admin.Get(
				"/applications/{applicationID}/oidc-scopes",
				s.listAdminOIDCScopes,
			)
			admin.Post(
				"/applications/{applicationID}/oidc-scopes",
				s.upsertAdminOIDCScope,
			)
			admin.Get(
				"/applications/{applicationID}/oidc-clients/{oidcClientID}/governance",
				s.getAdminOIDCGovernance,
			)
			admin.Put(
				"/applications/{applicationID}/oidc-clients/{oidcClientID}/governance",
				s.updateAdminOIDCGovernance,
			)
			admin.Get(
				"/applications/{applicationID}/oidc-consents",
				s.listAdminOIDCConsents,
			)
			admin.Post(
				"/applications/{applicationID}/oidc-consents/{grantID}/revoke",
				s.revokeAdminOIDCConsent,
			)

			admin.Get(
				"/tenants/{tenantID}/applications/{applicationID}/hosted-auth/branding",
				s.getHostedBranding,
			)
			admin.Put(
				"/tenants/{tenantID}/applications/{applicationID}/hosted-auth/branding",
				s.updateHostedBranding,
			)

			admin.Get(
				"/tenants/{tenantID}/applications/{applicationID}/sso-policy",
				s.getAdminSSOPolicy,
			)
			admin.Put(
				"/tenants/{tenantID}/applications/{applicationID}/sso-policy",
				s.updateAdminSSOPolicy,
			)
			admin.Get(
				"/applications/{applicationID}/sso-sessions",
				s.listAdminSSOSessions,
			)
			admin.Post(
				"/sso-sessions/{ssoSessionID}/revoke",
				s.revokeAdminSSOSession,
			)

			admin.Get(
				"/applications/{applicationID}/webhooks",
				s.listAdminWebhooks,
			)
			admin.Post(
				"/applications/{applicationID}/webhooks",
				s.createAdminWebhook,
			)
			admin.Get(
				"/applications/{applicationID}/webhooks/{webhookID}",
				s.getAdminWebhook,
			)
			admin.Patch(
				"/applications/{applicationID}/webhooks/{webhookID}",
				s.updateAdminWebhook,
			)
			admin.Post(
				"/applications/{applicationID}/webhooks/{webhookID}/rotate-secret",
				s.rotateAdminWebhookSecret,
			)
			admin.Get(
				"/applications/{applicationID}/webhooks/{webhookID}/deliveries",
				s.listAdminWebhookDeliveries,
			)
			admin.Get(
				"/applications/{applicationID}/webhook-deliveries/{deliveryID}",
				s.getAdminWebhookDelivery,
			)
			admin.Get(
				"/applications/{applicationID}/webhook-deliveries/{deliveryID}/attempts",
				s.listAdminWebhookAttempts,
			)
			admin.Post(
				"/applications/{applicationID}/webhook-deliveries/{deliveryID}/redrive",
				s.redriveAdminWebhookDelivery,
			)
		})

		r.Group(func(app chi.Router) {
			app.Use(s.apiKeyAuth)
			app.Use(s.apiRateLimit)

			app.Get("/auth/context", s.authContext)

			app.With(s.requireScope("oidc:read")).
				Get("/oidc/clients", s.listApplicationOIDCClients)

			app.With(s.requireScope("oidc:issue")).
				Post("/oidc/par", s.createOIDCPAR)

			app.With(s.requireScope("federation:read")).
				Get("/federation/providers", s.listApplicationFederationProviders)

			app.With(s.requireScope("federation:issue")).
				Post("/federation/sessions", s.createFederationSession)

			app.With(s.requireScope("governance:read")).
				Get("/oidc/governance/scopes", s.listApplicationOIDCScopes)
			app.With(s.requireScope("governance:read")).
				Get("/oidc/governance/consents", s.listApplicationOIDCConsents)
			app.With(s.requireScope("governance:write")).
				Post("/oidc/governance/consents/{grantID}/revoke", s.revokeApplicationOIDCConsent)

			app.With(s.requireScope("oidc:issue")).
				Post("/hosted-auth/sessions", s.createHostedAuthSession)

			app.With(s.requireScope("session:read")).
				Get("/sessions", s.listApplicationSSOSessions)

			app.With(s.requireScope("session:write")).
				Post("/identities/{identityID}/sessions/revoke-all", s.revokeIdentitySessions)

			app.With(s.requireScope("policy:read")).
				Get("/policy", s.getEffectivePolicy)

			app.With(s.requireScope("risk:read")).
				Get("/risk/policy", s.getEffectiveRiskPolicy)

			app.With(s.requireScope("risk:read")).
				Get("/risk/assessments", s.listApplicationRiskAssessments)

			app.With(s.requireScope("risk:read")).
				Get("/risk/summary", s.applicationRiskSummary)

			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/dashboard", s.applicationSecOpsDashboard)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/detection-rules", s.applicationListSecOpsRules)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/analyze", s.applicationRunSecOpsDetections)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/findings", s.applicationListSecOpsFindings)
			app.With(s.requireScope("security_ops:manage")).
				Patch("/security-operations/findings/{findingID}", s.applicationUpdateSecOpsFinding)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/campaigns", s.applicationListSecOpsCampaigns)
			app.With(s.requireScope("security_ops:manage")).
				Patch("/security-operations/campaigns/{campaignID}", s.applicationUpdateSecOpsCampaign)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/indicators", s.applicationListSecOpsIndicators)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/indicators", s.applicationCreateSecOpsIndicator)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/indicators/{indicatorID}/revoke", s.applicationRevokeSecOpsIndicator)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/cases", s.applicationListSecOpsCases)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/cases", s.applicationCreateSecOpsCase)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/cases/{caseID}", s.applicationGetSecOpsCase)
			app.With(s.requireScope("security_ops:manage")).
				Patch("/security-operations/cases/{caseID}", s.applicationUpdateSecOpsCase)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/cases/{caseID}/findings", s.applicationAttachSecOpsFinding)
			app.With(s.requireScope("security_ops:manage")).
				Post("/security-operations/cases/{caseID}/notes", s.applicationAddSecOpsCaseNote)
			app.With(s.requireScope("security_ops:read")).
				Get("/security-operations/timeline", s.applicationSecOpsTimeline)
			app.With(s.requireScope("security_ops:export")).
				Get("/security-operations/export", s.applicationSecOpsExport)

			app.With(s.requireScope("conditional_access:read")).
				Get("/conditional-access/policies", s.listApplicationConditionalAccessPolicies)

			app.With(s.requireScope("conditional_access:simulate")).
				Post("/conditional-access/simulate", s.simulateApplicationConditionalAccess)

			app.With(s.requireScope("transaction:read")).
				Get("/transaction-signing/policy", s.getApplicationTransactionPolicy)
			app.With(s.requireScope("assurance:read")).
				Get("/identities/{identityID}/assurance", s.getApplicationIdentityAssurance)
			app.With(s.requireScope("assurance:write")).
				Put("/identities/{identityID}/assurance", s.updateApplicationIdentityAssurance)
			app.With(s.requireScope("transaction:create")).
				Post("/transactions", s.createStepUpTransaction)
			app.With(s.requireScope("transaction:read")).
				Get("/transactions", s.listStepUpTransactions)
			app.With(s.requireScope("transaction:read")).
				Get("/transactions/{transactionID}", s.getStepUpTransaction)
			app.With(s.requireScope("transaction:approve")).
				Post("/transactions/{transactionID}/bind-challenge", s.bindStepUpTransactionChallenge)
			app.With(s.requireScope("transaction:approve")).
				Post("/transactions/{transactionID}/finalize", s.finalizeStepUpTransaction)
			app.With(s.requireScope("transaction:approve")).
				Post("/transactions/{transactionID}/cancel", s.cancelStepUpTransaction)
			app.With(s.requireScope("transaction:read")).
				Post("/transaction-signing/verify", s.verifyTransactionAssertion)

			app.With(s.requireScope("audit:read")).
				Get("/audit-logs", s.listApplicationAuditEvents)

			app.With(s.requireScope("audit:read")).
				Get("/audit-logs/{auditID}", s.getApplicationAuditEvent)

			app.With(s.requireScope("security:read")).
				Get("/security-events", s.listApplicationSecurityEvents)

			app.With(s.requireScope("security:read")).
				Get("/security-events/summary", s.applicationSecurityEventSummary)

			app.With(s.requireScope("security:read")).
				Get("/security-events/{eventID}", s.getApplicationSecurityEvent)

			app.With(s.requireScope("webhook:read")).
				Get("/webhooks", s.listWebhooks)

			app.With(s.requireScope("webhook:write")).
				Post("/webhooks", s.createWebhook)

			app.With(s.requireScope("webhook:read")).
				Get("/webhooks/{webhookID}", s.getWebhook)

			app.With(s.requireScope("webhook:write")).
				Patch("/webhooks/{webhookID}", s.updateWebhook)

			app.With(s.requireScope("webhook:write")).
				Post("/webhooks/{webhookID}/rotate-secret", s.rotateWebhookSecret)

			app.With(s.requireScope("webhook:read")).
				Get("/webhooks/{webhookID}/deliveries", s.listWebhookDeliveries)

			app.With(s.requireScope("webhook:read")).
				Get("/webhook-deliveries/{deliveryID}", s.getWebhookDelivery)

			app.With(s.requireScope("webhook:read")).
				Get("/webhook-deliveries/{deliveryID}/attempts", s.listWebhookAttempts)

			app.With(s.requireScope("webhook:write")).
				Post("/webhook-deliveries/{deliveryID}/redrive", s.redriveWebhookDelivery)

			app.With(s.requireScope("identity:write")).
				Post("/identities", s.createIdentity)

			app.With(s.requireScope("identity:read")).
				Get("/identities", s.listOrLookupIdentities)

			app.With(s.requireScope("identity:read")).
				Get("/identities/{identityID}", s.getIdentity)

			app.With(s.requireScope("identity:write")).
				Patch("/identities/{identityID}/status", s.updateIdentityStatus)

			app.With(s.requireScope("factor:read")).
				Get("/identities/{identityID}/factors", s.listIdentityFactors)

			app.With(s.requireScope("factor:write")).
				Post("/identities/{identityID}/factors/totp/enroll", s.enrollTOTP)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/totp/activate", s.activateTOTP)

			app.With(s.requireScope("factor:write")).
				Post("/identities/{identityID}/factors/email/enroll", s.enrollEmail)

			app.With(s.requireScope("factor:read")).
				Get("/identities/{identityID}/factors/email", s.listEmailFactors)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/email/resend", s.resendEmailEnrollment)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/email/activate", s.activateEmail)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/email/disable", s.disableEmail)

			app.With(s.requireScope("factor:write")).
				Post("/identities/{identityID}/factors/sms/enroll", s.enrollSMS)

			app.With(s.requireScope("factor:read")).
				Get("/identities/{identityID}/factors/sms", s.listSMSFactors)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/sms/resend", s.resendSMSEnrollment)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/sms/activate", s.activateSMS)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/sms/disable", s.disableSMS)

			app.With(s.requireScope("factor:write")).
				Post("/identities/{identityID}/factors/recovery/generate", s.generateRecoveryCodes)

			app.With(s.requireScope("factor:write")).
				Post("/factors/{factorID}/recovery/regenerate", s.regenerateRecoveryCodes)

			app.With(s.requireScope("factor:read")).
				Get("/factors/{factorID}/recovery/status", s.getRecoveryStatus)

			app.With(s.requireScope("device:write")).
				Post("/identities/{identityID}/mobile-enrollments", s.beginMobileEnrollment)

			app.With(s.requireScope("device:write")).
				Post("/identities/{identityID}/devices/registration/start", s.startDeviceRegistration)

			app.With(s.requireScope("device:write")).
				Post("/devices/registration/{registrationID}/complete", s.completeDeviceRegistration)

			app.With(s.requireScope("device:read")).
				Get("/identities/{identityID}/devices", s.listDevices)

			app.With(s.requireScope("device:read")).
				Get("/devices/{deviceID}", s.getDevice)

			app.With(s.requireScope("device:write")).
				Post("/devices/{deviceID}/trust", s.trustDevice)

			app.With(s.requireScope("device:write")).
				Post("/devices/{deviceID}/untrust", s.untrustDevice)

			app.With(s.requireScope("device:write")).
				Post("/devices/{deviceID}/revoke", s.revokeDevice)

			app.With(s.requireScope("factor:write")).
				Post("/identities/{identityID}/passkeys/registration/begin", s.beginPasskeyRegistration)

			app.With(s.requireScope("factor:write")).
				Post("/passkeys/registration/{ceremonyID}/finish", s.finishPasskeyRegistration)

			app.With(s.requireScope("factor:read")).
				Get("/identities/{identityID}/passkeys", s.listPasskeys)

			app.With(s.requireScope("factor:read")).
				Get("/passkeys/{factorID}", s.getPasskey)

			app.With(s.requireScope("factor:write")).
				Post("/passkeys/{factorID}/revoke", s.revokePasskey)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/passkey/begin", s.beginPasskeyAuthentication)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/passkey/{ceremonyID}/finish", s.finishPasskeyAuthentication)

			app.With(s.requireScope("push:start")).
				Post("/challenges/{challengeID}/push/start", s.startPushAuthentication)

			app.With(s.requireScope("push:read")).
				Get("/devices/{deviceID}/push/requests", s.listPendingPushRequests)

			app.With(s.requireScope("push:read")).
				Get("/push/requests/{pushRequestID}", s.getPushRequest)

			app.With(s.requireScope("push:respond")).
				Post("/push/requests/{pushRequestID}/respond", s.respondToPushRequest)

			app.With(s.requireScope("challenge:create")).
				Post("/challenges", s.createChallenge)

			app.With(s.requireScope("challenge:read")).
				Get("/challenges/{challengeID}", s.getChallenge)

			app.With(s.requireScope("challenge:read")).
				Get("/challenges/{challengeID}/attempts", s.listChallengeAttempts)

			app.With(s.requireScope("challenge:cancel")).
				Post("/challenges/{challengeID}/cancel", s.cancelChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/attempts/failure", s.recordFailedChallengeAttempt)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/verify/totp", s.verifyTOTPChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/email/send", s.sendEmailChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/verify/email", s.verifyEmailChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/sms/send", s.sendSMSChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/verify/sms", s.verifySMSChallenge)

			app.With(s.requireScope("challenge:verify")).
				Post("/challenges/{challengeID}/verify/recovery", s.verifyRecoveryChallenge)
		})
	})
}

// Handler returns the API handler. The portal session bridge (internal/portalsession) wraps the router so
// the static web portal can keep administrator session tokens in an HttpOnly cookie.
func (s *Server) Handler() http.Handler {
	return portalsession.Middleware(strings.EqualFold(s.config.Environment, "production"), s.router)
}

func (s *Server) root(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"service": "Prac2FA API",
		"version": "v1",
		"status":  "running",
	})
}

func (s *Server) health(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"service":     "Prac2FA",
		"status":      "ok",
		"environment": s.config.Environment,
		"time":        time.Now().UTC(),
	})
}

func (s *Server) createTenant(w http.ResponseWriter, r *http.Request) {
	var input tenant.CreateInput

	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Name = strings.TrimSpace(input.Name)
	input.Slug = strings.ToLower(strings.TrimSpace(input.Slug))

	if input.Name == "" || input.Slug == "" {
		writeError(w, http.StatusBadRequest, "name and slug are required")
		return
	}

	item, err := s.tenants.Create(r.Context(), input)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}

	tenantID := item.ID
	s.recordAudit(
		r,
		&tenantID,
		nil,
		nil,
		"TENANT_CREATED",
		map[string]any{
			"name": item.Name,
			"slug": item.Slug,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listTenants(w http.ResponseWriter, r *http.Request) {
	items, err := s.tenants.List(r.Context())
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
	})
}

func (s *Server) getTenant(w http.ResponseWriter, r *http.Request) {
	id := chi.URLParam(r, "tenantID")

	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid tenant id")
		return
	}

	item, err := s.tenants.Get(r.Context(), id)
	if errors.Is(err, tenant.ErrNotFound) {
		writeError(w, http.StatusNotFound, "tenant not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateTenantStatus(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "tenantID")

	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid tenant id")
		return
	}

	var input tenant.StatusInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Status = strings.ToUpper(strings.TrimSpace(input.Status))
	if input.Status != "ACTIVE" && input.Status != "SUSPENDED" {
		writeError(w, http.StatusBadRequest, "status must be ACTIVE or SUSPENDED")
		return
	}

	item, err := s.tenants.UpdateStatus(r.Context(), id, input.Status)
	if errors.Is(err, tenant.ErrNotFound) {
		writeError(w, http.StatusNotFound, "tenant not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	tenantID := item.ID
	s.recordAudit(
		r,
		&tenantID,
		nil,
		nil,
		"TENANT_STATUS_CHANGED",
		map[string]any{
			"status": item.Status,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createApplication(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID := chi.URLParam(r, "tenantID")

	if !validUUID(tenantID) {
		writeError(w, http.StatusBadRequest, "invalid tenant id")
		return
	}

	var input application.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Name = strings.TrimSpace(input.Name)
	input.Slug = strings.ToLower(strings.TrimSpace(input.Slug))

	if input.Name == "" || input.Slug == "" {
		writeError(w, http.StatusBadRequest, "name and slug are required")
		return
	}

	if _, err := s.tenants.Get(r.Context(), tenantID); err != nil {
		if errors.Is(err, tenant.ErrNotFound) {
			writeError(w, http.StatusNotFound, "tenant not found")
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	item, err := s.applications.Create(r.Context(), tenantID, input)
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}

	applicationID := item.ID
	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"APPLICATION_CREATED",
		map[string]any{
			"name": item.Name,
			"slug": item.Slug,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listApplications(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID := chi.URLParam(r, "tenantID")

	if !validUUID(tenantID) {
		writeError(w, http.StatusBadRequest, "invalid tenant id")
		return
	}

	items, err := s.applications.ListByTenant(r.Context(), tenantID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
	})
}

func (s *Server) getApplication(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "applicationID")

	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	item, err := s.applications.Get(r.Context(), id)
	if errors.Is(err, application.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateApplicationStatus(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "applicationID")

	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	var input application.StatusInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Status = strings.ToUpper(strings.TrimSpace(input.Status))
	if input.Status != "ACTIVE" && input.Status != "DISABLED" {
		writeError(w, http.StatusBadRequest, "status must be ACTIVE or DISABLED")
		return
	}

	item, err := s.applications.UpdateStatus(r.Context(), id, input.Status)
	if errors.Is(err, application.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	tenantID := item.TenantID
	applicationID := item.ID
	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"APPLICATION_STATUS_CHANGED",
		map[string]any{
			"status": item.Status,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) getApplicationPolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")

	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	app, err := s.applications.Get(r.Context(), applicationID)
	if errors.Is(err, application.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	item, err := s.policies.GetEffective(
		r.Context(),
		app.TenantID,
		app.ID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateApplicationPolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")

	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	var input policy.UpdateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.policies.Update(
		r.Context(),
		applicationID,
		input,
	)
	if errors.Is(err, policy.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	tenantID := item.TenantID
	appID := item.ApplicationID

	s.recordAudit(
		r,
		&tenantID,
		&appID,
		nil,
		"AUTH_POLICY_UPDATED",
		map[string]any{
			"enabled":                            item.Enabled,
			"allowed_methods":                    item.AllowedMethods,
			"allowed_purposes":                   item.AllowedPurposes,
			"max_challenge_ttl_seconds":          item.MaxChallengeTTLSeconds,
			"max_challenge_attempts":             item.MaxChallengeAttempts,
			"challenges_per_identity_per_minute": item.ChallengesPerIdentityPerMinute,
			"api_requests_per_minute":            item.APIRequestsPerMinute,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) getEffectivePolicy(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	item, err := s.policies.GetEffective(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createAPIKey(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")

	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	var input apikey.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Name = strings.TrimSpace(input.Name)
	if input.Name == "" {
		writeError(w, http.StatusBadRequest, "name is required")
		return
	}

	if input.Scopes == nil {
		input.Scopes = []string{}
	}

	item, err := s.apiKeys.Create(r.Context(), applicationID, input)
	if errors.Is(err, apikey.ErrApplicationNotFound) {
		writeError(w, http.StatusNotFound, "active application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	tenantID := item.TenantID
	appID := item.ApplicationID
	s.recordAudit(
		r,
		&tenantID,
		&appID,
		nil,
		"API_KEY_CREATED",
		map[string]any{
			"api_key_id": item.ID,
			"name":       item.Name,
			"prefix":     item.Prefix,
			"scopes":     item.Scopes,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listAPIKeys(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")

	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	items, err := s.apiKeys.ListByApplication(r.Context(), applicationID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
	})
}

func (s *Server) revokeAPIKey(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "apiKeyID")

	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid API key id")
		return
	}

	item, err := s.apiKeys.Revoke(r.Context(), id)
	if errors.Is(err, apikey.ErrInvalidAPIKey) {
		writeError(w, http.StatusNotFound, "API key not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	tenantID := item.TenantID
	applicationID := item.ApplicationID
	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"API_KEY_REVOKED",
		map[string]any{
			"api_key_id": item.ID,
			"prefix":     item.Prefix,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createIdentity(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	var input identity.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input, err := identity.NormalizeCreateInput(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.identities.Create(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		input,
	)
	if errors.Is(err, identity.ErrExternalIDConflict) {
		writeError(
			w,
			http.StatusConflict,
			"external_user_id is already mapped in this application",
		)
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := item.ID
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"IDENTITY_CREATED",
		map[string]any{
			"external_user_id": item.ExternalUserID,
			"status":           item.Status,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"IDENTITY_CREATED",
		"INFO",
		map[string]any{
			"external_user_id": item.ExternalUserID,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listOrLookupIdentities(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	externalUserID := strings.TrimSpace(
		r.URL.Query().Get("external_user_id"),
	)

	if externalUserID != "" {
		item, err := s.identities.GetByExternalUserID(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			externalUserID,
		)
		if errors.Is(err, identity.ErrNotFound) {
			writeError(w, http.StatusNotFound, "identity not found")
			return
		}
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}

		writeJSON(w, http.StatusOK, item)
		return
	}

	status := strings.TrimSpace(r.URL.Query().Get("status"))
	if status != "" {
		normalizedStatus, err := identity.NormalizeStatus(status)
		if err != nil {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}
		status = normalizedStatus
	}

	limit, err := queryInt(r, "limit", 50, 1, 200)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	offset, err := queryInt(r, "offset", 0, 0, 1000000)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	items, err := s.identities.List(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		status,
		limit,
		offset,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  limit,
		"offset": offset,
	})
}

func (s *Server) getIdentity(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "identityID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	item, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateIdentityStatus(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "identityID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	var input identity.StatusInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	status, err := identity.NormalizeStatus(input.Status)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.identities.UpdateStatus(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		status,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := item.ID
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"IDENTITY_STATUS_CHANGED",
		map[string]any{
			"status": item.Status,
		},
	)

	severity := "INFO"
	if item.Status != identity.StatusActive {
		severity = "WARNING"
	}

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"IDENTITY_STATUS_CHANGED",
		severity,
		map[string]any{
			"status": item.Status,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listIdentityFactors(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "identityID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	items, exists, err := s.factors.ListForIdentity(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if !exists {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}

	identityID := id
	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"FACTOR_INVENTORY_ACCESSED",
		"INFO",
		map[string]any{
			"factor_count": len(items),
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"identity_id": id,
		"items":       items,
	})
}

func (s *Server) generateRecoveryCodes(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	identityItem, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE before generating recovery codes",
		)
		return
	}

	var input recoveryfactor.GenerateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, err := s.recovery.Generate(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
		input,
	)
	switch {
	case errors.Is(err, recoveryfactor.ErrAlreadyExists):
		writeError(
			w,
			http.StatusConflict,
			"an active recovery-code factor already exists; regenerate it instead",
		)
		return
	case errors.Is(err, recoveryfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "active identity not found")
		return
	case err != nil:
		if strings.Contains(err.Error(), "count must be") ||
			strings.Contains(err.Error(), "label must be") {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"RECOVERY_CODES_GENERATED",
		map[string]any{
			"factor_id": result.Factor.ID,
			"count":     result.Factor.CodeCount,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"RECOVERY_CODES_GENERATED",
		"INFO",
		map[string]any{
			"factor_id": result.Factor.ID,
			"count":     result.Factor.CodeCount,
		},
	)

	// Plaintext recovery codes are intentionally returned exactly once.
	// They are never stored in plaintext and must never be logged.
	writeJSON(w, http.StatusCreated, result)
}

func (s *Server) regenerateRecoveryCodes(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	var input struct {
		Count int `json:"count,omitempty"`
	}

	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, err := s.recovery.Regenerate(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		factorID,
		input.Count,
	)
	switch {
	case errors.Is(err, recoveryfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "recovery factor not found")
		return
	case errors.Is(err, recoveryfactor.ErrInvalidState):
		writeError(w, http.StatusConflict, "recovery factor is not active")
		return
	case err != nil:
		if strings.Contains(err.Error(), "count must be") {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := result.Factor.IdentityID

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"RECOVERY_CODES_REGENERATED",
		map[string]any{
			"factor_id": result.Factor.ID,
			"count":     result.Factor.CodeCount,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"RECOVERY_CODES_REGENERATED",
		"WARNING",
		map[string]any{
			"factor_id": result.Factor.ID,
			"count":     result.Factor.CodeCount,
		},
	)

	// Old unused codes have been revoked. New plaintext codes are returned once.
	writeJSON(w, http.StatusOK, result)
}

func (s *Server) getRecoveryStatus(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	factor, err := s.recovery.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		factorID,
	)
	if errors.Is(err, recoveryfactor.ErrNotFound) {
		writeError(w, http.StatusNotFound, "recovery factor not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, factor)
}

func (s *Server) verifyRecoveryChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	challengeID := chi.URLParam(r, "challengeID")
	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	challengeItem, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if challengeItem.Status != challenge.StatusPending {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}

	if challengeItem.Method != challenge.MethodRecovery {
		writeError(
			w,
			http.StatusConflict,
			"challenge method is not RECOVERY",
		)
		return
	}

	if challengeItem.IdentityID == nil {
		writeError(
			w,
			http.StatusConflict,
			"challenge has no resolved identity",
		)
		return
	}

	identityID := *challengeItem.IdentityID

	identityItem, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE to verify a challenge",
		)
		return
	}

	var input recoveryfactor.VerifyInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.FactorID = strings.TrimSpace(input.FactorID)
	if !validUUID(input.FactorID) {
		writeError(w, http.StatusBadRequest, "invalid factor_id")
		return
	}

	factor, verifyErr := s.recovery.Consume(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		input.FactorID,
		identityID,
		challengeID,
		input.Code,
	)

	if errors.Is(verifyErr, recoveryfactor.ErrInvalidCode) {
		updated, attemptErr := s.challenges.RecordFailedAttempt(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			challengeID,
			clientIP(r),
			requestIDFromContext(r.Context()),
			r.UserAgent(),
			"INVALID_RECOVERY_CODE",
			map[string]any{
				"factor_id": input.FactorID,
			},
		)
		if errors.Is(attemptErr, challenge.ErrNotPending) {
			writeError(w, http.StatusConflict, "challenge is no longer pending")
			return
		}
		if attemptErr != nil {
			writeError(w, http.StatusInternalServerError, attemptErr.Error())
			return
		}

		eventType := "RECOVERY_CHALLENGE_FAILED"
		severity := "WARNING"

		if updated.Status == challenge.StatusDenied {
			eventType = "RECOVERY_CHALLENGE_DENIED"
			severity = "HIGH"
		}

		s.recordAudit(
			r,
			&principal.TenantID,
			&principal.ApplicationID,
			&identityID,
			eventType,
			map[string]any{
				"challenge_id":  updated.ID,
				"factor_id":     input.FactorID,
				"attempt_count": updated.AttemptCount,
				"status":        updated.Status,
			},
		)

		s.recordSecurityEvent(
			r,
			principal,
			&identityID,
			eventType,
			severity,
			map[string]any{
				"challenge_id":  updated.ID,
				"factor_id":     input.FactorID,
				"attempt_count": updated.AttemptCount,
				"status":        updated.Status,
			},
		)

		writeJSON(w, http.StatusUnauthorized, map[string]any{
			"verified":  false,
			"challenge": updated,
			"error": map[string]any{
				"message": "recovery-code verification failed",
			},
		})
		return
	}

	switch {
	case errors.Is(verifyErr, recoveryfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "recovery factor not found")
		return
	case errors.Is(verifyErr, recoveryfactor.ErrFactorMismatch):
		writeError(
			w,
			http.StatusConflict,
			"recovery factor does not belong to the challenge identity",
		)
		return
	case errors.Is(verifyErr, recoveryfactor.ErrInvalidState):
		writeError(w, http.StatusConflict, "recovery factor is not active")
		return
	case verifyErr != nil:
		writeError(w, http.StatusInternalServerError, verifyErr.Error())
		return
	}

	approved, err := s.challenges.ApproveSuccessfulAttempt(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
		"RECOVERY_CODE_VERIFIED",
		map[string]any{
			"factor_id": factor.ID,
		},
	)
	if errors.Is(err, challenge.ErrNotPending) {
		s.recordSecurityEvent(
			r,
			principal,
			&identityID,
			"RECOVERY_CODE_CONSUMED_WITHOUT_APPROVAL",
			"HIGH",
			map[string]any{
				"challenge_id": challengeID,
				"factor_id":    factor.ID,
			},
		)

		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"CHALLENGE_APPROVED_RECOVERY",
		map[string]any{
			"challenge_id": approved.ID,
			"factor_id":    factor.ID,
			"remaining":    factor.Remaining,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"CHALLENGE_APPROVED_RECOVERY",
		"WARNING",
		map[string]any{
			"challenge_id": approved.ID,
			"factor_id":    factor.ID,
			"remaining":    factor.Remaining,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"verified":  true,
		"challenge": approved,
		"factor":    factor,
	})
}

func (s *Server) enrollTOTP(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	identityItem, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE before enrolling TOTP",
		)
		return
	}

	var input totpfactor.EnrollInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	enrollment, err := s.totp.Enroll(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityItem,
		input.Label,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"TOTP_ENROLLMENT_STARTED",
		map[string]any{
			"factor_id": enrollment.Factor.ID,
			"label":     enrollment.Factor.Label,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"TOTP_ENROLLMENT_STARTED",
		"INFO",
		map[string]any{
			"factor_id": enrollment.Factor.ID,
		},
	)

	// provisioning_uri, QR code, and manual_entry_key contain the enrollment
	// secret and are intentionally returned only in this creation response.
	writeJSON(w, http.StatusCreated, enrollment)
}

func (s *Server) activateTOTP(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	var input totpfactor.ActivateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	factor, err := s.totp.Activate(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		factorID,
		input.Code,
		time.Now().UTC(),
	)
	switch {
	case errors.Is(err, totpfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "TOTP factor not found")
		return
	case errors.Is(err, totpfactor.ErrEnrollmentExpired):
		writeError(w, http.StatusGone, "TOTP enrollment has expired")
		return
	case errors.Is(err, totpfactor.ErrInvalidCode):
		writeError(w, http.StatusUnauthorized, "invalid TOTP code")
		return
	case errors.Is(err, totpfactor.ErrInvalidState):
		writeError(w, http.StatusConflict, "TOTP factor cannot be activated")
		return
	case err != nil:
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := factor.IdentityID

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"TOTP_FACTOR_ACTIVATED",
		map[string]any{
			"factor_id": factor.ID,
			"label":     factor.Label,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"TOTP_FACTOR_ACTIVATED",
		"INFO",
		map[string]any{
			"factor_id": factor.ID,
		},
	)

	writeJSON(w, http.StatusOK, factor)
}

func (s *Server) verifyTOTPChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	challengeID := chi.URLParam(r, "challengeID")
	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	challengeItem, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if challengeItem.Status != challenge.StatusPending {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}

	if challengeItem.Method != challenge.MethodTOTP {
		writeError(
			w,
			http.StatusConflict,
			"challenge method is not TOTP",
		)
		return
	}

	if challengeItem.IdentityID == nil {
		writeError(
			w,
			http.StatusConflict,
			"challenge has no resolved identity",
		)
		return
	}

	identityID := *challengeItem.IdentityID

	identityItem, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE to verify a challenge",
		)
		return
	}

	var input totpfactor.VerifyInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.FactorID = strings.TrimSpace(input.FactorID)
	if !validUUID(input.FactorID) {
		writeError(w, http.StatusBadRequest, "invalid factor_id")
		return
	}

	factor, verifyErr := s.totp.Verify(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		input.FactorID,
		identityID,
		input.Code,
		time.Now().UTC(),
	)

	if errors.Is(verifyErr, totpfactor.ErrInvalidCode) ||
		errors.Is(verifyErr, totpfactor.ErrReplay) {
		reason := "INVALID_TOTP"
		if errors.Is(verifyErr, totpfactor.ErrReplay) {
			reason = "TOTP_REPLAY"
		}

		updated, attemptErr := s.challenges.RecordFailedAttempt(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			challengeID,
			clientIP(r),
			requestIDFromContext(r.Context()),
			r.UserAgent(),
			reason,
			map[string]any{
				"factor_id": input.FactorID,
			},
		)
		if errors.Is(attemptErr, challenge.ErrNotPending) {
			writeError(w, http.StatusConflict, "challenge is no longer pending")
			return
		}
		if attemptErr != nil {
			writeError(w, http.StatusInternalServerError, attemptErr.Error())
			return
		}

		eventType := "TOTP_CHALLENGE_FAILED"
		severity := "WARNING"
		if updated.Status == challenge.StatusDenied {
			eventType = "TOTP_CHALLENGE_DENIED"
			severity = "HIGH"
		}

		s.recordAudit(
			r,
			&principal.TenantID,
			&principal.ApplicationID,
			&identityID,
			eventType,
			map[string]any{
				"challenge_id":  updated.ID,
				"factor_id":     input.FactorID,
				"attempt_count": updated.AttemptCount,
				"status":        updated.Status,
				"reason":        reason,
			},
		)

		s.recordSecurityEvent(
			r,
			principal,
			&identityID,
			eventType,
			severity,
			map[string]any{
				"challenge_id":  updated.ID,
				"factor_id":     input.FactorID,
				"attempt_count": updated.AttemptCount,
				"status":        updated.Status,
				"reason":        reason,
			},
		)

		writeJSON(w, http.StatusUnauthorized, map[string]any{
			"verified":  false,
			"challenge": updated,
			"error": map[string]any{
				"message": "TOTP verification failed",
			},
		})
		return
	}

	switch {
	case errors.Is(verifyErr, totpfactor.ErrNotFound):
		writeError(w, http.StatusNotFound, "TOTP factor not found")
		return
	case errors.Is(verifyErr, totpfactor.ErrFactorMismatch):
		writeError(
			w,
			http.StatusConflict,
			"TOTP factor does not belong to the challenge identity",
		)
		return
	case errors.Is(verifyErr, totpfactor.ErrInvalidState):
		writeError(w, http.StatusConflict, "TOTP factor is not active")
		return
	case verifyErr != nil:
		writeError(w, http.StatusInternalServerError, verifyErr.Error())
		return
	}

	approved, err := s.challenges.ApproveSuccessfulAttempt(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
		"TOTP_VERIFIED",
		map[string]any{
			"factor_id": factor.ID,
		},
	)
	if errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"CHALLENGE_APPROVED_TOTP",
		map[string]any{
			"challenge_id": approved.ID,
			"factor_id":    factor.ID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"CHALLENGE_APPROVED_TOTP",
		"INFO",
		map[string]any{
			"challenge_id": approved.ID,
			"factor_id":    factor.ID,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"verified":  true,
		"challenge": approved,
		"factor":    factor,
	})
}

func (s *Server) startDeviceRegistration(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}
	identityItem, err := s.identities.Get(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	if identityItem.Status != identity.StatusActive {
		writeError(w, http.StatusConflict, "identity must be ACTIVE before registering a device")
		return
	}
	var input device.RegistrationStartInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	input, err = device.NormalizeRegistrationStart(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	registration, err := s.devices.StartRegistration(r.Context(), principal.TenantID, principal.ApplicationID, identityID, input)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	s.recordAudit(r, &principal.TenantID, &principal.ApplicationID, &identityID, "DEVICE_REGISTRATION_STARTED", map[string]any{"registration_id": registration.ID, "platform": registration.Platform})
	s.recordSecurityEvent(r, principal, &identityID, "DEVICE_REGISTRATION_STARTED", "INFO", map[string]any{"registration_id": registration.ID, "platform": registration.Platform})
	writeJSON(w, http.StatusCreated, registration)
}

func (s *Server) completeDeviceRegistration(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	registrationID := chi.URLParam(r, "registrationID")
	if !validUUID(registrationID) {
		writeError(w, http.StatusBadRequest, "invalid registration id")
		return
	}
	var input device.RegistrationCompleteInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	input.Signature = strings.TrimSpace(input.Signature)
	if input.Signature == "" {
		writeError(w, http.StatusBadRequest, "signature is required")
		return
	}
	item, err := s.devices.CompleteRegistration(r.Context(), principal.TenantID, principal.ApplicationID, registrationID, input)
	if errors.Is(err, device.ErrRegistrationNotFound) {
		writeError(w, http.StatusNotFound, "device registration not found or expired")
		return
	}
	if errors.Is(err, device.ErrInvalidProof) {
		writeError(w, http.StatusUnauthorized, "invalid device proof of possession")
		return
	}
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}
	identityID := item.IdentityID
	s.recordAudit(r, &principal.TenantID, &principal.ApplicationID, &identityID, "DEVICE_REGISTERED", map[string]any{"device_id": item.ID, "platform": item.Platform, "key_thumbprint": item.KeyThumbprint})
	s.recordSecurityEvent(r, principal, &identityID, "DEVICE_REGISTERED", "INFO", map[string]any{"device_id": item.ID, "platform": item.Platform, "key_thumbprint": item.KeyThumbprint})
	writeJSON(w, http.StatusCreated, map[string]any{"device": item, "status": device.Status(item)})
}

func (s *Server) listDevices(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}
	if _, err := s.identities.Get(r.Context(), principal.TenantID, principal.ApplicationID, identityID); errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	} else if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	items, err := s.devices.List(r.Context(), principal.TenantID, principal.ApplicationID, identityID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"identity_id": identityID, "items": items})
}

func (s *Server) getDevice(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	id := chi.URLParam(r, "deviceID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid device id")
		return
	}
	item, err := s.devices.Get(r.Context(), principal.TenantID, principal.ApplicationID, id)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"device": item, "status": device.Status(item)})
}

func (s *Server) trustDevice(w http.ResponseWriter, r *http.Request)   { s.setDeviceTrust(w, r, true) }
func (s *Server) untrustDevice(w http.ResponseWriter, r *http.Request) { s.setDeviceTrust(w, r, false) }

func (s *Server) setDeviceTrust(w http.ResponseWriter, r *http.Request, trusted bool) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	id := chi.URLParam(r, "deviceID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid device id")
		return
	}
	item, err := s.devices.SetTrusted(r.Context(), principal.TenantID, principal.ApplicationID, id, trusted)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if errors.Is(err, device.ErrRevoked) {
		writeError(w, http.StatusConflict, "revoked device cannot be trusted or untrusted")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	identityID := item.IdentityID
	event := "DEVICE_UNTRUSTED"
	if trusted {
		event = "DEVICE_TRUSTED"
	}
	s.recordAudit(r, &principal.TenantID, &principal.ApplicationID, &identityID, event, map[string]any{"device_id": item.ID})
	s.recordSecurityEvent(r, principal, &identityID, event, "INFO", map[string]any{"device_id": item.ID})
	writeJSON(w, http.StatusOK, map[string]any{"device": item, "status": device.Status(item)})
}

func (s *Server) revokeDevice(w http.ResponseWriter, r *http.Request) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}
	id := chi.URLParam(r, "deviceID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid device id")
		return
	}
	item, err := s.devices.Revoke(r.Context(), principal.TenantID, principal.ApplicationID, id)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	identityID := item.IdentityID
	s.recordAudit(r, &principal.TenantID, &principal.ApplicationID, &identityID, "DEVICE_REVOKED", map[string]any{"device_id": item.ID})
	s.recordSecurityEvent(r, principal, &identityID, "DEVICE_REVOKED", "WARNING", map[string]any{"device_id": item.ID})
	writeJSON(w, http.StatusOK, map[string]any{"device": item, "status": device.Status(item)})
}

func (s *Server) beginPasskeyRegistration(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	var input passkeyauth.BeginRegistrationInput
	if r.ContentLength != 0 {
		if err := decodeJSON(r, &input); err != nil {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}
	}

	result, err := s.passkeys.BeginRegistration(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
		input.Label,
	)
	if errors.Is(err, passkeyauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if errors.Is(err, passkeyauth.ErrInvalidState) {
		writeError(w, http.StatusConflict, "identity must be ACTIVE")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"PASSKEY_REGISTRATION_STARTED",
		map[string]any{
			"ceremony_id": result.CeremonyID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"PASSKEY_REGISTRATION_STARTED",
		"INFO",
		map[string]any{
			"ceremony_id": result.CeremonyID,
		},
	)

	writeJSON(w, http.StatusOK, result)
}

func (s *Server) finishPasskeyRegistration(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	ceremonyID := chi.URLParam(r, "ceremonyID")
	if !validUUID(ceremonyID) {
		writeError(w, http.StatusBadRequest, "invalid ceremony id")
		return
	}

	result, err := s.passkeys.FinishRegistration(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		ceremonyID,
		r,
	)
	if errors.Is(err, passkeyauth.ErrCeremonyNotFound) {
		writeError(w, http.StatusNotFound, "passkey ceremony not found or expired")
		return
	}
	if errors.Is(err, passkeyauth.ErrWrongCeremony) {
		writeError(w, http.StatusConflict, "passkey ceremony type mismatch")
		return
	}
	if errors.Is(err, passkeyauth.ErrAlreadyExists) {
		writeError(w, http.StatusConflict, "passkey credential already registered")
		return
	}
	if errors.Is(err, passkeyauth.ErrInvalidState) {
		writeError(w, http.StatusConflict, "identity is not active")
		return
	}
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	identityID := result.Credential.IdentityID
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"PASSKEY_REGISTERED",
		map[string]any{
			"factor_id":     result.Credential.FactorID,
			"credential_id": result.Credential.CredentialID,
			"rp_id":         result.Credential.RPID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"PASSKEY_REGISTERED",
		"INFO",
		map[string]any{
			"factor_id": result.Credential.FactorID,
			"rp_id":     result.Credential.RPID,
		},
	)

	writeJSON(w, http.StatusCreated, result)
}

func (s *Server) listPasskeys(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	items, err := s.passkeys.List(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, passkeyauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if errors.Is(err, passkeyauth.ErrInvalidState) {
		writeError(w, http.StatusConflict, "identity must be ACTIVE")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"identity_id": identityID,
		"items":       items,
	})
}

func (s *Server) getPasskey(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	item, err := s.passkeys.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		factorID,
	)
	if errors.Is(err, passkeyauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "passkey not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) revokePasskey(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	factorID := chi.URLParam(r, "factorID")
	if !validUUID(factorID) {
		writeError(w, http.StatusBadRequest, "invalid factor id")
		return
	}

	item, err := s.passkeys.Revoke(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		factorID,
	)
	if errors.Is(err, passkeyauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "passkey not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := item.IdentityID
	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"PASSKEY_REVOKED",
		map[string]any{
			"factor_id": factorID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"PASSKEY_REVOKED",
		"WARNING",
		map[string]any{
			"factor_id": factorID,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) beginPasskeyAuthentication(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	challengeID := chi.URLParam(r, "challengeID")
	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	result, err := s.passkeys.BeginAuthentication(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if errors.Is(err, passkeyauth.ErrWrongChallenge) {
		writeError(w, http.StatusConflict, "challenge is not a pending PASSKEY challenge")
		return
	}
	if errors.Is(err, passkeyauth.ErrNoCredentials) {
		writeError(w, http.StatusConflict, "identity has no active passkeys")
		return
	}
	if errors.Is(err, passkeyauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if errors.Is(err, passkeyauth.ErrInvalidState) {
		writeError(w, http.StatusConflict, "identity must be ACTIVE")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	challengeItem, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
	)
	if err == nil && challengeItem.IdentityID != nil {
		s.recordSecurityEvent(
			r,
			principal,
			challengeItem.IdentityID,
			"PASSKEY_AUTHENTICATION_STARTED",
			"INFO",
			map[string]any{
				"challenge_id": challengeID,
				"ceremony_id":  result.CeremonyID,
			},
		)
	}

	writeJSON(w, http.StatusOK, result)
}

func (s *Server) finishPasskeyAuthentication(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	challengeID := chi.URLParam(r, "challengeID")
	ceremonyID := chi.URLParam(r, "ceremonyID")

	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}
	if !validUUID(ceremonyID) {
		writeError(w, http.StatusBadRequest, "invalid ceremony id")
		return
	}

	result, err := s.passkeys.FinishAuthentication(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
		ceremonyID,
		r,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
	)
	if errors.Is(err, passkeyauth.ErrCeremonyNotFound) {
		writeError(w, http.StatusNotFound, "passkey ceremony not found or expired")
		return
	}
	if errors.Is(err, passkeyauth.ErrWrongCeremony) ||
		errors.Is(err, passkeyauth.ErrWrongChallenge) ||
		errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "passkey challenge is no longer valid")
		return
	}
	if err != nil {
		if strings.Contains(err.Error(), "WebAuthn authentication") {
			writeError(w, http.StatusUnauthorized, "passkey verification failed")
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := result.Credential.IdentityID

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"CHALLENGE_APPROVED_PASSKEY",
		map[string]any{
			"challenge_id": challengeID,
			"factor_id":    result.Credential.FactorID,
			"ceremony_id":  ceremonyID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"CHALLENGE_APPROVED_PASSKEY",
		"INFO",
		map[string]any{
			"challenge_id":    challengeID,
			"factor_id":       result.Credential.FactorID,
			"backup_eligible": result.Credential.BackupEligible,
			"backup_state":    result.Credential.BackupState,
		},
	)

	writeJSON(w, http.StatusOK, result)
}

func (s *Server) startPushAuthentication(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	challengeID := chi.URLParam(r, "challengeID")
	if !validUUID(challengeID) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	var input pushauth.StartInput
	if r.ContentLength != 0 {
		if err := decodeJSON(r, &input); err != nil {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}
	}

	input.DeviceID = strings.TrimSpace(input.DeviceID)
	if input.DeviceID != "" && !validUUID(input.DeviceID) {
		writeError(w, http.StatusBadRequest, "invalid device_id")
		return
	}

	item, err := s.push.Start(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
		input,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if errors.Is(err, pushauth.ErrUntrustedDevice) {
		writeError(w, http.StatusConflict, "a trusted device is required")
		return
	}
	if errors.Is(err, pushauth.ErrChallengeNotPush) {
		writeError(w, http.StatusConflict, "challenge method must be PUSH")
		return
	}
	if errors.Is(err, pushauth.ErrAlreadyStarted) {
		writeError(w, http.StatusConflict, "push authentication already started for this challenge")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	ch, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		challengeID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var identityID *string
	if ch.IdentityID != nil {
		identityID = ch.IdentityID
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		identityID,
		"PUSH_AUTHENTICATION_STARTED",
		map[string]any{
			"challenge_id":    challengeID,
			"push_request_id": item.PushRequestID,
			"device_id":       item.DeviceID,
			"expires_at":      item.ExpiresAt,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		identityID,
		"PUSH_AUTHENTICATION_STARTED",
		"INFO",
		map[string]any{
			"challenge_id":    challengeID,
			"push_request_id": item.PushRequestID,
			"device_id":       item.DeviceID,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listPendingPushRequests(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	deviceID := chi.URLParam(r, "deviceID")
	if !validUUID(deviceID) {
		writeError(w, http.StatusBadRequest, "invalid device id")
		return
	}

	items, err := s.push.PendingForDevice(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		deviceID,
	)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if errors.Is(err, pushauth.ErrUntrustedDevice) {
		writeError(w, http.StatusConflict, "device is not trusted")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"device_id": deviceID,
		"items":     items,
	})
}

func (s *Server) getPushRequest(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "pushRequestID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid push request id")
		return
	}

	item, err := s.push.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if errors.Is(err, pushauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "push request not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) respondToPushRequest(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "pushRequestID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid push request id")
		return
	}

	var input pushauth.RespondInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, ch, err := s.push.Respond(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		input,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
	)
	if errors.Is(err, pushauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "push request not found")
		return
	}
	if errors.Is(err, pushauth.ErrNotPending) ||
		errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "push request is no longer pending")
		return
	}
	if errors.Is(err, pushauth.ErrUntrustedDevice) ||
		errors.Is(err, device.ErrRevoked) {
		writeError(w, http.StatusConflict, "device is not trusted")
		return
	}
	if errors.Is(err, pushauth.ErrNumberMismatch) {
		s.recordSecurityEvent(
			r,
			principal,
			nil,
			"PUSH_NUMBER_MATCH_FAILED",
			"WARNING",
			map[string]any{
				"push_request_id": id,
			},
		)
		writeError(w, http.StatusUnauthorized, "number match failed")
		return
	}
	if errors.Is(err, device.ErrInvalidProof) {
		s.recordSecurityEvent(
			r,
			principal,
			nil,
			"PUSH_SIGNATURE_INVALID",
			"HIGH",
			map[string]any{
				"push_request_id": id,
			},
		)
		writeError(w, http.StatusUnauthorized, "invalid device signature")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var identityID *string
	if ch.IdentityID != nil {
		identityID = ch.IdentityID
	}

	eventType := "CHALLENGE_APPROVED_PUSH"
	severity := "INFO"
	if result.Decision == pushauth.DecisionDeny {
		eventType = "CHALLENGE_DENIED_PUSH"
		severity = "WARNING"
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		identityID,
		eventType,
		map[string]any{
			"challenge_id":    ch.ID,
			"push_request_id": result.PushRequest.ID,
			"device_id":       result.PushRequest.DeviceID,
			"decision":        result.Decision,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		identityID,
		eventType,
		severity,
		map[string]any{
			"challenge_id":    ch.ID,
			"push_request_id": result.PushRequest.ID,
			"device_id":       result.PushRequest.DeviceID,
			"decision":        result.Decision,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"verified":     result.Verified,
		"decision":     result.Decision,
		"push_request": result.PushRequest,
		"challenge":    ch,
	})
}

func (s *Server) createChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	var input challenge.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input, err := challenge.NormalizeCreateInput(input)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	if input.Method == challenge.MethodEmail &&
		input.Purpose != challenge.PurposeLogin {
		writeError(
			w,
			http.StatusBadRequest,
			"EMAIL challenges are limited to LOGIN",
		)
		return
	}

	if input.Method == challenge.MethodSMS &&
		input.Purpose != challenge.PurposeLogin {
		writeError(
			w,
			http.StatusBadRequest,
			"SMS challenges are limited to LOGIN",
		)
		return
	}

	if input.Method == challenge.MethodRecovery &&
		input.Purpose != challenge.PurposeLogin &&
		input.Purpose != challenge.PurposePasswordChange {
		writeError(
			w,
			http.StatusBadRequest,
			"RECOVERY challenges are limited to LOGIN and PASSWORD_CHANGE",
		)
		return
	}

	var identityItem identity.Identity

	if input.IdentityID != "" {
		if !validUUID(input.IdentityID) {
			writeError(w, http.StatusBadRequest, "invalid identity_id")
			return
		}

		identityItem, err = s.identities.Get(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			input.IdentityID,
		)
	} else {
		identityItem, err = s.identities.GetByExternalUserID(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			input.ExternalUserID,
		)
	}

	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE before creating a challenge",
		)
		return
	}

	if err := s.transactions.ValidateChallengeIntent(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityItem.ID,
		input.Purpose,
		input.Method,
		input.Metadata,
	); err != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"TRANSACTION_CHALLENGE_REJECTED",
			"HIGH",
			map[string]any{
				"purpose": input.Purpose,
				"method":  input.Method,
				"reason":  err.Error(),
			},
		)
		writeError(w, http.StatusForbidden, err.Error())
		return
	}

	authPolicy, err := s.policies.GetEffective(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if err := authPolicy.ValidateChallenge(input); err != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"CHALLENGE_BLOCKED_BY_POLICY",
			"WARNING",
			map[string]any{
				"method":  input.Method,
				"purpose": input.Purpose,
				"reason":  err.Error(),
			},
		)

		writeError(w, http.StatusForbidden, err.Error())
		return
	}

	challengeRate, err := s.rateLimiter.Allow(
		r.Context(),
		"challenge-create",
		[]string{
			principal.TenantID,
			principal.ApplicationID,
			identityItem.ID,
		},
		authPolicy.ChallengesPerIdentityPerMinute,
		time.Minute,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	setRateLimitHeaders(w, challengeRate)

	if !challengeRate.Allowed {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"CHALLENGE_RATE_LIMIT_EXCEEDED",
			"HIGH",
			map[string]any{
				"limit": challengeRate.Limit,
			},
		)

		writeJSON(w, http.StatusTooManyRequests, map[string]any{
			"error": map[string]any{
				"message":             "challenge creation rate limit exceeded",
				"retry_after_seconds": challengeRate.RetryAfter,
			},
		})
		return
	}

	deviceID, sessionID, geo, err := riskContextFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	blockedIndicator, err := s.secOps.MatchBlockingIndicator(
		r.Context(),
		secops.BlockCheckInput{
			TenantID:       principal.TenantID,
			ApplicationID:  principal.ApplicationID,
			IdentityID:     identityItem.ID,
			DeviceID:       deviceID,
			IPAddress:      clientIP(r),
			Email:          identityItem.Email,
			ExternalUserID: identityItem.ExternalUserID,
		},
	)
	if err != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"SECOPS_INDICATOR_CHECK_FAILED",
			"HIGH",
			map[string]any{"reason": err.Error()},
		)
		writeError(
			w,
			http.StatusServiceUnavailable,
			"security indicator check unavailable",
		)
		return
	}
	if blockedIndicator != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"SECOPS_IOC_BLOCKED",
			"CRITICAL",
			map[string]any{
				"indicator_id":   blockedIndicator.ID,
				"indicator_type": blockedIndicator.IndicatorType,
				"label":          blockedIndicator.Label,
			},
		)
		writeJSON(w, http.StatusForbidden, map[string]any{
			"error": map[string]any{
				"message":        "authentication blocked by security operations indicator",
				"indicator_id":   blockedIndicator.ID,
				"indicator_type": blockedIndicator.IndicatorType,
			},
		})
		return
	}

	riskAssessment, err := s.risk.Assess(
		r.Context(),
		risk.AssessmentInput{
			TenantID:      principal.TenantID,
			ApplicationID: principal.ApplicationID,
			IdentityID:    identityItem.ID,
			Method:        input.Method,
			Purpose:       input.Purpose,
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			DeviceID:      deviceID,
			SessionID:     sessionID,
			Geo:           geo,
			Metadata: map[string]any{
				"request_id": requestIDFromContext(r.Context()),
				"api_key_id": principal.APIKeyID,
			},
		},
	)
	if err != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"RISK_ENGINE_FAILURE",
			"HIGH",
			map[string]any{
				"reason": err.Error(),
			},
		)
		writeError(
			w,
			http.StatusServiceUnavailable,
			"adaptive risk assessment unavailable",
		)
		return
	}

	if riskAssessment.Decision == risk.DecisionBlock {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"RISK_CHALLENGE_BLOCKED",
			"CRITICAL",
			map[string]any{
				"risk_assessment_id": riskAssessment.ID,
				"score":              riskAssessment.Score,
				"level":              riskAssessment.Level,
				"signals":            riskMetadataForChallenge(riskAssessment)["signals"],
			},
		)

		riskBlockResponse(
			w,
			"authentication request blocked by adaptive risk controls",
			riskAssessment,
		)
		return
	}

	if riskAssessment.Decision == risk.DecisionStepUp &&
		!riskAssessment.MethodSatisfiesStepUp(input.Method) {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"RISK_STEP_UP_REQUIRED",
			"HIGH",
			map[string]any{
				"risk_assessment_id": riskAssessment.ID,
				"score":              riskAssessment.Score,
				"level":              riskAssessment.Level,
				"requested_method":   input.Method,
				"required_methods":   riskAssessment.RequiredMethods,
			},
		)

		riskBlockResponse(
			w,
			"stronger authentication required; use one of: "+
				methodNames(riskAssessment.RequiredMethods),
			riskAssessment,
		)
		return
	}

	if riskAssessment.Decision == risk.DecisionStepUp {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"RISK_STEP_UP_SATISFIED",
			"HIGH",
			map[string]any{
				"risk_assessment_id": riskAssessment.ID,
				"score":              riskAssessment.Score,
				"level":              riskAssessment.Level,
				"method":             input.Method,
			},
		)
	}

	conditionalEvaluation, err := s.conditionalAccess.Evaluate(
		r.Context(),
		conditionalaccess.EvaluationInput{
			TenantID:             principal.TenantID,
			ApplicationID:        principal.ApplicationID,
			IdentityID:           identityItem.ID,
			ExternalUserID:       identityItem.ExternalUserID,
			Method:               string(input.Method),
			Purpose:              string(input.Purpose),
			IPAddress:            clientIP(r),
			DeviceID:             deviceID,
			Country:              countryHeader(r),
			FederationProviderID: federationProviderHeader(r),
			RiskScore:            riskAssessment.Score,
			RiskLevel:            string(riskAssessment.Level),
			RiskDecision:         string(riskAssessment.Decision),
		},
	)
	if err != nil {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"CONDITIONAL_ACCESS_ENGINE_FAILURE",
			"HIGH",
			map[string]any{"reason": err.Error()},
		)
		writeError(
			w,
			http.StatusServiceUnavailable,
			"conditional access evaluation unavailable",
		)
		return
	}

	if conditionalEvaluation.Decision == conditionalaccess.DecisionBlock {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"CONDITIONAL_ACCESS_BLOCKED",
			"CRITICAL",
			conditionalAccessMetadata(conditionalEvaluation),
		)
		writeJSON(w, http.StatusForbidden, map[string]any{
			"error": map[string]any{
				"message":            "authentication blocked by conditional access",
				"conditional_access": conditionalEvaluation,
			},
		})
		return
	}

	if conditionalEvaluation.Decision == conditionalaccess.DecisionStepUp {
		s.recordSecurityEvent(
			r,
			principal,
			&identityItem.ID,
			"CONDITIONAL_ACCESS_STEP_UP_REQUIRED",
			"HIGH",
			conditionalAccessMetadata(conditionalEvaluation),
		)
		writeJSON(w, http.StatusForbidden, map[string]any{
			"error": map[string]any{
				"message":            "stronger authentication required by conditional access",
				"conditional_access": conditionalEvaluation,
			},
		})
		return
	}

	if input.Metadata == nil {
		input.Metadata = map[string]any{}
	}
	input.Metadata["risk"] = riskMetadataForChallenge(riskAssessment)
	input.Metadata["conditional_access"] = conditionalAccessMetadata(
		conditionalEvaluation,
	)

	item, err := s.challenges.Create(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityItem.ID,
		identityItem.ExternalUserID,
		input,
		clientIP(r),
		r.UserAgent(),
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if err := s.risk.BindChallenge(
		r.Context(),
		riskAssessment,
		item.ID,
	); err != nil {
		_, _ = s.challenges.Cancel(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
			item.ID,
			"RISK_ASSESSMENT_BIND_FAILED",
		)
		writeError(
			w,
			http.StatusInternalServerError,
			"could not bind adaptive risk assessment to challenge",
		)
		return
	}

	identityID := identityItem.ID

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"CHALLENGE_CREATED",
		map[string]any{
			"challenge_id":       item.ID,
			"purpose":            item.Purpose,
			"method":             item.Method,
			"expires_at":         item.ExpiresAt,
			"risk_assessment_id": riskAssessment.ID,
			"risk_score":         riskAssessment.Score,
			"risk_level":         riskAssessment.Level,
			"risk_decision":      riskAssessment.Decision,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"CHALLENGE_CREATED",
		"INFO",
		map[string]any{
			"challenge_id":       item.ID,
			"purpose":            item.Purpose,
			"method":             item.Method,
			"risk_assessment_id": riskAssessment.ID,
			"risk_score":         riskAssessment.Score,
			"risk_level":         riskAssessment.Level,
			"risk_decision":      riskAssessment.Decision,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) getChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "challengeID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	item, err := s.challenges.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	if item.Status == challenge.StatusExpired {
		var identityID *string
		if item.IdentityID != nil {
			identityID = item.IdentityID
		}

		s.recordSecurityEvent(
			r,
			principal,
			identityID,
			"CHALLENGE_EXPIRED",
			"INFO",
			map[string]any{
				"challenge_id": item.ID,
			},
		)
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) cancelChallenge(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "challengeID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	item, err := s.challenges.Cancel(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		"CLIENT_CANCELLED",
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var identityID *string
	if item.IdentityID != nil {
		identityID = item.IdentityID
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		identityID,
		"CHALLENGE_CANCELLED",
		map[string]any{
			"challenge_id": item.ID,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		identityID,
		"CHALLENGE_CANCELLED",
		"INFO",
		map[string]any{
			"challenge_id": item.ID,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) recordFailedChallengeAttempt(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "challengeID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	var input struct {
		Reason   string         `json:"reason,omitempty"`
		Metadata map[string]any `json:"metadata,omitempty"`
	}

	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	input.Reason = strings.ToUpper(strings.TrimSpace(input.Reason))
	if input.Reason == "" {
		input.Reason = "VERIFICATION_FAILED"
	}
	if len(input.Reason) > 100 {
		writeError(w, http.StatusBadRequest, "reason must be 100 characters or fewer")
		return
	}
	if input.Metadata == nil {
		input.Metadata = map[string]any{}
	}

	item, err := s.challenges.RecordFailedAttempt(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
		input.Reason,
		input.Metadata,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "challenge is no longer pending")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var identityID *string
	if item.IdentityID != nil {
		identityID = item.IdentityID
	}

	eventType := "CHALLENGE_FAILED_ATTEMPT"
	severity := "WARNING"

	if item.Status == challenge.StatusDenied {
		eventType = "CHALLENGE_DENIED_MAX_ATTEMPTS"
		severity = "HIGH"
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		identityID,
		eventType,
		map[string]any{
			"challenge_id":  item.ID,
			"attempt_count": item.AttemptCount,
			"max_attempts":  item.MaxAttempts,
			"status":        item.Status,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		identityID,
		eventType,
		severity,
		map[string]any{
			"challenge_id":  item.ID,
			"attempt_count": item.AttemptCount,
			"max_attempts":  item.MaxAttempts,
			"status":        item.Status,
			"reason":        input.Reason,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listChallengeAttempts(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "challengeID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid challenge id")
		return
	}

	items, err := s.challenges.ListAttempts(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if errors.Is(err, challenge.ErrNotFound) {
		writeError(w, http.StatusNotFound, "challenge not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"challenge_id": id,
		"items":        items,
	})
}

func (s *Server) listAdminAuditEvents(
	w http.ResponseWriter,
	r *http.Request,
) {
	query, err := auditQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	items, err := s.audit.List(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) getAdminAuditEvent(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "auditID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid audit id")
		return
	}

	item, err := s.audit.Get(r.Context(), id, "", "")
	if errors.Is(err, pgx.ErrNoRows) {
		writeError(w, http.StatusNotFound, "audit event not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) verifyTenantAuditChain(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID := chi.URLParam(r, "tenantID")
	if !validUUID(tenantID) {
		writeError(w, http.StatusBadRequest, "invalid tenant id")
		return
	}

	if _, err := s.tenants.Get(r.Context(), tenantID); err != nil {
		if errors.Is(err, tenant.ErrNotFound) {
			writeError(w, http.StatusNotFound, "tenant not found")
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	result, err := s.audit.VerifyTenantChain(r.Context(), tenantID)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	status := http.StatusOK
	if !result.Valid {
		status = http.StatusConflict
	}

	writeJSON(w, status, result)
}

func (s *Server) listApplicationAuditEvents(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	query, err := auditQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	query.TenantID = principal.TenantID
	query.ApplicationID = principal.ApplicationID

	items, err := s.audit.List(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) getApplicationAuditEvent(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "auditID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid audit id")
		return
	}

	item, err := s.audit.Get(
		r.Context(),
		id,
		principal.TenantID,
		principal.ApplicationID,
	)
	if errors.Is(err, pgx.ErrNoRows) {
		writeError(w, http.StatusNotFound, "audit event not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminSecurityEvents(
	w http.ResponseWriter,
	r *http.Request,
) {
	query, err := securityEventQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	items, err := s.securityEvent.List(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) adminSecurityEventSummary(
	w http.ResponseWriter,
	r *http.Request,
) {
	query, err := securityEventQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	summary, err := s.securityEvent.Summary(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, summary)
}

func (s *Server) getAdminSecurityEvent(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "eventID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid security event id")
		return
	}

	item, err := s.securityEvent.Get(r.Context(), id, "", "")
	if errors.Is(err, securityevent.ErrNotFound) {
		writeError(w, http.StatusNotFound, "security event not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listApplicationSecurityEvents(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	query, err := securityEventQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	query.TenantID = principal.TenantID
	query.ApplicationID = principal.ApplicationID

	items, err := s.securityEvent.List(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) applicationSecurityEventSummary(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	query, err := securityEventQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	query.TenantID = principal.TenantID
	query.ApplicationID = principal.ApplicationID

	summary, err := s.securityEvent.Summary(r.Context(), query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, summary)
}

func (s *Server) getApplicationSecurityEvent(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "eventID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid security event id")
		return
	}

	item, err := s.securityEvent.Get(
		r.Context(),
		id,
		principal.TenantID,
		principal.ApplicationID,
	)
	if errors.Is(err, securityevent.ErrNotFound) {
		writeError(w, http.StatusNotFound, "security event not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) reviewSecurityEvent(
	w http.ResponseWriter,
	r *http.Request,
) {
	id := chi.URLParam(r, "eventID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid security event id")
		return
	}

	detail, err := s.securityEvent.Get(r.Context(), id, "", "")
	if errors.Is(err, securityevent.ErrNotFound) {
		writeError(w, http.StatusNotFound, "security event not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var input struct {
		Status string `json:"status"`
		Notes  string `json:"notes,omitempty"`
	}

	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	review, err := s.securityEvent.Review(
		r.Context(),
		id,
		securityevent.ReviewInput{
			Status:       input.Status,
			Notes:        input.Notes,
			ReviewerType: "ADMIN_API_KEY",
			ReviewerID:   "admin",
		},
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	tenantID := detail.Event.TenantID
	applicationID := detail.Event.ApplicationID

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		detail.Event.IdentityID,
		"SECURITY_EVENT_REVIEWED",
		map[string]any{
			"security_event_id": id,
			"review_status":     review.Status,
		},
	)

	writeJSON(w, http.StatusOK, review)
}

func (s *Server) getSecurityRetention(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	if _, err := s.applications.Get(r.Context(), applicationID); err != nil {
		if errors.Is(err, application.ErrNotFound) {
			writeError(w, http.StatusNotFound, "application not found")
			return
		}

		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	item, err := s.securityEvent.GetRetention(
		r.Context(),
		applicationID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateSecurityRetention(
	w http.ResponseWriter,
	r *http.Request,
) {
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return
	}

	app, err := s.applications.Get(r.Context(), applicationID)
	if errors.Is(err, application.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	var input securityevent.RetentionInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.securityEvent.UpdateRetention(
		r.Context(),
		applicationID,
		input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	tenantID := app.TenantID

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"SECURITY_RETENTION_POLICY_UPDATED",
		map[string]any{
			"audit_retention_days":          item.AuditRetentionDays,
			"security_event_retention_days": item.SecurityEventRetentionDays,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	var input webhook.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.webhooks.Create(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		input,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		nil,
		"WEBHOOK_SUBSCRIPTION_CREATED",
		map[string]any{
			"webhook_id":     item.ID,
			"name":           item.Name,
			"event_types":    item.EventTypes,
			"secret_version": item.SecretVersion,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listWebhooks(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	items, err := s.webhooks.List(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
	})
}

func (s *Server) getWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	item, err := s.webhooks.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	var input webhook.UpdateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.webhooks.Update(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		input,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		nil,
		"WEBHOOK_SUBSCRIPTION_UPDATED",
		map[string]any{
			"webhook_id":  item.ID,
			"name":        item.Name,
			"status":      item.Status,
			"event_types": item.EventTypes,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) rotateWebhookSecret(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	item, err := s.webhooks.RotateSecret(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		nil,
		"WEBHOOK_SECRET_ROTATED",
		map[string]any{
			"webhook_id":              item.ID,
			"secret_version":          item.SecretVersion,
			"previous_secret_version": item.PreviousSecretVersion,
			"previous_valid_until":    item.PreviousSecretValidUntil,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listWebhookDeliveries(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	subscriptionID := chi.URLParam(r, "webhookID")
	if !validUUID(subscriptionID) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	query, err := webhookDeliveryQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	items, err := s.webhooks.ListDeliveries(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		subscriptionID,
		query,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) getWebhookDelivery(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	item, err := s.webhooks.GetDelivery(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listWebhookAttempts(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	items, err := s.webhooks.ListAttempts(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"delivery_id": id,
		"items":       items,
	})
}

func (s *Server) redriveWebhookDelivery(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	item, err := s.webhooks.Redrive(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		nil,
		"WEBHOOK_DELIVERY_REDRIVEN",
		map[string]any{
			"delivery_id": item.ID,
			"webhook_id":  item.SubscriptionID,
			"event_id":    item.EventID,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) createAdminWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	var input webhook.CreateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.webhooks.Create(
		r.Context(),
		tenantID,
		applicationID,
		input,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"WEBHOOK_SUBSCRIPTION_CREATED",
		map[string]any{
			"webhook_id":     item.ID,
			"name":           item.Name,
			"event_types":    item.EventTypes,
			"secret_version": item.SecretVersion,
		},
	)

	writeJSON(w, http.StatusCreated, item)
}

func (s *Server) listAdminWebhooks(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	items, err := s.webhooks.List(
		r.Context(),
		tenantID,
		applicationID,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
	})
}

func (s *Server) getAdminWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	item, err := s.webhooks.Get(
		r.Context(),
		tenantID,
		applicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) updateAdminWebhook(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	var input webhook.UpdateInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.webhooks.Update(
		r.Context(),
		tenantID,
		applicationID,
		id,
		input,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"WEBHOOK_SUBSCRIPTION_UPDATED",
		map[string]any{
			"webhook_id":  item.ID,
			"name":        item.Name,
			"status":      item.Status,
			"event_types": item.EventTypes,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) rotateAdminWebhookSecret(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "webhookID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	item, err := s.webhooks.RotateSecret(
		r.Context(),
		tenantID,
		applicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"WEBHOOK_SECRET_ROTATED",
		map[string]any{
			"webhook_id":              item.ID,
			"secret_version":          item.SecretVersion,
			"previous_secret_version": item.PreviousSecretVersion,
			"previous_valid_until":    item.PreviousSecretValidUntil,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminWebhookDeliveries(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	subscriptionID := chi.URLParam(r, "webhookID")
	if !validUUID(subscriptionID) {
		writeError(w, http.StatusBadRequest, "invalid webhook id")
		return
	}

	query, err := webhookDeliveryQueryFromRequest(r)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	items, err := s.webhooks.ListDeliveries(
		r.Context(),
		tenantID,
		applicationID,
		subscriptionID,
		query,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"items":  items,
		"limit":  query.Limit,
		"offset": query.Offset,
	})
}

func (s *Server) getAdminWebhookDelivery(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	item, err := s.webhooks.GetDelivery(
		r.Context(),
		tenantID,
		applicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) listAdminWebhookAttempts(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	items, err := s.webhooks.ListAttempts(
		r.Context(),
		tenantID,
		applicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"delivery_id": id,
		"items":       items,
	})
}

func (s *Server) redriveAdminWebhookDelivery(
	w http.ResponseWriter,
	r *http.Request,
) {
	tenantID, applicationID, ok := s.adminWebhookScope(w, r)
	if !ok {
		return
	}

	id := chi.URLParam(r, "deliveryID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid webhook delivery id")
		return
	}

	item, err := s.webhooks.Redrive(
		r.Context(),
		tenantID,
		applicationID,
		id,
	)
	if err != nil {
		writeWebhookError(w, err)
		return
	}

	s.recordAudit(
		r,
		&tenantID,
		&applicationID,
		nil,
		"WEBHOOK_DELIVERY_REDRIVEN",
		map[string]any{
			"delivery_id": item.ID,
			"webhook_id":  item.SubscriptionID,
			"event_id":    item.EventID,
		},
	)

	writeJSON(w, http.StatusOK, item)
}

func (s *Server) adminWebhookScope(
	w http.ResponseWriter,
	r *http.Request,
) (string, string, bool) {
	applicationID := chi.URLParam(r, "applicationID")
	if !validUUID(applicationID) {
		writeError(w, http.StatusBadRequest, "invalid application id")
		return "", "", false
	}

	item, err := s.applications.Get(r.Context(), applicationID)
	if errors.Is(err, application.ErrNotFound) {
		writeError(w, http.StatusNotFound, "application not found")
		return "", "", false
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return "", "", false
	}

	return item.TenantID, item.ID, true
}

func webhookDeliveryQueryFromRequest(
	r *http.Request,
) (webhook.DeliveryQuery, error) {
	limit, err := queryInt(r, "limit", 50, 1, 200)
	if err != nil {
		return webhook.DeliveryQuery{}, err
	}

	offset, err := queryInt(r, "offset", 0, 0, 1000000)
	if err != nil {
		return webhook.DeliveryQuery{}, err
	}

	status := strings.ToUpper(strings.TrimSpace(r.URL.Query().Get("status")))
	if status != "" {
		switch status {
		case webhook.DeliveryPending,
			webhook.DeliveryInProgress,
			webhook.DeliveryRetrying,
			webhook.DeliveryDelivered,
			webhook.DeliveryDead:
		default:
			return webhook.DeliveryQuery{}, fmt.Errorf(
				"status must be PENDING, IN_PROGRESS, RETRYING, DELIVERED, or DEAD",
			)
		}
	}

	eventType := strings.ToLower(strings.TrimSpace(r.URL.Query().Get("event_type")))
	if eventType != "" {
		normalized, err := webhook.NormalizeEventTypes([]string{eventType})
		if err != nil {
			return webhook.DeliveryQuery{}, err
		}
		eventType = normalized[0]
		if eventType == "*" {
			eventType = ""
		}
	}

	return webhook.DeliveryQuery{
		Status:    status,
		EventType: eventType,
		Limit:     limit,
		Offset:    offset,
	}, nil
}

func writeWebhookError(w http.ResponseWriter, err error) {
	switch {
	case errors.Is(err, webhook.ErrNotFound):
		writeError(w, http.StatusNotFound, "webhook resource not found")
	case errors.Is(err, webhook.ErrConflict):
		writeError(w, http.StatusConflict, "webhook resource conflict")
	case errors.Is(err, webhook.ErrInvalid):
		writeError(w, http.StatusBadRequest, err.Error())
	default:
		writeError(w, http.StatusInternalServerError, err.Error())
	}
}

func (s *Server) beginMobileEnrollment(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	identityID := chi.URLParam(r, "identityID")
	if !validUUID(identityID) {
		writeError(w, http.StatusBadRequest, "invalid identity id")
		return
	}

	identityItem, err := s.identities.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
	)
	if errors.Is(err, identity.ErrNotFound) {
		writeError(w, http.StatusNotFound, "identity not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	if identityItem.Status != identity.StatusActive {
		writeError(
			w,
			http.StatusConflict,
			"identity must be ACTIVE before pairing an authenticator",
		)
		return
	}

	var input mobileauth.BeginInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, err := s.mobile.BeginEnrollment(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		identityID,
		input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	s.recordAudit(
		r,
		&principal.TenantID,
		&principal.ApplicationID,
		&identityID,
		"MOBILE_ENROLLMENT_STARTED",
		map[string]any{
			"enrollment_id": result.EnrollmentID,
			"expires_at":    result.ExpiresAt,
		},
	)

	s.recordSecurityEvent(
		r,
		principal,
		&identityID,
		"MOBILE_ENROLLMENT_STARTED",
		"INFO",
		map[string]any{
			"enrollment_id": result.EnrollmentID,
		},
	)

	writeJSON(w, http.StatusCreated, result)
}

func (s *Server) claimMobileEnrollment(
	w http.ResponseWriter,
	r *http.Request,
) {
	enrollmentID := chi.URLParam(r, "enrollmentID")
	if !validUUID(enrollmentID) {
		writeError(w, http.StatusBadRequest, "invalid enrollment id")
		return
	}

	var input mobileauth.ClaimInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, err := s.mobile.Claim(
		r.Context(),
		enrollmentID,
		input,
	)
	if errors.Is(err, mobileauth.ErrEnrollmentNotFound) {
		writeError(w, http.StatusNotFound, "mobile enrollment not found or expired")
		return
	}
	if errors.Is(err, mobileauth.ErrEnrollmentSecret) {
		writeError(w, http.StatusUnauthorized, "invalid mobile enrollment secret")
		return
	}
	if errors.Is(err, mobileauth.ErrEnrollmentClaimed) {
		writeError(w, http.StatusConflict, "mobile enrollment has already been claimed")
		return
	}
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, result)
}

func (s *Server) completeMobileEnrollment(
	w http.ResponseWriter,
	r *http.Request,
) {
	enrollmentID := chi.URLParam(r, "enrollmentID")
	if !validUUID(enrollmentID) {
		writeError(w, http.StatusBadRequest, "invalid enrollment id")
		return
	}

	var input mobileauth.CompleteInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, err := s.mobile.Complete(
		r.Context(),
		enrollmentID,
		input,
	)
	if errors.Is(err, mobileauth.ErrEnrollmentNotFound) {
		writeError(w, http.StatusNotFound, "mobile enrollment not found or expired")
		return
	}
	if errors.Is(err, mobileauth.ErrEnrollmentSecret) {
		writeError(w, http.StatusUnauthorized, "invalid mobile enrollment secret")
		return
	}
	if errors.Is(err, mobileauth.ErrRegistrationMismatch) {
		writeError(w, http.StatusConflict, "mobile registration does not match enrollment")
		return
	}
	if errors.Is(err, device.ErrRegistrationNotFound) {
		writeError(w, http.StatusNotFound, "device registration not found or expired")
		return
	}
	if errors.Is(err, device.ErrInvalidProof) {
		writeError(w, http.StatusUnauthorized, "invalid device proof of possession")
		return
	}
	if err != nil {
		writeError(w, http.StatusConflict, err.Error())
		return
	}

	s.recordMobileTelemetry(
		r,
		result.Principal,
		"DEVICE_REGISTERED",
		"INFO",
		map[string]any{
			"device_id":      result.Principal.DeviceID,
			"enrollment_id":  enrollmentID,
			"key_thumbprint": result.Device.KeyThumbprint,
			"platform":       result.Device.Platform,
		},
	)

	s.recordMobileTelemetry(
		r,
		result.Principal,
		"DEVICE_TRUSTED",
		"INFO",
		map[string]any{
			"device_id": result.Principal.DeviceID,
		},
	)

	s.recordMobileTelemetry(
		r,
		result.Principal,
		"MOBILE_CREDENTIAL_ISSUED",
		"INFO",
		map[string]any{
			"device_id":     result.Principal.DeviceID,
			"credential_id": result.Principal.CredentialID,
		},
	)

	writeJSON(w, http.StatusCreated, result)
}

func (s *Server) getMobilePushEndpoint(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	item, err := s.pushTransport.GetEndpoint(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.DeviceID,
	)
	if errors.Is(err, pushtransport.ErrEndpointNotFound) {
		writeJSON(w, http.StatusOK, map[string]any{
			"registered": false,
		})
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"registered": true,
		"endpoint":   item,
	})
}

func (s *Server) upsertMobilePushEndpoint(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	var input pushtransport.UpsertInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	item, err := s.pushTransport.UpsertEndpoint(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.IdentityID,
		principal.DeviceID,
		input,
	)
	if err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	identityID := principal.IdentityID
	s.recordMobileAudit(
		r,
		principal,
		"DEVICE_PUSH_ENDPOINT_REGISTERED",
		map[string]any{
			"device_id":    principal.DeviceID,
			"endpoint_id":  item.ID,
			"provider":     item.Provider,
			"environment":  item.Environment,
			"app_id":       item.AppID,
			"token_prefix": item.TokenPrefix,
		},
	)

	s.recordMobileSecurityEvent(
		r,
		principal,
		&identityID,
		"DEVICE_PUSH_ENDPOINT_REGISTERED",
		"INFO",
		map[string]any{
			"device_id":   principal.DeviceID,
			"endpoint_id": item.ID,
			"provider":    item.Provider,
			"environment": item.Environment,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"registered": true,
		"endpoint":   item,
	})
}

func (s *Server) deleteMobilePushEndpoint(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	err := s.pushTransport.DeleteEndpoint(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.DeviceID,
	)
	if errors.Is(err, pushtransport.ErrEndpointNotFound) {
		writeError(w, http.StatusNotFound, "active push endpoint not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	identityID := principal.IdentityID
	s.recordMobileAudit(
		r,
		principal,
		"DEVICE_PUSH_ENDPOINT_REMOVED",
		map[string]any{
			"device_id": principal.DeviceID,
		},
	)

	s.recordMobileSecurityEvent(
		r,
		principal,
		&identityID,
		"DEVICE_PUSH_ENDPOINT_REMOVED",
		"INFO",
		map[string]any{
			"device_id": principal.DeviceID,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"removed": true,
	})
}

func (s *Server) mobilePushDeliveries(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	items, err := s.pushTransport.ListDeliveries(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.DeviceID,
	)
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"device_id": principal.DeviceID,
		"items":     items,
	})
}

func (s *Server) mobileMe(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	dev, err := s.devices.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.DeviceID,
	)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"authenticated": true,
		"principal":     principal,
		"device":        dev,
		"status":        device.Status(dev),
	})
}

func (s *Server) mobilePendingPushRequests(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	items, err := s.push.PendingForDevice(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		principal.DeviceID,
	)
	if errors.Is(err, device.ErrNotFound) {
		writeError(w, http.StatusNotFound, "device not found")
		return
	}
	if errors.Is(err, pushauth.ErrUntrustedDevice) {
		writeError(w, http.StatusConflict, "device is not trusted")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"device_id": principal.DeviceID,
		"items":     items,
	})
}

func (s *Server) mobileRespondToPushRequest(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	id := chi.URLParam(r, "pushRequestID")
	if !validUUID(id) {
		writeError(w, http.StatusBadRequest, "invalid push request id")
		return
	}

	pushRequest, err := s.push.Get(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
	)
	if errors.Is(err, pushauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "push request not found")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}
	if pushRequest.DeviceID != principal.DeviceID {
		writeError(w, http.StatusNotFound, "push request not found")
		return
	}

	var input pushauth.RespondInput
	if err := decodeJSON(r, &input); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}

	result, ch, err := s.push.Respond(
		r.Context(),
		principal.TenantID,
		principal.ApplicationID,
		id,
		input,
		clientIP(r),
		requestIDFromContext(r.Context()),
		r.UserAgent(),
	)
	if errors.Is(err, pushauth.ErrNotFound) {
		writeError(w, http.StatusNotFound, "push request not found")
		return
	}
	if errors.Is(err, pushauth.ErrNotPending) ||
		errors.Is(err, challenge.ErrNotPending) {
		writeError(w, http.StatusConflict, "push request is no longer pending")
		return
	}
	if errors.Is(err, pushauth.ErrUntrustedDevice) ||
		errors.Is(err, device.ErrRevoked) {
		writeError(w, http.StatusConflict, "device is not trusted")
		return
	}
	if errors.Is(err, pushauth.ErrNumberMismatch) {
		s.recordMobileTelemetry(
			r,
			principal,
			"PUSH_NUMBER_MATCH_FAILED",
			"WARNING",
			map[string]any{
				"push_request_id": id,
			},
		)
		writeError(w, http.StatusUnauthorized, "number match failed")
		return
	}
	if errors.Is(err, device.ErrInvalidProof) {
		s.recordMobileTelemetry(
			r,
			principal,
			"PUSH_SIGNATURE_INVALID",
			"HIGH",
			map[string]any{
				"push_request_id": id,
			},
		)
		writeError(w, http.StatusUnauthorized, "invalid device signature")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	eventType := "CHALLENGE_APPROVED_PUSH"
	severity := "INFO"
	if result.Decision == pushauth.DecisionDeny {
		eventType = "CHALLENGE_DENIED_PUSH"
		severity = "WARNING"
	}

	s.recordMobileTelemetry(
		r,
		principal,
		eventType,
		severity,
		map[string]any{
			"challenge_id":    ch.ID,
			"push_request_id": result.PushRequest.ID,
			"device_id":       principal.DeviceID,
			"decision":        result.Decision,
		},
	)

	writeJSON(w, http.StatusOK, map[string]any{
		"verified":     result.Verified,
		"decision":     result.Decision,
		"push_request": result.PushRequest,
		"challenge":    ch,
	})
}

func (s *Server) revokeMobileCredential(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := mobilePrincipalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
		return
	}

	s.recordMobileTelemetry(
		r,
		principal,
		"MOBILE_CREDENTIAL_REVOKED",
		"WARNING",
		map[string]any{
			"device_id":     principal.DeviceID,
			"credential_id": principal.CredentialID,
		},
	)

	if err := s.mobile.Revoke(r.Context(), principal); err != nil &&
		!errors.Is(err, mobileauth.ErrCredentialNotFound) {
		writeError(w, http.StatusInternalServerError, err.Error())
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"revoked": true,
	})
}

func (s *Server) mobileDeviceAuth(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		token := strings.TrimSpace(r.Header.Get("X-Prac2FA-Device-Token"))

		if token == "" {
			authorization := strings.TrimSpace(r.Header.Get("Authorization"))
			if len(authorization) > 7 &&
				strings.EqualFold(authorization[:7], "Device ") {
				token = strings.TrimSpace(authorization[7:])
			}
		}

		if token == "" {
			writeError(w, http.StatusUnauthorized, "device token is required")
			return
		}

		principal, err := s.mobile.Authenticate(r.Context(), token)
		if errors.Is(err, mobileauth.ErrCredentialNotFound) {
			writeError(w, http.StatusUnauthorized, "invalid or revoked device token")
			return
		}
		if err != nil {
			writeError(w, http.StatusInternalServerError, "device authentication failed")
			return
		}

		ctx := context.WithValue(
			r.Context(),
			mobilePrincipalContextKey,
			principal,
		)

		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

func (s *Server) mobileEnrollmentRateLimit(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		decision, err := s.rateLimiter.Allow(
			r.Context(),
			"mobile-enrollment",
			[]string{
				clientIP(r),
				chi.URLParam(r, "enrollmentID"),
			},
			30,
			time.Minute,
		)
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}

		setRateLimitHeaders(w, decision)

		if !decision.Allowed {
			writeJSON(w, http.StatusTooManyRequests, map[string]any{
				"error": map[string]any{
					"message":             "mobile enrollment rate limit exceeded",
					"retry_after_seconds": decision.RetryAfter,
				},
			})
			return
		}

		next.ServeHTTP(w, r)
	})
}

func (s *Server) mobileDeviceRateLimit(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		principal, ok := mobilePrincipalFromContext(r.Context())
		if !ok {
			writeError(w, http.StatusUnauthorized, "mobile authentication context unavailable")
			return
		}

		decision, err := s.rateLimiter.Allow(
			r.Context(),
			"mobile-device",
			[]string{
				principal.TenantID,
				principal.ApplicationID,
				principal.CredentialID,
			},
			120,
			time.Minute,
		)
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}

		setRateLimitHeaders(w, decision)

		if !decision.Allowed {
			s.recordMobileTelemetry(
				r,
				principal,
				"MOBILE_DEVICE_RATE_LIMIT_EXCEEDED",
				"WARNING",
				map[string]any{
					"limit": decision.Limit,
				},
			)

			writeJSON(w, http.StatusTooManyRequests, map[string]any{
				"error": map[string]any{
					"message":             "mobile device rate limit exceeded",
					"retry_after_seconds": decision.RetryAfter,
				},
			})
			return
		}

		next.ServeHTTP(w, r)
	})
}

func (s *Server) recordMobileTelemetry(
	r *http.Request,
	principal mobileauth.Principal,
	eventType string,
	severity string,
	metadata map[string]any,
) {
	tenantID := principal.TenantID
	applicationID := principal.ApplicationID
	identityID := principal.IdentityID

	var challengeID *string
	if value, ok := metadata["challenge_id"].(string); ok &&
		validUUID(value) {
		challengeID = &value
	}

	if err := s.audit.Record(
		r.Context(),
		audit.RecordInput{
			TenantID:      &tenantID,
			ApplicationID: &applicationID,
			IdentityID:    &identityID,
			ChallengeID:   challengeID,
			EventType:     eventType,
			Result:        telemetryResultForEvent(eventType),
			Severity:      audit.ClassifySeverity(eventType),
			ActorType:     "DEVICE",
			ActorID:       principal.DeviceID,
			Source:        "MOBILE",
			RequestID:     requestIDFromContext(r.Context()),
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"mobile audit event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}

	if err := s.securityEvent.Record(
		r.Context(),
		securityevent.RecordInput{
			TenantID:      principal.TenantID,
			ApplicationID: principal.ApplicationID,
			IdentityID:    &identityID,
			ChallengeID:   challengeID,
			EventType:     eventType,
			Severity:      severity,
			Result:        telemetryResultForEvent(eventType),
			ActorType:     "DEVICE",
			ActorID:       principal.DeviceID,
			Source:        "MOBILE",
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			RequestID:     requestIDFromContext(r.Context()),
			CorrelationID: requestIDFromContext(r.Context()),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"mobile security event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}
}

func mobilePrincipalFromContext(
	ctx context.Context,
) (mobileauth.Principal, bool) {
	value, ok := ctx.Value(
		mobilePrincipalContextKey,
	).(mobileauth.Principal)
	return value, ok
}

func (s *Server) authContext(
	w http.ResponseWriter,
	r *http.Request,
) {
	principal, ok := principalFromContext(r.Context())
	if !ok {
		writeError(w, http.StatusUnauthorized, "authentication context unavailable")
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"authenticated": true,
		"principal":     principal,
	})
}

func (s *Server) apiKeyAuth(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		secret := strings.TrimSpace(r.Header.Get("X-Prac2FA-Key"))

		if secret == "" {
			authHeader := strings.TrimSpace(r.Header.Get("Authorization"))
			if len(authHeader) > 7 &&
				strings.EqualFold(authHeader[:7], "Bearer ") {
				secret = strings.TrimSpace(authHeader[7:])
			}
		}

		if secret == "" {
			writeError(w, http.StatusUnauthorized, "API key is required")
			return
		}

		principal, err := s.apiKeys.Authenticate(r.Context(), secret)
		if errors.Is(err, apikey.ErrInvalidAPIKey) {
			writeError(w, http.StatusUnauthorized, "invalid or expired API key")
			return
		}
		if err != nil {
			writeError(w, http.StatusInternalServerError, "API key authentication failed")
			return
		}

		ctx := context.WithValue(
			r.Context(),
			principalContextKey,
			principal,
		)

		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

func (s *Server) apiRateLimit(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		principal, ok := principalFromContext(r.Context())
		if !ok {
			writeError(
				w,
				http.StatusUnauthorized,
				"authentication context unavailable",
			)
			return
		}

		authPolicy, err := s.policies.GetEffective(
			r.Context(),
			principal.TenantID,
			principal.ApplicationID,
		)
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}

		decision, err := s.rateLimiter.Allow(
			r.Context(),
			"api-key",
			[]string{
				principal.TenantID,
				principal.ApplicationID,
				principal.APIKeyID,
			},
			authPolicy.APIRequestsPerMinute,
			time.Minute,
		)
		if err != nil {
			writeError(w, http.StatusInternalServerError, err.Error())
			return
		}

		setRateLimitHeaders(w, decision)

		if !decision.Allowed {
			s.recordSecurityEvent(
				r,
				principal,
				nil,
				"API_RATE_LIMIT_EXCEEDED",
				"WARNING",
				map[string]any{
					"api_key_id": principal.APIKeyID,
					"limit":      decision.Limit,
				},
			)

			writeJSON(w, http.StatusTooManyRequests, map[string]any{
				"error": map[string]any{
					"message":             "API request rate limit exceeded",
					"retry_after_seconds": decision.RetryAfter,
				},
			})
			return
		}

		next.ServeHTTP(w, r)
	})
}

func setRateLimitHeaders(
	w http.ResponseWriter,
	decision ratelimit.Decision,
) {
	w.Header().Set(
		"RateLimit-Limit",
		strconv.Itoa(decision.Limit),
	)
	w.Header().Set(
		"RateLimit-Remaining",
		strconv.Itoa(decision.Remaining),
	)
	w.Header().Set(
		"RateLimit-Reset",
		strconv.FormatInt(decision.ResetAt.Unix(), 10),
	)
	w.Header().Set(
		"X-RateLimit-Limit",
		strconv.Itoa(decision.Limit),
	)
	w.Header().Set(
		"X-RateLimit-Remaining",
		strconv.Itoa(decision.Remaining),
	)
	w.Header().Set(
		"X-RateLimit-Reset",
		strconv.FormatInt(decision.ResetAt.Unix(), 10),
	)

	if !decision.Allowed {
		w.Header().Set(
			"Retry-After",
			strconv.Itoa(decision.RetryAfter),
		)
	}
}

func (s *Server) requireScope(required string) func(http.Handler) http.Handler {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			principal, ok := principalFromContext(r.Context())
			if !ok {
				writeError(
					w,
					http.StatusUnauthorized,
					"authentication context unavailable",
				)
				return
			}

			if !apikey.HasScope(principal.Scopes, required) {
				writeJSON(w, http.StatusForbidden, map[string]any{
					"error": map[string]any{
						"message":        "insufficient API key scope",
						"required_scope": required,
					},
				})
				return
			}

			next.ServeHTTP(w, r)
		})
	}
}

func (s *Server) adminAuth(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		configured := strings.TrimSpace(s.config.AdminAPIKey)
		provided := strings.TrimSpace(r.Header.Get("X-Prac2FA-Admin-Key"))

		if configured != "" && provided != "" &&
			subtle.ConstantTimeCompare(
				[]byte(configured),
				[]byte(provided),
			) == 1 {
			ctx := context.WithValue(
				r.Context(),
				adminPrincipalContextKey,
				adminrbac.Principal{Root: true, RoleKey: "ROOT"},
			)
			next.ServeHTTP(w, r.WithContext(ctx))
			return
		}

		adminToken := decodeAdminAuthorization(r.Header.Get("Authorization"))
		if adminToken != "" {
			principal, err := s.adminRBAC.Authenticate(r.Context(), adminToken)
			if err == nil {
				ctx := context.WithValue(
					r.Context(),
					adminPrincipalContextKey,
					principal,
				)
				next.ServeHTTP(w, r.WithContext(ctx))
				return
			}
		}

		if configured == "" {
			writeError(
				w,
				http.StatusServiceUnavailable,
				"ADMIN_API_KEY is not configured",
			)
			return
		}

		writeError(w, http.StatusUnauthorized, "invalid administrator credential")
	})
}

func (s *Server) recordAudit(
	r *http.Request,
	tenantID *string,
	applicationID *string,
	identityID *string,
	eventType string,
	metadata map[string]any,
) {
	actorType := "SYSTEM"
	actorID := ""

	if principal, ok := principalFromContext(r.Context()); ok {
		actorType = "APPLICATION_API_KEY"
		actorID = principal.APIKeyID
	} else if scimPrincipal, ok := scimPrincipalFromContext(r.Context()); ok {
		actorType = "SCIM_CONNECTOR"
		actorID = scimPrincipal.ID
		if metadata == nil {
			metadata = map[string]any{}
		}
		metadata["scim_connector_id"] = scimPrincipal.ID
	} else if adminPrincipal, ok := adminPrincipalFromContext(r.Context()); ok {
		if adminPrincipal.Root {
			actorType = "ADMIN_API_KEY"
			actorID = "root"
		} else {
			actorType = "DELEGATED_ADMIN"
			actorID = adminPrincipal.AccountID
			if metadata == nil {
				metadata = map[string]any{}
			}
			metadata["admin_membership_id"] = adminPrincipal.MembershipID
			metadata["admin_role"] = adminPrincipal.RoleKey
		}
	} else if strings.TrimSpace(
		r.Header.Get("X-Prac2FA-Admin-Key"),
	) != "" {
		actorType = "ADMIN_API_KEY"
		actorID = "admin"
	}

	var challengeID *string
	if value, ok := metadata["challenge_id"].(string); ok &&
		validUUID(value) {
		challengeID = &value
	}

	if err := s.audit.Record(
		r.Context(),
		audit.RecordInput{
			TenantID:      tenantID,
			ApplicationID: applicationID,
			IdentityID:    identityID,
			ChallengeID:   challengeID,
			EventType:     eventType,
			Result:        telemetryResultForEvent(eventType),
			Severity:      audit.ClassifySeverity(eventType),
			ActorType:     actorType,
			ActorID:       actorID,
			Source:        "API",
			RequestID:     requestIDFromContext(r.Context()),
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"audit event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}
}

func (s *Server) recordSecurityEvent(
	r *http.Request,
	principal apikey.Principal,
	identityID *string,
	eventType string,
	severity string,
	metadata map[string]any,
) {
	var challengeID *string
	if value, ok := metadata["challenge_id"].(string); ok &&
		validUUID(value) {
		challengeID = &value
	}

	apiKeyID := principal.APIKeyID

	if err := s.securityEvent.Record(
		r.Context(),
		securityevent.RecordInput{
			TenantID:      principal.TenantID,
			ApplicationID: principal.ApplicationID,
			IdentityID:    identityID,
			ChallengeID:   challengeID,
			APIKeyID:      &apiKeyID,
			EventType:     eventType,
			Severity:      severity,
			Result:        telemetryResultForEvent(eventType),
			ActorType:     "APPLICATION_API_KEY",
			ActorID:       principal.APIKeyID,
			Source:        "API",
			IPAddress:     clientIP(r),
			UserAgent:     r.UserAgent(),
			RequestID:     requestIDFromContext(r.Context()),
			CorrelationID: requestIDFromContext(r.Context()),
			Metadata:      metadata,
		},
	); err != nil {
		log.Printf(
			"security event failed request_id=%s event=%s error=%v",
			requestIDFromContext(r.Context()),
			eventType,
			err,
		)
	}
}

func telemetryResultForEvent(eventType string) string {
	eventType = strings.ToUpper(eventType)

	for _, fragment := range []string{
		"FAILED",
		"DENIED",
		"BLOCKED",
		"INVALID",
		"RATE_LIMIT",
	} {
		if strings.Contains(eventType, fragment) {
			return "FAILURE"
		}
	}

	return "SUCCESS"
}

func (s *Server) requestID(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		requestID := strings.TrimSpace(r.Header.Get("X-Request-ID"))
		if requestID == "" {
			requestID = uuid.NewString()
		}

		w.Header().Set("X-Request-ID", requestID)

		ctx := context.WithValue(
			r.Context(),
			requestIDContextKey,
			requestID,
		)

		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

func (s *Server) recoverer(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if recovered := recover(); recovered != nil {
				s.observability.RecordPanic()
				log.Printf(
					"panic request_id=%s: %v",
					requestIDFromContext(r.Context()),
					recovered,
				)

				writeError(
					w,
					http.StatusInternalServerError,
					"internal server error",
				)
			}
		}()

		next.ServeHTTP(w, r)
	})
}

func (s *Server) cors(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		origin := r.Header.Get("Origin")

		if origin != "" && origin == s.config.WebOrigin {
			w.Header().Set("Access-Control-Allow-Origin", origin)
			w.Header().Set("Vary", "Origin")
			w.Header().Set(
				"Access-Control-Allow-Headers",
				"Content-Type, Authorization, X-Prac2FA-Key, X-Prac2FA-Admin-Key, X-Prac2FA-Device-Token, X-Request-ID",
			)
			w.Header().Set(
				"Access-Control-Allow-Methods",
				"GET, POST, PATCH, PUT, OPTIONS",
			)
		}

		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}

		next.ServeHTTP(w, r)
	})
}

func decodeJSON(r *http.Request, target any) error {
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()

	if err := decoder.Decode(target); err != nil {
		return fmt.Errorf("invalid JSON: %w", err)
	}

	return nil
}

func writeJSON(
	w http.ResponseWriter,
	status int,
	payload any,
) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)

	if err := json.NewEncoder(w).Encode(payload); err != nil {
		log.Printf("encode response: %v", err)
	}
}

func writeError(
	w http.ResponseWriter,
	status int,
	message string,
) {
	writeJSON(w, status, map[string]any{
		"error": map[string]any{
			"message": message,
		},
	})
}

func validUUID(value string) bool {
	_, err := uuid.Parse(value)
	return err == nil
}

func principalFromContext(ctx context.Context) (apikey.Principal, bool) {
	value, ok := ctx.Value(principalContextKey).(apikey.Principal)
	return value, ok
}

func requestIDFromContext(ctx context.Context) string {
	value, _ := ctx.Value(requestIDContextKey).(string)
	return value
}

func clientIP(r *http.Request) string {
	return securityhardening.ClientIP(r)
}

func auditQueryFromRequest(r *http.Request) (audit.Query, error) {
	query := audit.Query{
		TenantID:      strings.TrimSpace(r.URL.Query().Get("tenant_id")),
		ApplicationID: strings.TrimSpace(r.URL.Query().Get("application_id")),
		IdentityID:    strings.TrimSpace(r.URL.Query().Get("identity_id")),
		ChallengeID:   strings.TrimSpace(r.URL.Query().Get("challenge_id")),
		EventType: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("event_type")),
		),
		Result: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("result")),
		),
		Severity: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("severity")),
		),
		ActorType: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("actor_type")),
		),
		RequestID: strings.TrimSpace(r.URL.Query().Get("request_id")),
	}

	for name, value := range map[string]string{
		"tenant_id":      query.TenantID,
		"application_id": query.ApplicationID,
		"identity_id":    query.IdentityID,
		"challenge_id":   query.ChallengeID,
	} {
		if value != "" && !validUUID(value) {
			return audit.Query{}, fmt.Errorf("invalid %s", name)
		}
	}

	switch query.Severity {
	case "", "INFO", "WARNING", "HIGH", "CRITICAL":
	default:
		return audit.Query{}, fmt.Errorf(
			"severity must be INFO, WARNING, HIGH, or CRITICAL",
		)
	}

	var err error

	query.From, err = optionalRFC3339Query(r, "from")
	if err != nil {
		return audit.Query{}, err
	}

	query.To, err = optionalRFC3339Query(r, "to")
	if err != nil {
		return audit.Query{}, err
	}

	if query.From != nil &&
		query.To != nil &&
		query.From.After(*query.To) {
		return audit.Query{}, fmt.Errorf("from must not be after to")
	}

	query.Limit, err = queryInt(r, "limit", 50, 1, 200)
	if err != nil {
		return audit.Query{}, err
	}

	query.Offset, err = queryInt(
		r,
		"offset",
		0,
		0,
		1000000,
	)
	if err != nil {
		return audit.Query{}, err
	}

	return query, nil
}

func securityEventQueryFromRequest(
	r *http.Request,
) (securityevent.Query, error) {
	query := securityevent.Query{
		TenantID:      strings.TrimSpace(r.URL.Query().Get("tenant_id")),
		ApplicationID: strings.TrimSpace(r.URL.Query().Get("application_id")),
		IdentityID:    strings.TrimSpace(r.URL.Query().Get("identity_id")),
		ChallengeID:   strings.TrimSpace(r.URL.Query().Get("challenge_id")),
		EventType: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("event_type")),
		),
		Severity: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("severity")),
		),
		Result: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("result")),
		),
		RequestID: strings.TrimSpace(r.URL.Query().Get("request_id")),
		ReviewStatus: strings.ToUpper(
			strings.TrimSpace(r.URL.Query().Get("review_status")),
		),
	}

	for name, value := range map[string]string{
		"tenant_id":      query.TenantID,
		"application_id": query.ApplicationID,
		"identity_id":    query.IdentityID,
		"challenge_id":   query.ChallengeID,
	} {
		if value != "" && !validUUID(value) {
			return securityevent.Query{}, fmt.Errorf("invalid %s", name)
		}
	}

	switch query.Severity {
	case "", "INFO", "WARNING", "HIGH", "CRITICAL":
	default:
		return securityevent.Query{}, fmt.Errorf(
			"severity must be INFO, WARNING, HIGH, or CRITICAL",
		)
	}

	switch query.ReviewStatus {
	case "",
		"UNREVIEWED",
		"ACKNOWLEDGED",
		"INVESTIGATING",
		"RESOLVED",
		"FALSE_POSITIVE":
	default:
		return securityevent.Query{}, fmt.Errorf(
			"invalid review_status",
		)
	}

	var err error

	query.From, err = optionalRFC3339Query(r, "from")
	if err != nil {
		return securityevent.Query{}, err
	}

	query.To, err = optionalRFC3339Query(r, "to")
	if err != nil {
		return securityevent.Query{}, err
	}

	if query.From != nil &&
		query.To != nil &&
		query.From.After(*query.To) {
		return securityevent.Query{}, fmt.Errorf("from must not be after to")
	}

	query.Limit, err = queryInt(r, "limit", 50, 1, 200)
	if err != nil {
		return securityevent.Query{}, err
	}

	query.Offset, err = queryInt(
		r,
		"offset",
		0,
		0,
		1000000,
	)
	if err != nil {
		return securityevent.Query{}, err
	}

	return query, nil
}

func optionalRFC3339Query(
	r *http.Request,
	name string,
) (*time.Time, error) {
	raw := strings.TrimSpace(r.URL.Query().Get(name))
	if raw == "" {
		return nil, nil
	}

	value, err := time.Parse(time.RFC3339, raw)
	if err != nil {
		return nil, fmt.Errorf(
			"%s must be RFC3339, for example 2026-08-30T10:00:00Z",
			name,
		)
	}

	value = value.UTC()
	return &value, nil
}

func queryInt(
	r *http.Request,
	name string,
	fallback int,
	minimum int,
	maximum int,
) (int, error) {
	raw := strings.TrimSpace(r.URL.Query().Get(name))
	if raw == "" {
		return fallback, nil
	}

	value, err := strconv.Atoi(raw)
	if err != nil {
		return 0, fmt.Errorf("%s must be an integer", name)
	}

	if value < minimum || value > maximum {
		return 0, fmt.Errorf(
			"%s must be between %d and %d",
			name,
			minimum,
			maximum,
		)
	}

	return value, nil
}
