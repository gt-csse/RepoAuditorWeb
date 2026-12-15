# Classic Tokens
Use a classic [Personal Access Token (PAT)](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) only when a fine-grained token cannot reach the repository you audit:

- a private repository owned by another user
- a repository owned by an organization in which you are an outside collaborator
- a repository owned by an organization that blocks fine-grained tokens

If an organization blocks both token types, you cannot audit its private repositories.

## Creating a Classic Token
1. Follow GitHub's steps for [creating a personal access token (classic)](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens#creating-a-personal-access-token-classic).
2. Select the `repo` scope.
3. If the organization uses SAML single sign-on, [authorize the token](https://docs.github.com/en/enterprise-cloud@latest/authentication/authenticating-with-saml-single-sign-on/authorizing-a-personal-access-token-for-use-with-saml-single-sign-on) for that organization.

## Limitations
- A classic token can only see what its owner's role on the repository allows, so the [required repository roles](https://github.com/gt-csse/RepoAuditorWeb/blob/main/README.md#pat-permissions) still apply.
- Auditing another user's account with `/*` lists only their public repositories, so audit their private repositories by url.
