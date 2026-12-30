- A new terminal no longer starts the hub: `hub init` writes the scripts of Ctrl+G and Ctrl+O in `~/.hub/shell`, and the
  profile reads them there. Run `hub init`, then replace the line of your profile by the one it shows; `hub doctor` says
  when a profile still has the slower line, which goes on working. After an upgrade, the first Ctrl+G or Ctrl+O brings
  the scripts up to date.
- Every command starts faster: the hub loads the command you name, no longer all of them.
