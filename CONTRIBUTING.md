# Contributing to Radio Bridge V2

Human and AI contributors follow [AGENTS.md](AGENTS.md). Read [handover](docs/HANDOVER.md) and the relevant feature design before coding.

1. Obtain repository access from the owner using your own GitHub account. Connect your own AI tool to GitHub and grant access to this private repository if desired. No credential sharing.
2. Clone develop: git clone -b develop https://github.com/JasieK-13/RADIO-BRIDGE-V2.git
3. Check open issues/PRs and comment what you intend to work on.
4. Create a branch from latest develop: git switch develop; git pull --ff-only; git switch -c feature/short-task-name.
5. Make scoped changes, run tests, add tests for new behavior, update docs/journal.
6. Push your branch and open PR into develop. Include summary, test commands/results, platform, limitations, and next steps. Ask another contributor/owner to review.
7. After approval, merge only into develop. Main release promotion is owner decision.

Keep old design documents for context; latest approved decisions take precedence. Do not commit actual RF traffic, personal GPS, credentials or decoder binaries. All new tests use synthetic or explicitly authorized fixtures.
