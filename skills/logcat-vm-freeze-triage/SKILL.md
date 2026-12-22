---
name: logcat-vm-freeze-triage
description: "Emulator flow hangs minutes / ANR / gRPC DEADLINE_EXCEEDED: use saved device-logcat kernel markers to prove a whole-guest-VM freeze before blaming app code, and record a scenario as failed with a proven external cause instead of rerunning it to green."
---

# Triage a hang/ANR from saved device-logcat: whole-VM freeze vs app fault

Use when a saved per-flow `device-logcat.txt` covers a window where a flow hung one to four minutes (ANR dialog, `DeviceServerDiedException`/`DEADLINE_EXCEEDED`, a request that returned after ~120 s) and the question is "product code or environment". Do not rerun the test environment for attribution; the kernel lines in logcat decide it.

## Steps

1. Grep the kernel markers: `grep -n -E "rcu_preempt|lockup|clocksource|Long readout" device-logcat.txt`. `rcu_preempt kthread timer wakeup didn't happen for N jiffies` (N/250 = seconds at HZ=250) and `clocksource: Long readout interval ... cs_nsec: <ns>` give the freeze length directly; `BUG: soft lockup - CPU#n stuck ... 100% system` names the stuck guest thread.
2. Grep the scheduler markers: `grep -n "Slow delivery took" device-logcat.txt`. Equal delays (~same N×1000 ms) reported at the same second by several system_server handlers (`main`, `android.bg`, `appscheduling.default`, `wmshell.main`) prove the whole guest stopped, not one process; the delay value minus the report timestamp gives the freeze start.
3. Read the ANR block (`grep -n "ANR in"`, then the following ~30 lines). `Load: 17+` on a 4-vCPU guest with `CPU usage ... <10% TOTAL` over the window means a full run queue with no execution - starvation, not busy code. If the app PID is absent from the pre-ANR consumer list and appears only in the `CPU usage ... later` window (ANR dump, JIT catch-up), the app was a victim.
4. For `Reason: No response to onStartJob`, check the worker outcome right after the freeze: `grep -n "WM-WorkerWrapper" device-logcat.txt`. `Worker result SUCCESS` logged seconds-to-milliseconds before the `ANR in` line proves the job ran fine once scheduled - the ANR is the system's post-freeze timeout bookkeeping, not an app defect.
5. Corroborate with rendering: `grep -n "Davey!" device-logcat.txt` - frame durations of tens/hundreds of seconds in several unrelated processes (launcher, wmshell, the app) confirm a guest-wide stop; `Faking VSYNC due to driver stall` points at the emulated graphics stack.
6. State the boundary honestly: guest logs cannot separate host vCPU starvation (steal) from a guest kernel stall in graphics/virtio. If both are plausible, write "undecidable from the guest: host metrics (loadavg, steal) are needed for the window <timestamps>" instead of guessing, and name the exact window.

## A scenario failed for a proven external cause stays failed, with the reason

When the markers above prove a whole-VM freeze, the affected scenario is recorded in the final report as **failed with the cause named** and a reference to the analysis - not rerun until it turns green.

- A green rerun after a proven freeze does not cancel the failure: it only shows the freeze does not happen every time, and hiding the failure understates the environment risk of the whole pass.
- Do not start the deeper diagnosis (a dedicated run with host metrics) inside the current verification: it changes the scope and holds shared resources. Ask whoever owns the environment; if approved, it runs separately with its own result.
- While that decision is pending, continue the rest of the pass unchanged; the pending question blocks only the affected scenario's verdict, not the other groups.

## Check it worked

The verdict cites line numbers for the freeze length (rcu/clocksource), the system-wide Slow delivery set, and the app's CPU absence or worker SUCCESS; "product" is claimed only when the app appears as the dominant pre-ANR CPU consumer with its own blocking frames. No rerun is used as evidence.
