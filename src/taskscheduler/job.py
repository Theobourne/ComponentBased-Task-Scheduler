"""
taskscheduler.job
=================
Data model and configuration classes for scheduled jobs in the ComponentBased Task Scheduler.
"""

from __future__ import annotations

import datetime
from enum import Enum, auto
from typing import Any, Callable, Dict, Optional


class JobStatus(Enum):
    """Represents the operational state of a scheduled Job."""

    PENDING = auto()  # Waiting for scheduled execution
    RUNNING = auto()  # Currently executing under worker dispatch
    PAUSED = auto()   # Temporarily suspended (will not trigger next execution)
    FINISHED = auto() # Completed all run limits, will no longer trigger


class Job:
    """
    Represents a scheduled unit of work.

    Parameters
    ----------
    job_id : str
        Unique identifier for the job.
    func : Callable[..., Any]
        The python callable to execute.
    args : tuple or None
        Positional arguments to pass to the function.
    kwargs : dict or None
        Keyword arguments to pass to the function.
    interval : datetime.timedelta or None
        Duration threshold for recurring tasks. If None, job is run once (or modified manually).
    start_time : datetime.datetime or None
        The earliest time the job can execute. Defaults to now.
    max_runs : int or None
        Limit on occurrences. If None, runs indefinitely.
    """

    def __init__(
        self,
        job_id: str,
        func: Callable[..., Any],
        args: Optional[tuple] = None,
        kwargs: Optional[Dict[str, Any]] = None,
        interval: Optional[datetime.timedelta] = None,
        start_time: Optional[datetime.datetime] = None,
        max_runs: Optional[int] = None,
    ) -> None:
        self.id = job_id
        self.func = func
        self.args = args or ()
        self.kwargs = kwargs or {}
        self.interval = interval
        self.start_time = start_time or datetime.datetime.now(datetime.timezone.utc)
        self.max_runs = max_runs

        # State fields
        self.status = JobStatus.PENDING
        self.run_count = 0
        self.last_run_start: Optional[datetime.datetime] = None
        self.last_run_end: Optional[datetime.datetime] = None
        self.last_run_duration: Optional[float] = None
        self.last_run_success: Optional[bool] = None
        self.last_run_exception: Optional[str] = None

        # Next run schedule
        self.next_run_time: Optional[datetime.datetime] = self.start_time

    def compute_next_run(self, from_time: datetime.datetime) -> None:
        """
        Calculates when the job should next execute based on the reference time.
        """
        if self.status == JobStatus.PAUSED:
            self.next_run_time = None
            return

        if self.max_runs is not None and self.run_count >= self.max_runs:
            self.status = JobStatus.FINISHED
            self.next_run_time = None
            return

        if self.interval is None:
            # Run once job
            if self.run_count > 0:
                self.status = JobStatus.FINISHED
                self.next_run_time = None
            else:
                self.next_run_time = self.start_time
            return

        # Recurring job
        if self.run_count == 0:
            self.next_run_time = self.start_time
            return

        # Move forward by intervals until we are past from_time
        candidate = self.start_time
        while candidate <= from_time:
            candidate += self.interval
        self.next_run_time = candidate

    def pause(self) -> None:
        """Suspends trigger evaluation for this job."""
        if self.status in (JobStatus.PENDING, JobStatus.RUNNING):
            self.status = JobStatus.PAUSED
            self.next_run_time = None

    def resume(self, reference_time: datetime.datetime) -> None:
        """Resumes trigger evaluation."""
        if self.status == JobStatus.PAUSED:
            self.status = JobStatus.PENDING
            self.compute_next_run(reference_time)

    def __repr__(self) -> str:
        return (
            f"Job(id={self.id!r}, status={self.status.name}, runs={self.run_count}, "
            f"next_run={self.next_run_time})"
        )
