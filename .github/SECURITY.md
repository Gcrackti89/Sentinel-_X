# Security Policy

## Scope
SentinelX is an engineering prototype for AI-proposed motion with an independent safety-supervision concept. It is not safety-certified and must not be connected to physical robot actuators.

## Reporting a vulnerability
Please do not publish exploitable vulnerabilities, credentials, or sensitive operational details in public issues.

Use GitHub's private vulnerability reporting feature for this repository when available. If private reporting is unavailable, contact the repository owner through the private contact channel listed on the GitHub profile and request a secure reporting route.

Include:
- Affected component and version/commit.
- Impact and threat assumptions.
- Minimal reproduction steps.
- Logs or proof of concept with secrets and personal data removed.

## Response expectations
The maintainer will acknowledge reports as soon as reasonably possible, assess severity, and coordinate remediation and disclosure. No fixed response-time SLA is currently offered.

## Current safety limitations
- Host mock behavior is not proof of QNX target behavior.
- QNX native IPC and physical actuator behavior require independent target validation.
- Do not expose unauthenticated control interfaces to untrusted networks.
- Keep host services bound to loopback until authentication and transport protections are implemented and verified.
