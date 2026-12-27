#!/usr/bin/env python3
"""Initialize and protect the Synapse signing key in the chart's Secret.

Runs in the Synapse image and calls the Kubernetes API with the Python standard
library and the Job's service account. The Secret's key is never replaced:

- A valid key is kept. The Job records its public key ID and verify key as
  annotations and marks the Secret immutable, so Kubernetes rejects any later
  change to its data, whoever sends it.
- A malformed key is reported and left untouched.
- A missing key is generated only for a new installation, or when
  ALLOW_GENERATE_ON_UPGRADE is true. It is never generated when the
  annotations show that the Secret held a key before, or when the Synapse
  Deployment is older than the Secret, which means the Secret was deleted
  and recreated.

Writes carry the Secret's resourceVersion, so concurrent or retried Jobs cannot
overwrite each other. Nothing secret is printed.
"""

import base64
import datetime
import io
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

from signedjson.key import (
    encode_verify_key_base64,
    generate_signing_key,
    get_verify_key,
    read_signing_keys,
    write_signing_keys,
)

SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
DATA_KEY = "signing.key"
ANNOTATION_KEY_ID = "charts.schoenwald.aero/signing-key-id"
ANNOTATION_VERIFY_KEY = "charts.schoenwald.aero/signing-verify-key"
LAST_APPLIED = "kubectl.kubernetes.io/last-applied-configuration"
# Argo CD renders with helm template, where every render counts as an
# installation. A Synapse Deployment that is older than the Secret by more than
# this shows an existing installation whose Secret was deleted and recreated.
DEPLOYMENT_GRACE_SECONDS = 120
MISSING_SECRET_WAIT_SECONDS = 120
MAX_CONFLICTS = 5


class Conflict(Exception):
    """The Secret changed between read and write."""


def fail(message):
    sys.exit(f"ERROR: {message}")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


class SecretClient:
    def __init__(self, name):
        self.name = name
        namespace = read(f"{SA_DIR}/namespace")
        host = os.environ["KUBERNETES_SERVICE_HOST"]
        port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
        if ":" in host:  # IPv6 address
            host = f"[{host}]"
        self.base = f"https://{host}:{port}"
        self.url = f"{self.base}/api/v1/namespaces/{namespace}/secrets/{name}"
        self.namespace = namespace
        self.token = read(f"{SA_DIR}/token")
        self.context = ssl.create_default_context(cafile=f"{SA_DIR}/ca.crt")

    def deployment(self, name):
        """Return the Deployment, or None if it does not exist."""
        url = f"{self.base}/apis/apps/v1/namespaces/{self.namespace}/deployments/{name}"
        return self._call("GET", url=url, what=f"deployment/{name}")

    def _call(self, method, body=None, url=None, what=None):
        what = what or f"secret/{self.name}"
        request = urllib.request.Request(url or self.url, data=body, method=method)
        request.add_header("Authorization", f"Bearer {self.token}")
        request.add_header("Accept", "application/json")
        if body is not None:
            request.add_header("Content-Type", "application/merge-patch+json")
        try:
            with urllib.request.urlopen(request, context=self.context, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 409:
                raise Conflict() from error
            if error.code == 404 and method == "GET":
                return None
            detail = error.read().decode("utf-8", errors="replace")
            fail(f"{method} {what}: HTTP {error.code}: {detail}")
        except urllib.error.URLError as error:
            fail(f"{method} {what}: {error.reason}")

    def get(self):
        deadline = time.monotonic() + MISSING_SECRET_WAIT_SECONDS
        while True:
            secret = self._call("GET")
            if secret is not None:
                return secret
            if time.monotonic() > deadline:
                fail(f"secret/{self.name} does not exist. The chart creates it; check the release.")
            print(f"Waiting for secret/{self.name} to be created...")
            time.sleep(5)

    def patch(self, resource_version, body):
        # resourceVersion in the patch makes the API server reject it with 409
        # when the Secret changed after it was read.
        body.setdefault("metadata", {})["resourceVersion"] = resource_version
        self._call("PATCH", json.dumps(body).encode("utf-8"))


def describe(signing_keys):
    """Return the public key ID and verify key of the first signing key."""
    key = signing_keys[0]
    key_id = f"{key.alg}:{key.version}"
    return key_id, encode_verify_key_base64(get_verify_key(key))


def parse(raw):
    try:
        text = base64.b64decode(raw, validate=True).decode("ascii")
        keys = read_signing_keys(line for line in text.splitlines() if line.strip())
    except Exception as error:  # noqa: BLE001 - any parse error means malformed
        raise ValueError(type(error).__name__) from None
    if not keys:
        raise ValueError("no keys")
    return keys


def created(metadata):
    stamp = datetime.datetime.strptime(metadata["creationTimestamp"], "%Y-%m-%dT%H:%M:%SZ")
    return stamp.replace(tzinfo=datetime.timezone.utc)


def predates(deployment, metadata):
    """True if the Synapse Deployment is clearly older than the Secret."""
    if deployment is None:
        return False
    age_gap = created(metadata) - created(deployment["metadata"])
    return age_gap.total_seconds() > DEPLOYMENT_GRACE_SECONDS


def protection_patch(annotations, key_id, verify_key):
    """Annotations and immutability that protect a stored key.

    Chart 1.2.0 rendered `signing.key: ""`. A client-side `kubectl apply`
    (Argo CD's default) remembers that in its last-applied annotation and would
    compute a deletion of the key from it, so `data` is dropped from there too.
    """
    patch = {ANNOTATION_KEY_ID: key_id, ANNOTATION_VERIFY_KEY: verify_key}
    last_applied = annotations.get(LAST_APPLIED)
    if last_applied:
        try:
            config = json.loads(last_applied)
        except ValueError:
            config = None
        if isinstance(config, dict) and "data" in config:
            del config["data"]
            patch[LAST_APPLIED] = json.dumps(config, separators=(",", ":"))
    return {"metadata": {"annotations": patch}, "immutable": True}


def reconcile(client, deployment_name, release_is_install, allow_generate_on_upgrade):
    secret = client.get()
    metadata = secret.get("metadata", {})
    annotations = metadata.get("annotations") or {}
    resource_version = metadata["resourceVersion"]
    immutable = secret.get("immutable") is True
    raw = (secret.get("data") or {}).get(DATA_KEY, "")
    recorded_id = annotations.get(ANNOTATION_KEY_ID)
    recorded_verify = annotations.get(ANNOTATION_VERIFY_KEY)

    if raw:
        try:
            key_id, verify_key = describe(parse(raw))
        except ValueError as error:
            fail(f"secret/{client.name} holds a malformed signing key ({error}). "
                 "It was left unchanged; restore a valid key from your backup.")
        if recorded_verify and recorded_verify != verify_key:
            fail(f"secret/{client.name} holds key {key_id}, but the Secret records "
                 f"{recorded_id}. It was left unchanged. If you replaced the key on "
                 "purpose, update or remove the annotations "
                 f"{ANNOTATION_KEY_ID} and {ANNOTATION_VERIFY_KEY}.")
        patch = protection_patch(annotations, key_id, verify_key)
        if (immutable and recorded_verify == verify_key
                and LAST_APPLIED not in patch["metadata"]["annotations"]):
            print(f"Signing key {key_id} is in place and protected.")
            return
        client.patch(resource_version, patch)
        print(f"Signing key {key_id} kept; recorded it and marked the Secret immutable.")
        return

    if recorded_verify:
        fail(f"secret/{client.name} no longer holds signing key {recorded_id} "
             f"(verify key {recorded_verify}). Restore it from your backup. "
             "A new key would change the server's identity, so none is generated.")
    if immutable:
        fail(f"secret/{client.name} is immutable but holds no signing key. "
             "Delete it and recreate it with your key.")
    if not allow_generate_on_upgrade:
        if not release_is_install:
            fail(f"secret/{client.name} holds no signing key during an upgrade. Restore "
                 "the key from your backup. For a server that never had a key, set "
                 "signingkey.job.allowGenerateOnUpgrade=true once.")
        if predates(client.deployment(deployment_name), metadata):
            fail(f"secret/{client.name} holds no signing key and is newer than "
                 f"deployment/{deployment_name}, so it was deleted and recreated. "
                 "Restore the key from your backup. A new key would change the "
                 "server's identity, so none is generated.")

    key = generate_signing_key("a_" + base64.b32encode(os.urandom(5)).decode("ascii")[:4])
    buffer = io.StringIO()
    write_signing_keys(buffer, [key])
    key_id, verify_key = describe([key])
    patch = protection_patch(annotations, key_id, verify_key)
    patch["data"] = {DATA_KEY: base64.b64encode(buffer.getvalue().encode("ascii")).decode("ascii")}
    client.patch(resource_version, patch)
    print(f"Generated signing key {key_id}, stored it and marked the Secret immutable.")


def main():
    client = SecretClient(os.environ["SECRET_NAME"])
    deployment_name = os.environ["DEPLOYMENT_NAME"]
    release_is_install = os.environ.get("RELEASE_IS_INSTALL") == "true"
    allow_generate_on_upgrade = os.environ.get("ALLOW_GENERATE_ON_UPGRADE") == "true"
    for _ in range(MAX_CONFLICTS):
        try:
            reconcile(client, deployment_name, release_is_install, allow_generate_on_upgrade)
            return
        except Conflict:
            print("The Secret changed while it was being updated; reading it again.")
            time.sleep(1)
    fail(f"secret/{client.name} kept changing; giving up after {MAX_CONFLICTS} attempts.")


if __name__ == "__main__":
    main()
