# Security policy

## Reporting a vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Report security vulnerabilities through GitHub's
[Private Vulnerability Reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing/privately-reporting-a-security-vulnerability).
Open the **Security** tab of the repository, choose **Report a
vulnerability**, and complete the advisory form. The report stays private to
you and the maintainers until an advisory is published.

Include as much detail as you can:

- A description of the vulnerability and its potential impact
- Steps to reproduce, or a minimal proof of concept
- Affected versions, if known

Leave the following **out** of any report. A reproduction never needs them:

- API tokens, passwords and other credentials
- the server URL of your Paperless-ngx
- document titles, document text, file names and the files themselves
- names of correspondents, tags and document types
- custom field values and notes
- unsanitized request or response bodies. Request headers hold the API token.

Replace them with invented values. A report without the sensitive parts is
easier to act on.

## Response window

| Stage | Target |
|---|---|
| Initial acknowledgement | Within **5 business days** of receipt |
| Coordinated disclosure | Agreed with the reporter. The default is **90 days**. |

## Scope

### In scope

- The `pngx` command and the `pngx_sdk` package in this repository
- The agent skill under `skills/pngx/`

### Out of scope

- **Paperless-ngx** itself. Report those issues to the
  [Paperless-ngx project](https://github.com/paperless-ngx/paperless-ngx/security).
- Vulnerabilities in **third-party dependencies**, `pypaperless` included.
  Report them to the project concerned.
