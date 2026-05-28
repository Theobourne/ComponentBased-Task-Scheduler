"""
basic_usage.py
==============
A simple, quick-start guide showing how to set up ComponentBased Task Scheduler,
schedule jobs, and start/stop execution in under 1 minute.
"""

import datetime
import sys
import time

# Ensure source package can be found if running directly from project root
sys.path.insert(0, "src")

from taskscheduler import Scheduler


# 1. Define simple callable tasks
def greet(name: str) -> None:
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] Hello, {name}!")


def main() -> None:
    print("--- ComponentBased Task Scheduler Basic Quickstart Guide ---")

    # 2. Instantiate the thread-safe scheduler
    scheduler = Scheduler(max_workers=2)

    # 3. Schedule an instantaneous, one-off job
    print("Scheduling immediate greeting...")
    scheduler.add_job(
        job_id="greet-alice",
        func=greet,
        args=("Alice",),
    )

    # 4. Schedule a recurring, periodic job (every 2 seconds)
    print("Scheduling recurring greeting every 2 seconds...")
    scheduler.add_job(
        job_id="greet-bob-periodic",
        func=greet,
        args=("Bob",),
        interval=datetime.timedelta(seconds=2),
    )

    # 5. Start the scheduler background runner loop
    print("Starting background scheduler...")
    scheduler.start()

    # Let it run for 5 seconds (allows 'greet-alice' to run and 'greet-bob' to run twice)
    print("Sleeping main thread for 5 seconds...")
    time.sleep(5)

    # 6. Shut down work threads cleanly
    print("Shutting down background scheduler...")
    scheduler.shutdown(wait=True)

    # Check total statistics accumulated during session
    stats = scheduler.get_stats()
    print("\nSession Complete. Component Statistics Collected:")
    for metric, val in stats.items():
        print(f" - {metric}: {val}")


if __name__ == "__main__":
    main()
