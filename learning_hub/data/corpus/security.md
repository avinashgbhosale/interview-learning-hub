# Security and authentication

## API keys

API keys are 40 characters long and start with the prefix ak_live_ for production or ak_test_ for sandbox projects. A key is shown once at creation and stored only as a salted hash. Each project may have up to 20 active keys.

## Key rotation

Keys do not expire by default. Administrators can set a rotation policy of 30, 60 or 90 days. When a key is rotated, the old key keeps working for a 24 hour grace period so deployments can switch over.

## Sign-in

Single sign-on through SAML 2.0 is available on the Enterprise plan. Two-factor authentication is available on every plan and is mandatory for account owners. Sessions expire after 12 hours of inactivity.

## Encryption

Data is encrypted in transit with TLS 1.3 and at rest with AES-256. Enterprise customers can supply their own encryption keys, which Aurora Cloud calls customer-managed keys.

## Audit log

Every administrative action is written to an audit log that is kept for 400 days and can be exported as JSON lines.
