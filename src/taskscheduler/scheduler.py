"""
taskscheduler.scheduler
=======================
Main scheduling execution engine that monitors and dispatches jobs.
"""

from __future__ import annotations

import datetime
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Any, Callable, Dict, List, Optional

from taskscheduler.exceptions import DuplicateJobError, JobNotFoundError, SchedulerStateError
from taskscheduler.job import Job, JobStatus

logger = logging.getLogger("taskscheduler")


class Scheduler:
    """
    CronFlow thread-safe task scheduler.

    Manages job scheduling, thread pool dispatch execution, task state tracking, Logging,
    and thread safety invariants.
    """

    def __init__(self, max_workers: int = 4) -> None:
        self._max_workers = max_workers
        self._jobs: Dict[str, Job] = {}
        self._executor: Optional[ThreadPoolExecutor] = None
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock() # Reentrant lock is important for recursive/nested calls

        # Statistics
        self._stats = {
            "total_jobs_added": 0,
            "total_executions": 0,
            "successful_executions": 0,
            "failed_executions": 0,
        }

    # ------------------------------------------------------------------
    # Job mutations (Thread safe)
    # ------------------------------------------------------------------

    def add_job(
        self,
        job_id: str,
        func: Callable[..., Any],
        args: Optional[tuple] = None,
        kwargs: Optional[Dict[str, Any]] = None,
        interval: Optional[datetime.timedelta] = None,
        start_time: Optional[datetime.datetime] = None,
        max_runs: Optional[int] = None,
    ) -> Job:
        """Adds a job to the scheduler. Thread-safe."""
        with self._lock:
            if job_id in self._jobs:
                raise DuplicateJobError(job_id)

            now_utc = datetime.datetime.now(datetime.timezone.utc)
            job = Job(
                job_id=job_id,
                func=func,
                args=args,
                kwargs=kwargs,
                interval=interval,
                start_time=start_time,
                max_runs=max_runs,
            )
            job.compute_next_run(now_utc)
            self._jobs[job_id] = job
            self._stats["total_jobs_added"] += 1
            logger.info("Added job '%s', next execution: %s", job_id, job.next_run_time)
            return job

    def remove_job(self, job_id: str) -> None:
        """Removes a job from the scheduler. Thread-safe."""
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(job_id)
            del self._jobs[job_id]
            logger.info("Removed job '%s'", job_id)

    def pause_job(self, job_id: str) -> None:
        """Temporarily pauses a job's execution. Thread-safe."""
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(job_id)
            self._jobs[job_id].pause()
            logger.info("Paused job '%s'", job_id)

    def resume_job(self, job_id: str) -> None:
        """Resumes a paused job. Thread-safe."""
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(job_id)
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            self._jobs[job_id].resume(now_utc)
            logger.info("Resumed job '%s', next execution: %s", job_id, self._jobs[job_id].next_run_time)

    def get_job(self, job_id: str) -> Job:
        """Retrieves matching job instance. Returns a copy to preserve safety."""
        with self._lock:
            if job_id not in self._jobs:
                raise JobNotFoundError(job_id)
            return self._jobs[job_id]

    def list_jobs(self) -> List[Job]:
        """Lists metadata of all registered jobs. Thread-safe."""
        with self._lock:
            return list(self._jobs.values())

    def get_stats(self) -> Dict[str, Any]:
        """Returns statistical metrics. Thread-safe."""
        with self._lock:
            return dict(self._stats)

    # ------------------------------------------------------------------
    # Scheduler lifecycle management
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Starts the job execution thread pool and internal monitoring loop."""
        with self._lock:
            if self._running:
                raise SchedulerStateError("Scheduler is already running.")

            self._running = True
            self._executor = ThreadPoolExecutor(
                max_workers=self._max_workers, thread_name_prefix="CronFlow-Worker"
            )
            self._monitor_thread = threading.Thread(
                target=self._run_loop, name="CronFlow-Monitor", daemon=True
            )
            self._monitor_thread.start()
            logger.info("Scheduler started with %d workers.", self._max_workers)

    def shutdown(self, wait: bool = True) -> None:
        """Stops the scheduler loop and shuts down thread executor."""
        with self._lock:
            if not self._running:
                return
            self._running = False

        if self._monitor_thread:
            self._monitor_thread.join(timeout=2.0)

        with self._lock:
            if self._executor:
                self._executor.shutdown(wait=wait)
                self._executor = None
            logger.info("Scheduler successfully shut down.")

    @property
    def is_running(self) -> bool:
        """Return True if scheduler monitoring loop is active."""
        with self._lock:
            return self._running

    # ------------------------------------------------------------------
    # Core loop monitoring & dispatch mechanics
    # ------------------------------------------------------------------

    def _run_loop(self) -> None:
        """Internal background loop running on dedicated monitor thread."""
        while True:
            with self._lock:
                if not self._running:
                    break

            try:
                self._dispatch_due_jobs()
            except Exception as e:
                logger.error("Exception in CronFlow main dispatcher loop: %s", e, exc_info=True)

            time.sleep(0.1) # Check schedule every 100ms for responsiveness

    def _dispatch_due_jobs(self) -> None:
        """Evaluates triggers and offloads eligible tasks to worker threads."""
        now_utc = datetime.datetime.now(datetime.timezone.utc)

        with self._lock:
            for job in self._jobs.values():
                if (
                    job.status == JobStatus.PENDING
                    and job.next_run_time is not None
                    and job.next_run_time <= now_utc
                ):
                    # Flag as running to avoid duplicate triggers while executor is queued
                    job.status = JobStatus.RUNNING
                    job.last_run_start = now_utc

                    # Increment and submit
                    self._stats["total_executions"] += 1
                    assert self._executor is not None
                    self._executor.submit(self._execute_job, job, now_utc)

    def _execute_job(self, job: Job, run_time: datetime.datetime) -> None:
        """Execution task worker wrapper executed in thread pool."""
        logger.debug("Executing Job '%s' on core thread wrapper.", job.id)
        start_perf = time.perf_counter()
        success = False
        exception_str = None

        try:
            job.func(*job.args, **job.kwargs)
            success = True
        except Exception as e:
            exception_str = f"{type(e).__name__}: {str(e)}"
            logger.exception("Job task '%s' raised an unhandled exception.", job.id)

        duration = time.perf_counter() - start_perf
        now_utc = datetime.datetime.now(datetime.timezone.utc)

        # Apply state changes to job synchronously using critical section lock
        with self._lock:
            # Check container still holds the job (it could be deleted while executing)
            if job.id in self._jobs:
                current_job = self._jobs[job.id]
                current_job.run_count += 1
                current_job.last_run_end = now_utc
                current_job.last_run_duration = duration
                current_job.last_run_success = success
                current_job.last_run_exception = exception_str

                # Recompute status & next occurrence
                if current_job.status == JobStatus.RUNNING:
                    current_job.status = JobStatus.PENDING

                current_job.compute_next_run(now_utc)

            # Update master statistics
            if success:
                self._stats["successful_executions"] += 1
            else:
                self._stats["failed_executions"] += 1
