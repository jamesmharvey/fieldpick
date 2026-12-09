"""Check tracked/indexed data without printing contact or credential values."""
import argparse
from pathlib import PurePosixPath
import re
import subprocess
import sys

EMAIL = re.compile(rb"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
PHONE = re.compile(rb"(?<!\w)(?:\+1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]+\d{3}[ .-]+\d{4}(?!\w)")
MAINTAINER_EMAILS = {b"james.harvey@sfll.org", b"jmharvey@gmail.com"}


def permitted_email(value, metadata=False):
    value = value.lower().strip(b"`").rstrip(b".>")
    domain = value.rsplit(b"@", 1)[-1]
    if value in MAINTAINER_EMAILS:
        return True
    if metadata:
        # Contributor attribution is not a roster contact list.
        return True
    return domain in {b"example.invalid", b"example.com"}


def content_findings(data, metadata=False):
    findings = []
    if any(not permitted_email(value, metadata) for value in EMAIL.findall(data)):
        findings.append("unapproved contact/identity address")
    if not metadata and PHONE.search(data):
        findings.append("possible personal phone number")
    if re.search(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", data):
        findings.append("private-key marker")
    return findings


def path_findings(path):
    p = PurePosixPath(path)
    low = path.lower()
    if p.is_absolute() or ".." in p.parts:
        return ["unsafe file path"]
    if p.name.lower() in {"secret.json", "secrets.json", ".env"} or p.suffix.lower() in {".pem", ".key"}:
        return ["credential file"]
    if ".pkl" in p.name.lower() or low.startswith(("data/", "backups/", "coach rosters/")):
        return ["private data or serialized snapshot"]
    if p.suffix.lower() == ".csv" and low != "fall-2026-field-matrix.csv" and not low.startswith("examples/"):
        return ["CSV outside supported input/example paths"]
    return []


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true")
    args = parser.parse_args()
    paths = (git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z") if args.staged
             else git("ls-files", "-z")).split(b"\0")
    failures = []
    for raw in paths:
        if not raw:
            continue
        path = raw.decode()
        metadata = git("ls-files", "--stage", "--", path).split()
        if metadata and metadata[0] == b"120000":
            failures.append(f"{path}: symlinks require manual review")
            continue
        for finding in path_findings(path) + content_findings(git("show", ":" + path)):
            failures.append(f"{path}: {finding}")
    if args.staged:
        identity = git("var", "GIT_AUTHOR_IDENT") + git("var", "GIT_COMMITTER_IDENT")
    else:
        identity = git("log", "-1", "--format=%ae%n%ce%n%B")
    failures.extend("Git metadata: " + finding for finding in content_findings(identity, metadata=True))
    if failures:
        print("Privacy guard failed:\n" + "\n".join(failures), file=sys.stderr)
        return 1
    print("Privacy guard passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
