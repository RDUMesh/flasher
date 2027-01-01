# RDUMesh flasher

## Keep flashing uninterrupted

A clean user experience comes first. Put all choices and their consequences
before the user starts. Explain what will be replaced, erased or preserved
beside the relevant control. Starting the operation authorizes every step
implied by those choices.

- Run every subsequent step unattended, including new steps. Do not add
  popups, approvals, acknowledgements, review screens, forced downloads or
  pauses that require another click. Moving a prompt inline still interrupts
  the user.
- Show progress and results on the page. Run safety checks and verify
  readback automatically. If a check fails, stop before dependent writes
  and explain how to recover. Never ask the user to approve a failed check.
- Reconnect automatically when possible. Request browser device access only
  when the browser requires it. Resume from the pending step without repeating
  completed writes or asking the user to confirm earlier choices.

## Validate sequence before merge

Before merging any new or reordered step, test the complete affected paths
on the proposed revision. Extend the simulated USB or browser tests to assert
the actual order of operations, including what must finish before each write.
Check that the normal path completes without extra interaction, a failed
prerequisite prevents dependent writes, and reconnect resumes at the right
step. Verify that settings the user chose to keep remain unchanged.

For example, a RAK4631 repeater update with rule replacement must verify
the packages before writing, install OTAFIX before Cascade, verify the
bootloader and firmware before replacing rules, then read the rules back
before reporting success. Preserve the name and password.

Record the paths tested and results in the PR. Distinguish simulated tests
from physical radio tests. Post-merge production checks cannot substitute
for testing the sequence before merge.
