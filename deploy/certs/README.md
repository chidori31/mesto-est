# Additional MAX TLS trust — public certificates only

Verified on 2026-09-18. `max-russian-trusted-ca.pem` concatenates these public CA certificates:

- [Russian Trusted Root CA](https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt)
- [Russian Trusted Sub CA](https://gu-st.ru/content/lending/russian_trusted_sub_ca_pem.crt)

The download URLs are corroborated by [official RuStore server configuration documentation](https://www.rustore.ru/help/developers/monetization/payment-callback/Preparing-the-server-for-RuStore%20API).
Both downloads used normal verified HTTPS. Root self-signature, intermediate signature, CA constraints and validity were checked.

Bundle file SHA256: `6b0878aec15ce67eac22dee8eb2755eee019cb60d20a99d8fa970e79a75874c7`.
Root DER fingerprint: `d26d2d0231b7c39f92cc738512ba54103519e4405d68b5bd703e9788ca8ecf31`.
Intermediate DER fingerprint: `bbbde2103e790b999ec62bd03cf625a5a2e7c316e10afe6a490eedead8b3fd9b`.
Root expires 2032-02-27; intermediate expires 2027-03-06. Recheck the official chain when renewing this deployment.

The existing `tls_context()` adds this bundle to the outbound MAX client's normal trust, retaining hostname/certificate verification. No OS-wide trust setting was changed. The Windows startup helper sets the absolute local path; `compose.local-max.yaml` mounts the bundle read-only at `/run/certs/max-russian-trusted-ca.pem`.

This is not a private key, bot token or webhook certificate. It does not provide public inbound HTTPS. Evidence: [m16-local-ca-verification.json](../../docs/submission/evidence/m16-local-ca-verification.json).
