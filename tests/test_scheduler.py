import datetime
import time
import unittest
from typing import List

from taskscheduler import Scheduler, JobStatus, DuplicateJobError, JobNotFoundError, SchedulerStateError


class TestCronFlow(unittest.TestCase):
    def setUp(self) -> None:
        self.scheduler = Scheduler(max_workers=2)

    def tearDown(self) -> None:
        self.scheduler.shutdown(wait=False)

    def test_add_job(self) -> None:
        counter = 0

        def task():
            nonlocal counter
            counter += 1

        job = self.scheduler.add_job("test-job", task)
        self.assertEqual(job.id, "test-job")
        self.assertEqual(job.status, JobStatus.PENDING)
        self.assertEqual(len(self.scheduler.list_jobs()), 1)

        # Test duplicate job error
        with self.assertRaises(DuplicateJobError):
            self.scheduler.add_job("test-job", task)

    def test_remove_job(self) -> None:
        def task():
            pass

        self.scheduler.add_job("j1", task)
        self.scheduler.remove_job("j1")
        self.assertEqual(len(self.scheduler.list_jobs()), 0)

        with self.assertRaises(JobNotFoundError):
            self.scheduler.remove_job("non-existent")

    def test_pause_resume_job(self) -> None:
        def task():
            pass

        job = self.scheduler.add_job("j1", task)
        self.scheduler.pause_job("j1")
        self.assertEqual(job.status, JobStatus.PAUSED)
        self.assertIsNone(job.next_run_time)

        self.scheduler.resume_job("j1")
        self.assertEqual(job.status, JobStatus.PENDING)
        self.assertIsNotNone(job.next_run_time)

        with self.assertRaises(JobNotFoundError):
            self.scheduler.pause_job("ghost")

    def test_one_off_job_execution(self) -> None:
        execution_count = 0
        execution_times: List[datetime.datetime] = []

        def sample_task(val: int):
            nonlocal execution_count
            execution_count += val
            execution_times.append(datetime.datetime.now(datetime.timezone.utc))

        now = datetime.datetime.now(datetime.timezone.utc)
        # Start immediately
        job = self.scheduler.add_job(
            "one-off", sample_task, args=(5,), start_time=now - datetime.timedelta(seconds=1)
        )

        self.scheduler.start()
        # Wait up to 1 second for background monitoring process to call execution
        for _ in range(20):
            time.sleep(0.05)
            if execution_count > 0:
                break

        self.assertEqual(execution_count, 5)
        # Triggered state verification
        cached_job = self.scheduler.get_job("one-off")
        self.assertEqual(cached_job.run_count, 1)
        self.assertEqual(cached_job.status, JobStatus.FINISHED)
        self.assertTrue(cached_job.last_run_success)
        self.assertIsNone(cached_job.next_run_time)

    def test_recurring_job_execution(self) -> None:
        counter = 0

        def recurring():
            nonlocal counter
            counter += 1

        now = datetime.datetime.now(datetime.timezone.utc)
        # Start in the past, run every 100ms
        self.scheduler.add_job(
            "recurring",
            recurring,
            interval=datetime.timedelta(milliseconds=100),
            start_time=now - datetime.timedelta(seconds=2),
        )

        self.scheduler.start()
        # Allow enough time for multiple executions
        time.sleep(0.4)
        self.scheduler.shutdown()

        self.assertGreaterEqual(counter, 2)
        job = self.scheduler.get_job("recurring")
        self.assertGreaterEqual(job.run_count, 2)

    def test_max_runs_limit(self) -> None:
        counter = 0

        def task():
            nonlocal counter
            counter += 1

        now = datetime.datetime.now(datetime.timezone.utc)
        self.scheduler.add_job(
            "limited",
            task,
            interval=datetime.timedelta(milliseconds=50),
            start_time=now - datetime.timedelta(seconds=1),
            max_runs=3,
        )

        self.scheduler.start()
        time.sleep(0.3)
        self.scheduler.shutdown()

        # It must execute EXACTLY 3 times and then transition to FINISHED
        self.assertEqual(counter, 3)
        job = self.scheduler.get_job("limited")
        self.assertEqual(job.run_count, 3)
        self.assertEqual(job.status, JobStatus.FINISHED)
        self.assertIsNone(job.next_run_time)

    def test_error_handling_and_stats(self) -> None:
        def failing_task():
            raise ValueError("Deliberate failure")

        self.scheduler.add_job("failure_job", failing_task)
        self.scheduler.start()

        for _ in range(20):
            time.sleep(0.05)
            stats = self.scheduler.get_stats()
            if stats["failed_executions"] > 0:
                break

        # Verification of failure stats
        stats = self.scheduler.get_stats()
        self.assertEqual(stats["failed_executions"], 1)

        job = self.scheduler.get_job("failure_job")
        self.assertFalse(job.last_run_success)
        self.assertIsNotNone(job.last_run_exception)
        self.assertIn("ValueError: Deliberate failure", job.last_run_exception or "")

    def test_invalid_lifecycle_states(self) -> None:
        self.scheduler.start()
        with self.assertRaises(SchedulerStateError):
            self.scheduler.start()


if __name__ == "__main__":
    unittest.main()
