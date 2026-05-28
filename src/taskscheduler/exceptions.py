"""
taskscheduler.exceptions
========================
Custom exception hierarchy for the ComponentBased Task Scheduler.
"""


class CronFlowError(Exception):
    """Base class for all CronFlow exceptions."""


class DuplicateJobError(CronFlowError):
    """Raised when attempting to add a job with an ID that already exists."""

    def __init__(self, job_id: str) -> None:
        self.job_id = job_id
        super().__init__(f"Job with ID '{job_id}' already exists in the scheduler.")


class JobNotFoundError(CronFlowError):
    """Raised when an operation is performed on a non-existent job ID."""

    def __init__(self, job_id: str) -> None:
        self.job_id = job_id
        super().__init__(f"Job with ID '{job_id}' was not found.")


class SchedulerStateError(CronFlowError):
    """Raised when trying to perform an invalid state transition on the scheduler."""
