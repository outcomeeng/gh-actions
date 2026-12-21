# ISSUES — self-test-harness

## 1. The self-test caller's comment describes a project settings file the repository no longer has

`.github/workflows/outcomeeng-repo.yml`, this repository's self-test caller of
`outcomeeng.yml`, explains its `use_project_plugins` default by pointing at
gh-actions's own `.claude/settings.json`. It says that file enables
`prose@outcomeeng` and `product-tree@outcomeeng`, and it tells readers to
register marketplaces there to exercise the plugin-install path.

The repository has no `.claude/settings.json`. Its last version enabled
neither of those plugins: it declared only the retired `outcomeeng/plugins`
marketplace and three plugins resolved through it, and it was removed for that
reason. The comment therefore sends a reader to a file that does not exist.

Resolve by restating the comment for a repository with no project settings
file, for example:

```yaml
# gh-actions has no .claude/settings.json, and `use_project_plugins`
# defaults to false on `outcomeeng.yml`, so this self-test exercises the
# trigger/auth plumbing without installing project plugins. To exercise
# the plugin-install path end-to-end, set `use_project_plugins: true`
# below AND add a `.claude/settings.json` that lists the plugins under
# `enabledPlugins` and their marketplaces under `extraKnownMarketplaces`.
```
