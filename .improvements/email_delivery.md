# Email Delivery Setup

## Status: NOT CONFIGURED

The pipeline already generates the PDF locally to `reports/AMMCO_Contracts_YYYY-MM-DD.pdf`.
Email delivery is wired up in `main.py` but skipped because SMTP credentials are missing from `.env`.

## What needs to be done

1. Log into ammco.nyc@gmail.com
2. Enable 2-Step Verification at myaccount.google.com > Security
3. Generate a Gmail App Password (Security > 2-Step Verification > App Passwords)
   - Select app: Mail, Select device: Windows Computer
4. Add these two lines to `.env`:

```
SMTP_USER=ammco.nyc@gmail.com
SMTP_PASS=<16-character app password from Google>
```

That's it — no code changes needed. The pipeline will then email the PDF to ammco.nyc@gmail.com after every run.

## Why it was skipped

Needed Gmail App Password which requires 2-Step Verification to be enabled first.
Deferred to avoid blocking pipeline testing.
