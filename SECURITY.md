# Security and private data

Fieldpick is a local tool for trusted inputs. Pandas/Python pickle loading can
execute code: never accept untrusted snapshots or serve these scripts as upload
handlers. CSV and PDF exports can contain private information after local customization.
Review outputs before sharing them.

Keep a dedicated service-account credential in ignored `secret.json`, readable
only by its owner (`chmod 600 secret.json`). Grant access only to intended Sheets.
Publishing requires an explicit Sheet environment variable and CLI publishing mode
when using run.sh. Standalone publish/analysis scripts also write to that target.
No authentication or tenant-isolation boundary exists for a hosted deployment.

CI checks the current release tree for secrets and contact data. Maintainer hooks
check staged content and commit identity. These are aids, not proof that names or
sensitive data are absent. Review contributions before publishing them.

For security reports, contact james.harvey@sfll.org with a redacted description and
affected version. Do not include credentials or real roster data in issues or reports.
If a credential is exposed, revoke/rotate it; deleting Git history does not revoke it.
