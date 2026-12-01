package config

import (
	"os"
	"strconv"
	"strings"

	"github.com/joho/godotenv"
)

type Config struct {
	HTTPAddr string

	DatabaseURL string

	RedisAddr     string
	RedisPassword string

	Environment string
	WebOrigin   string

	AdminAPIKey string

	TOTPEncryptionKey string
	TOTPIssuer        string

	WebAuthnRPID          string
	WebAuthnRPOrigins     []string
	WebAuthnRPDisplayName string

	// E-mail (SMTP) settings for the EMAIL one-time-passcode factor.
	MailTransport string
	SMTPHost      string
	SMTPPort      int
	SMTPUsername  string
	SMTPPassword  string
	SMTPFrom      string
	SMTPFromName  string
	SMTPReplyTo   string
	EmailOTPKey   string

	// SMS settings for the SMS one-time-passcode factor (MSG91 SendOTP).
	SMSTransport    string
	MSG91AuthKey    string
	MSG91TemplateID string
	MSG91OTPLength  int
	MSG91OTPExpiry  int // minutes
}

func Load() Config {
	_ = godotenv.Load()

	return Config{
		HTTPAddr: getEnv("HTTP_ADDR", ":8082"),

		DatabaseURL: getEnv(
			"DATABASE_URL",
			"postgres://prac2fa:prac2fa_dev@localhost:5434/prac2fa?sslmode=disable",
		),

		RedisAddr:     getEnv("REDIS_ADDR", "localhost:6381"),
		RedisPassword: getEnv("REDIS_PASSWORD", ""),

		Environment: getEnv("APP_ENV", "development"),
		WebOrigin:   getEnv("WEB_ORIGIN", "http://localhost:5182"),

		AdminAPIKey: os.Getenv("ADMIN_API_KEY"),

		TOTPEncryptionKey: os.Getenv("TOTP_ENCRYPTION_KEY"),
		TOTPIssuer:        getEnv("TOTP_ISSUER", "Prac2FA"),

		WebAuthnRPID:          getEnv("WEBAUTHN_RP_ID", "localhost"),
		WebAuthnRPOrigins:     splitCSV(getEnv("WEBAUTHN_RP_ORIGINS", "http://localhost:5182")),
		WebAuthnRPDisplayName: getEnv("WEBAUTHN_RP_DISPLAY_NAME", "Prac2FA"),

		MailTransport: strings.TrimSpace(os.Getenv("MAIL_TRANSPORT")),
		SMTPHost:      strings.TrimSpace(os.Getenv("SMTP_HOST")),
		SMTPPort:      getEnvInt("SMTP_PORT", 587),
		SMTPUsername:  strings.TrimSpace(os.Getenv("SMTP_USERNAME")),
		SMTPPassword:  os.Getenv("SMTP_PASSWORD"),
		SMTPFrom:      strings.TrimSpace(os.Getenv("SMTP_FROM")),
		SMTPFromName:  getEnv("SMTP_FROM_NAME", "Prac2FA"),
		SMTPReplyTo:   strings.TrimSpace(os.Getenv("SMTP_REPLY_TO")),
		EmailOTPKey:   strings.TrimSpace(os.Getenv("EMAIL_OTP_HMAC_KEY")),

		SMSTransport:    strings.TrimSpace(os.Getenv("SMS_TRANSPORT")),
		MSG91AuthKey:    strings.TrimSpace(os.Getenv("MSG91_AUTH_KEY")),
		MSG91TemplateID: strings.TrimSpace(os.Getenv("MSG91_TEMPLATE_ID")),
		MSG91OTPLength:  getEnvInt("MSG91_OTP_LENGTH", 6),
		MSG91OTPExpiry:  getEnvInt("MSG91_OTP_EXPIRY", 5),
	}
}

func getEnv(key string, fallback string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}

	return fallback
}

func getEnvInt(key string, fallback int) int {
	value := strings.TrimSpace(os.Getenv(key))
	if value == "" {
		return fallback
	}

	parsed, err := strconv.Atoi(value)
	if err != nil {
		return fallback
	}

	return parsed
}

func splitCSV(value string) []string {
	parts := strings.Split(value, ",")
	result := make([]string, 0, len(parts))

	for _, part := range parts {
		part = strings.TrimSpace(part)
		if part != "" {
			result = append(result, part)
		}
	}

	return result
}
