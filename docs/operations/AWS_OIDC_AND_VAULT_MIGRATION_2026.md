# AWS OIDC and Vault Migration (2026)

**Status: DESIGNED, NOT APPLIED.** Nothing in this document has been executed. It records
the verified state, the target architecture, and the exact steps to reach it once
authorisation exists.

Machine-readable state: `platform/vault-keys.json`. Enforced by
`scripts/verify_vault_read_sop.py`.

## 1. The defect being fixed

The platform holds two long-lived bearer credentials that should not exist:

| Credential | Where it lives | Failure mode |
|---|---|---|
| `AWS_ACCESS_KEY` / `AWS_SECRET_KEY` | environment | Static, unrotatable in practice, survives in chat logs and CI history |
| age identity | `nixos/secrets/conxian-platform.key` on local disk | Lose the file and every encrypted secret is permanently undecryptable, silently |

They are not two problems. They are the same problem: a secret whose usefulness outlives the
moment it was issued, guarded by a person remembering where it is.

OIDC replaces the first. A KMS-backed vault replaces the second. Neither fix is "guard the
secret better"; both make the long-lived secret stop existing.

## 2. Verified state (2026-12-22)

Checked directly on this machine, not recalled:

| Item | Result | How verified |
|---|---|---|
| AWS CLI | absent, installed to `~/.local/bin/aws` (v1.46.3) | `which aws`, then `pip install awscli` |
| `~/.aws/config` | does not exist | `ls ~/.aws` |
| Static key shape | `AKIA…` + 40 chars — well formed | length and prefix only |
| Static key validity | **`InvalidClientTokenId`** | `aws sts get-caller-identity` |
| Whitespace fault | ruled out | stripped values retried, same error |
| GitHub → AWS OIDC | **not configured** | no `role-to-assume`, `configure-aws-credentials`, or `AssumeRoleWithWebIdentity` anywhere |
| GitHub OIDC in use | only for Sigstore attestations | `release.yml`, `attestations-sign.yml` use `id-token: write` for `--certificate-oidc-issuer` |
| sops KMS backend | **not configured** | no `kms:` in `.sops.yaml` |
| AWS account id | **UNVERIFIED** | no live call possible; no committed ARN, no config, no public resource carries it |

The static key rejection is **expected, not a fault**. `AWS_SIGNING_STATE.md` in
`conxian-business` states the keys are deliberately invalid and must not be re-issued. Do not
"fix" this by minting a new access key.

## 3. Access path: IAM Identity Center is already OIDC

Human and agent access goes through IAM Identity Center in `eu-north-1`, profile
`conxian-agent`, using the device-code flow. Identity Center *is* an OIDC provider — the
browser authorisation yields a short-lived token, and `aws` exchanges it for temporary role
credentials.

**This is the correct mechanism and it needs no migration.** It needs one owner action: a
browser authorisation.

```bash
aws sso login --profile conxian-agent
```

The CLI prints a URL and a code. That is the "remote" login — the authorising browser does not
need to be on this machine.

### Blocker

`~/.aws/config` does not exist, so there is no `sso_start_url` to begin the device-code flow.
The start URL is the Identity Center portal, of the form
`https://d-XXXXXXXXXX.awsapps.com/start`. **It is not recorded anywhere on this machine.** The
login cannot be initiated until the owner supplies it.

Required, once, to create the profile:

```ini
# ~/.aws/config
[sso-session conxian]
sso_start_url = https://d-XXXXXXXXXX.awsapps.com/start
sso_region = eu-north-1
sso_registration_scopes = sso:account:access

[profile conxian-agent]
sso_session = conxian
sso_account_id = <ACCOUNT_ID>
sso_role_name = <role name shown in the portal>
region = eu-north-1
```

## 4. CI access: GitHub OIDC to an IAM role

Currently absent. CI cannot assume an AWS role, so any AWS-dependent job would need a static
key — which is why none exists today.

The repository already declares `id-token: write` for attestations, so the wiring pattern is
familiar.

```yaml
permissions:
  id-token: write
  contents: read

steps:
  - uses: aws-actions/configure-aws-credentials@v4
    with:
      role-to-assume: arn:aws:iam::<ACCOUNT_ID>:role/conxius-platform-ci
      aws-region: eu-north-1
```

Trust policy — scope `sub` to one repository and one branch. A wildcard here defeats the
purpose, because any fork could assume the role:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
      },
      "StringLike": {
        "token.actions.githubusercontent.com:sub": "repo:Conxian/conxius-platform:ref:refs/heads/dev"
      }
    }
  }]
}
```

## 5. Vault: replace the age key with KMS, keep age as break-glass

The current design requires a private key file to exist and to be protected for years. A KMS
backend removes that requirement: the key material never leaves KMS, and access is an IAM
decision that is logged.

`python-sops`/`sops` supports multiple recipients, which allows both at once:

```yaml
creation_rules:
  - path_regex: nixos/secrets/.*\.enc\.yaml$
    kms: arn:aws:kms:eu-north-1:<ACCOUNT_ID>:key/<key-id>
    age: age1aweuqht5d7nk5maqwq6t9vzs8rwedwjkkktlc8dyqet9y5vgmd2s0y4ckt
```

Either recipient can decrypt. That gives two properties at once:

- **Primary path** is `kms:Decrypt` under an IAM role — no long-lived key, and CloudTrail
  records every decryption attempt with an identity attached.
- **Break-glass** is the age identity, which can then be stored offline rather than on the
  deploy host, because it is no longer needed for routine reads.

### The tradeoff, stated plainly

A KMS-only vault cannot be decrypted without AWS reachability. That converts "AWS is down" into
"cannot deploy", which is a real availability dependency. The dual-recipient form is the reason
it is acceptable: the age key remains a genuine fallback for the case where AWS is the problem.

Cost: one KMS key is $1/month plus request charges, inside the existing credit.

### KMS key policy for CI decryption

```json
{
  "Effect": "Allow",
  "Principal": { "AWS": "arn:aws:iam::<ACCOUNT_ID>:role/conxius-platform-ci" },
  "Action": ["kms:Decrypt", "kms:DescribeKey"],
  "Resource": "*"
}
```

Grant `kms:Encrypt` only to the role that writes secrets, not to every reader.

## 6. Ordered steps

Each step is verifiable before the next begins.

1. **Owner supplies the Identity Center start URL.** Nothing else can start without it.
2. `aws sso login --profile conxian-agent`, authorised in a browser. Verify with
   `aws sts get-caller-identity`.
3. **Read the account id off that output and use it.** Every ARN in this document is written as
   `<ACCOUNT_ID>` on purpose: this file must never be the source of an account id. Substitute the
   value the API returns, and nothing else.
4. Create the KMS key in `eu-north-1`. Record its ARN.
5. Add `kms:` to `.sops.yaml` alongside the existing `age:` recipient. Do **not** remove `age:`
   yet.
6. Encrypt one real secret: `sops -e nixos/secrets/production.enc.yaml`. This is the artifact
   whose absence keeps the vault `operable: false`.
7. Decrypt it twice — once with the age identity moved aside, once via KMS only. If the
   age-only path is untested, the break-glass claim is unproven.
8. Move the age identity offline. It is now recovery material, not operational.
9. Create the CI role and trust policy from section 4, scoped to `refs/heads/dev`.
10. Wire `configure-aws-credentials` into one workflow and confirm it can read the KMS key.
    Do not widen the trust policy to make it work; narrow the workflow instead.

## 7. What must not change

- **Do not re-issue a static access key.** The invalidity is deliberate. A static key in CI is
  the exact thing this migration removes.
- **The vault stays `operable: false` until step 6 completes.** A recipient is not a secret.
- **No secret value enters this document, a chat message, or a workflow file.** Steps above
  name paths and ARNs only.

## 8. Open questions for the owner

1. Identity Center start URL — required before anything else.
2. Role name for `conxian-agent` in the portal.
3. Whether CI actually needs AWS access yet. If no workflow needs KMS, step 9 can wait, and the
   OIDC work shrinks to sections 3 and 5.
4. **The AWS account id.** It is not recorded anywhere verifiable. An earlier draft of this
   document asserted one, carried over from a prior session's notes rather than from a live call;
   it was removed because a confident wrong id is worse than a blank one — it invites creating
   roles and KMS keys in the wrong account, or trusting a document over the API. `sts
   get-caller-identity` after step 2 is the only acceptable source.
