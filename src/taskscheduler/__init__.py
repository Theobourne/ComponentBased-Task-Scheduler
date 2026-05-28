"""
ComponentBased Task Scheduler
==============================
A lightweight, thread-safe background task scheduler component for Python applications.

Provides simple class execution interface, custom exceptions, job state,
and thread isolation models.
"""

from taskscheduler.exceptions import CronFlowError, DuplicateJobError, JobNotFoundError, SchedulerStateError
from taskscheduler.job import Job, JobStatus
from taskscheduler.scheduler import Scheduler

__all__ = [
    "CronFlowError",
    "DuplicateJobError",
    "JobNotFoundError",
    "SchedulerStateError",
    "Job",
    "JobStatus",
    "Scheduler",
]

__version__ = "1.0.0"
