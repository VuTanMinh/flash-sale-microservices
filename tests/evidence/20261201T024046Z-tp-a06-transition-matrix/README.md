# TP-A06: order state transition matrix on the locked code

Run: 2026-12-01 02:40:46 UTC (stamp 20261201T024046Z).

Code: a fresh clone of the repository checked out at the tag `code-lock-2026-11-27`
(commit 2ca8929091877c7c7b2851cb0de8372a1547e3e9), with no local changes. The clone was opened
through the drive letter T:, which is the path recorded in the log and the trx file.
Packages were restored from the local NuGet cache only (`--source` set to that cache), and the
tests use in-memory SQLite, so no container was started.

Command (from T:\, after `dotnet restore`):

    dotnet test tests\FlashSale.OrderService.Tests\FlashSale.OrderService.Tests.csproj --no-restore
      --filter "FullyQualifiedName~OrderStateBehaviourTests" --logger "trx;LogFileName=tp-a06.trx"

Result: 48 passed, 0 failed, 0 skipped (`dotnet-test.log`, `tp-a06.trx`).

What the matrix covers: `Every_transition_pair_is_either_legal_or_throws` runs once for every pair
of the six-state model whose source state can occur. That gives 5 source states, because
`ProcessingFailed` has no inbound transition, times 6 target states: 30 pairs, all passed. The four
legal pairs succeed and the other 26 throw `InvalidOrderStateTransitionException`. The other 18 cases
in the class are the duplicate, stale, conflicting and unknown-order event tests.

Earlier evidence for TP-A06, `20261001T123816Z-unit-tests.trx`, is from the four-state model
before `Processing` and `ProcessingFailed` were added. It covered a 4 x 4 matrix.
