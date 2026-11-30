# Naya — Your voice deserves to be heard

Naya is a privacy-first support platform concept for women in Egypt experiencing image-based blackmail, non-consensual image sharing, and deepfake abuse.

## Project status

Repository initialized. Application implementation has not yet been added. The supplied detector, recommendation-module archives, and `ANTIGRAVITY_BRIEF.md` must be available before integrating or testing them.

## Planned components

- Arabic (Egyptian) RTL interface with English toggle and dark/light themes
- Deepfake detector integration (existing model; no retraining or model changes)
- Support assistant grounded only in the provided recommendation module
- Documented-case library with victim-name redaction and source attribution
- Privacy-first upload handling, quick exit, and report export
- FastAPI backend, frontend, Docker setup, tests, and deployment instructions

## Safety and privacy

This project is intended to support—not replace—qualified legal, emergency, or mental-health assistance. Detector results are not proof. Do not upload real victim data to a public demo. Never commit API keys, user uploads, or sensitive case information.

## Next steps

1. Add the source archives and `ANTIGRAVITY_BRIEF.md` to the working session.
2. Verify the detector samples and recommendation-module tests without modifying either artifact.
3. Implement and test the backend, frontend, privacy controls, and deployment configuration.

No live deployment is configured yet.