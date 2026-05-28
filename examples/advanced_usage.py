"""
advanced_usage.py
=================
Shows advanced usage of ComponentBased Task Scheduler, demonstrating exception
reporting, run limits, job status retrieval, metrics parsing, and pausing/resuming jobs.
"""

import datetime
import sys
import time

sys.path.insert(0, "src")

from taskscheduler import Scheduler, JobStatus


def compute_square(n: int) -> int:
    result = n * n
    print(f"[Worker] Computed square of {n} = {result}")
    return result


def critical_backup() -> None:
    print("[Backup Worker] Initiating critical daily server backup...")
    # Simulate a network/disk dynamic timeout error
    raise IOError("Failed to acquire network lease lock on target S3 bucket.")


def main() -> None:
    print("--- ComponentBased Task Scheduler Robust Enterprise Usage Guide ---")
    scheduler = Scheduler(max_workers=4)

    # 1. Schedule a limited job (run maximum of 3 times)
    print("\nAdding Job 'calc-square': runs up to 3 times, every 1s.")
    scheduler.add_job(
        job_id="calc-square",
        func=compute_square,
        args=(12,),
        interval=datetime.timedelta(seconds=1),
        max_runs=3,
    )

    # 2. Schedule a failing task to test exception capture & reporting
    print("Adding Job 'backup-task': runs once, will fail dynamically.")
    scheduler.add_job(
        job_id="backup-task",
        func=critical_backup,
    )

    scheduler.start()

    # Wait for execution of backup task and some ticks of calc-square
    time.sleep(1.5)

    # 3. Retrieve runtime statistics and specific state profiles
    print("\nPolling scheduler state middle of progress:")
    j_square = scheduler.get_job("calc-square")
    print(f"Job 'calc-square' details:")
    print(f" - Status: {j_square.status.name}")
    print(f" - Executions completed: {j_square.run_count}")
    print(f" - Next scheduled execution: {j_square.next_run_time}")

    # Check status of the failing task
    j_backup = scheduler.get_job("backup-task")
    print(f"\nJob 'backup-task' error log:")
    print(f" - Failed? {not j_backup.last_run_success}")
    print(f" - Captured Exception: {j_backup.last_run_exception}")

    # 4. Demonstrate manual control dynamics: Pause & Resume
    print("\nPausing 'calc-square' before its final limit execution...")
    scheduler.pause_job("calc-square")

    # Leave it paused for 2 seconds to prove it won't fire
    print("Sleeping 2 seconds while job is paused...")
    time.sleep(2)
    print(f" - 'calc-square' execution count is still: {scheduler.get_job('calc-square').run_count}")

    # Resume and let it finish its remaining runs
    print("Resuming 'calc-square' to complete its workflow...")
    scheduler.resume_job("calc-square")

    time.sleep(2)  # Give time to reach max_runs limit

    final_square_state = scheduler.get_job("calc-square")
    print(f"Final 'calc-square' status: {final_square_state.status.name}")
    print(f"Total executions recorded: {final_square_state.run_count}")

    print("\nShutting down scheduler...")
    scheduler.shutdown()

    # Print Final Statistics
    stats = scheduler.get_stats()
    print("\nFinal Statistics Summary:")
    for metric, val in stats.items():
        print(f" - {metric}: {val}")


if __name__ == "__main__":
    main()
