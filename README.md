# Cloud resume, English and German

My resume as a static site, built for AWS. The pages live in a private S3 bucket, CloudFront serves them, and a Lambda function counts visits. Terraform defines every resource and GitHub Actions deploys on each push to `main`.

The AWS stack is not deployed. The live copy runs on GitHub Pages at https://jeelswami.github.io/cloud-resume/, because Pages costs nothing and AWS can't promise that. CI formats and validates the Terraform on every push, and the visit counter's unit tests run there too. See [Where it runs today](#where-it-runs-today).

```
visitor ── CloudFront ──┬── /en/, /de/, /assets/   private S3 bucket (origin access control)
              │         └── /api/visits            Lambda function URL (IAM auth) ── DynamoDB
              └── CloudFront Function: "/" redirects to /de/ or /en/ by Accept-Language
```

## How the pieces work

The two language versions are separate pages at `/en/` and `/de/`, each built from one JSON file in `content/`. `site/build.py` renders them with the Python standard library, so there's no Node toolchain. The build fails if the two JSON files differ in structure, which keeps one language from falling behind the other.

A request for `/` never reaches S3. A CloudFront Function reads the `Accept-Language` header and redirects to the better match, with English as the fallback. The same function turns `/de/` into `/de/index.html`, because a private bucket behind origin access control has no index documents.

The visit counter is a Python Lambda function behind `/api/visits` on the same domain, so the page needs no CORS setup. CloudFront signs each request to the function URL, and the function URL rejects anything unsigned. Each visitor counts once per day. To do that the function stores a SHA-256 digest of the date, a secret salt, the IP address and the user agent, and DynamoDB deletes the digest after 48 hours. The table never holds an IP address, and the site sets no cookies.

GitHub Actions gets AWS credentials through OIDC. The repository stores no access keys, and the deploy role trusts only runs on the `main` branch of this repository.

## Where it runs today

`.github/workflows/pages.yml` builds the site with `BASE_PATH=/cloud-resume` and publishes `dist/` to GitHub Pages on each push to `main`. Pages has no edge function and no Lambda, so two things differ from the AWS design: the root page picks the language with one line of JavaScript, and the visit counter stays hidden because `/api/visits` doesn't exist.

The AWS deploy workflow skips itself until the repository variables from the bootstrap stack exist. [First deployment](#first-deployment) describes how to switch it on.

## Layout

| Path | Contents |
|---|---|
| `content/en.json`, `content/de.json` | Resume text. Edit these to change the site. |
| `site/` | Build script, stylesheet, counter script |
| `lambda/` | Visit counter and its unit tests |
| `infra/` | Main Terraform stack: S3, CloudFront, Lambda, DynamoDB |
| `infra/bootstrap/` | One-time stack: state bucket and the GitHub deploy role |
| `.github/workflows/` | `ci.yml` for pull requests, `pages.yml` for GitHub Pages, `deploy.yml` for AWS |

## Work on it locally

```bash
python3 -m unittest discover -s lambda/tests -v
```

```bash
python3 site/build.py
```

```bash
python3 -m http.server 8765 --directory dist
```

Then open http://localhost:8765/en/. The visit counter stays hidden locally because there's no `/api/visits`.

## First deployment

You need an AWS account, Terraform 1.11 or newer and the AWS CLI.

1. Push this folder to a GitHub repository.
2. Apply the bootstrap stack once from your own machine, with admin credentials:

   ```bash
   cd infra/bootstrap && terraform init && terraform apply -var github_repository=OWNER/REPO
   ```

   It prints `state_bucket` and `deploy_role_arn`. If the account already has a GitHub OIDC provider, add `-var create_oidc_provider=false`.
3. In the repository settings, under Secrets and variables, Actions, Variables, create `AWS_ROLE_ARN` and `TF_STATE_BUCKET` from those two outputs. `AWS_REGION` is optional and defaults to `eu-central-1`.
4. Push to `main`. The Deploy workflow applies the main stack, builds the site, uploads it and prints the address in the run summary. The first run takes several minutes while CloudFront creates the distribution.

For a custom domain, request an ACM certificate in `us-east-1`, set the repository variables `DOMAIN_NAME` and `ACM_CERTIFICATE_ARN`, and point a CNAME at the `cloudfront_domain_name` output.

To apply the main stack by hand, copy `infra/backend.hcl.example` to `infra/backend.hcl`, fill in the bucket, and run `terraform init -backend-config=backend.hcl` inside `infra/`.

## Cost

A resume's traffic fits inside the always-free allowances of CloudFront and Lambda. DynamoDB on-demand bills per request, which comes to cents at this volume, and S3 storage for a few kilobytes of HTML rounds to zero. Set a budget alarm anyway.

## Take it down

Empty the site bucket, then run `terraform destroy` in `infra/`. The state bucket in `infra/bootstrap/` has `prevent_destroy` set, so remove that line first if you want it gone too.
