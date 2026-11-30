# Contributing to Radio Bridge V2

Human and AI contributors follow [AGENTS.md](AGENTS.md). Read [handover](docs/HANDOVER.md) and the relevant feature design before coding.

1. Obtain repository access from the owner using your own GitHub account. Connect your own AI tool to GitHub and grant access to this private repository if desired. No credential sharing.
2. Clone develop: git clone -b develop https://github.com/JasieK-13/RADIO-BRIDGE-V2.git
3. Check open issues/PRs and comment what you intend to work on.
4. Create a branch from latest develop: git switch develop; git pull --ff-only; git switch -c feature/short-task-name.
5. Make scoped changes, run tests, add tests for new behavior, update docs/journal.
6. Push your branch and open PR into develop. Include summary, test commands/results, platform, limitations, and next steps. Ask another contributor/owner to review.
7. After approval, merge only into develop. Main release promotion is owner decision.

## Commit signing

GitHub flags unsigned commits as unverified. Sign commits with SSH:

- Generate a signing key once: `ssh-keygen -t ed25519 -C "ID+username@users.noreply.github.com" -f ~/.ssh/id_ed25519_github_signing` (use your own GitHub user ID; find it at https://api.github.com/users/&lt;you&gt;).
- Add the public key to GitHub as a **Signing key** (Settings → SSH and GPG keys → New SSH key → Key type: Signing).
- Configure git locally:
  - `git config gpg.format ssh`
  - `git config user.signingkey ~/.ssh/id_ed25519_github_signing.pub`
  - `git config commit.gpgsign true`
- Optional local verification: put `email keytype key comment` lines in `~/.ssh/allowed_signers` and `git config gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers`.
- Existing unsigned commits stay unverified; new signed commits show Verified once the public key is registered. PR squash-merges are signed by GitHub.

Keep old design documents for context; latest approved decisions take precedence. Do not commit actual RF traffic, personal GPS, credentials or decoder binaries. All new tests use synthetic or explicitly authorized fixtures.
