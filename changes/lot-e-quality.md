- `hub update` installs the latest version with the tool that installed this one (pip, pipx or uv); `--check` only
  says whether there is one. On Windows it goes on in a new window, since hub cannot be replaced while it runs.
- Each version comes with packages on its GitHub release: a wheel for pipx or uv, and a Windows program that scoop
  installs without Python.
- More secrets are recognised, so left out of `hub history` and refused by `hub add`: tokens of some thirty services,
  passwords in an address (`redis://:password@host`), `curl -u user:password`, `mysql -p`, `sshpass`, `docker login -p`,
  basic authentication headers, webhooks and signed addresses, PGP and PuTTY private keys.
- A command that names its secret instead of holding it (`--token $TOKEN`, `--password {{password}}`) is no longer taken
  for a leak.
- `hub doctor` says how hub was installed.
