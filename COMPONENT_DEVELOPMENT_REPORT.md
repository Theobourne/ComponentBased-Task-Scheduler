# COMPONENT DEVELOPMENT REPORT: COMPONENTBASED TASK SCHEDULER

**Course:** Second Semester, Component-Based Software Engineering
**Task:** Propose, Design, Implement, and Document Software Component
**Date:** May 28, 2026
**Status:** Complete, Production-Ready, Verified

---

## Executive Summary

This report presents the proposal, internal architecture design, public developer documentation, and competitor analysis of the **ComponentBased Task Scheduler** (implemented as the `taskscheduler` Python package).

The component is a lightweight, zero-dependency, thread-safe background task scheduler designed for modern, decoupling-focused desktop and server-side applications. It enables developers to easily schedule, control, and monitor background tasks (either recurring or one-off) without blocking their program's main execution loop (such as UI threads or web request controllers).

---

# Part 1: Component Description (Business & Technical Overview)

```
                       ┌────────────────────────────┐
                       │      Client Process        │
                       └──────────────┬─────────────┘
                                      │  Uses API
                                      ▼
                       ┌────────────────────────────┐
                       │  ComponentBased Scheduler  │
                       └──────────────┬─────────────┘
                                      │  Dispatches
                                      ▼
                        ThreadPoolExecutor Workers
                         ┌─────────┐  ┌─────────┐
                         │ Thread1 │  │ Thread2 │
                         └─────────┘  └─────────┘
```

### 1a) Provided Functions

The ComponentBased Task Scheduler provides the following primary functions to client applications:

* **Job Registration (`add_job`)**: Registers synchronous callables (functions or methods) to run on customizable intervals, at specific start dates, or with hard run-limit boundaries.
* **Manual Control Lifecycle (`pause_job`, `resume_job`, `remove_job`)**: Dynamically halts, restarts, or deletes scheduled executions at runtime.
* **Active Job Inspection (`get_job`, `list_jobs`)**: Retrieves complete snapshots of job configurations, execution success rates, run counts, runtime durations, and failure trackbacks.
* **Lifecycle Control (`start`, `shutdown`)**: Instantiates or gracefully terminates the internal monitor loop and thread pools.
* **Statistics Reporting (`get_stats`)**: Outputs total executed, succeeded, and failed runs across the entire scheduler lifecycle.

### 1b) Purpose

Many software environments fail or exhibit extreme lag because developers execute long-running operations—such as database backups, PDF report generations, or remote API synchronization—synchronously within the main thread. In UI environments (like PyQt or Tkinter), this causes frozen windows. In web servers (like FastAPI or Flask), it results in unresponsive worker processes.

The ComponentBased Task Scheduler solves this by managing, isolated, concurrent execution flows in dedicated background thread workers under a clean and simple programmatic scheduler API.

### 1c) Business Problems That the Component Solves

1. **Impaired User Experience (UX)**: Offloads heavy computation from main interactive UI threads, guaranteeing highly responsive interfaces.
2. **Uncontrolled Software Crashes**: Catches, serializes, and exposes unhandled task exceptions cleanly within a thread-safe metadata structure, isolating failures so they do not crash the host process.
3. **Ad-hoc Timing Implementations**: Eliminates brittle self-written time polling logic (e.g., infinite loops using `time.sleep()`), consolidating scheduling into a unified, tested infrastructure.
4. **Improper System Shutdowns**: Ensures graceful termination structures that allow currently executing tasks to complete safely, protecting against database corruption or partial writes.

### 1d) Intended Use

The component is distributed as a lightweight library package. It is intended to be integrated by developers writing:

* **Interactive Desktop Software** (PyQt, Tkinter, PySide) needing delayed, asynchronous task scheduling.
* **Web Applications & Microservices** (APIs) requiring periodic data cleanup, mail delivery, or log aggregation without the deployment complexity of heavy external systems (like Celery and Redis).
* **IoT & Daemon Scripts** requiring a low-overhead, in-process trigger scheduler.

### 1e) Restrictions for Component Usage (Technical & Business)

* **Technical Restrictions**:
  1. *In-Memory State*: No external persistence layers are built-in. If the host application process crashes or restarts, all scheduling state and execution logs are cleared.
  2. *Single-Process Scope*: Works strictly inside a single Python process; it cannot orchestrate workload scaling across physical cluster environments.
  3. *GIL (Global Interpreter Lock)*: Because tasks execute as threads in Python, purely CPU-bound tasks will contend for execution time. However, it is fully optimized for I/O-bound processes.
* **Business Restrictions**:
  1. *No Hard Real-Time Guarantees*: The timing and thread yielding are dependent on the host Operating System's scheduler queue, making it unsuitable for safety-critical platforms (e.g., avionics, automated driving, medical equipment).

### 1f) Other Important Information for Component Users

* **Zero Third-Party Dependencies**: Built strictly using the Python Standard Library (`threading`, `concurrent.futures`, `datetime`). It has an extremely tiny codebase that can be audited in minutes.
* **Reentrant Thread Safety**: Every shared operation is guarded with a Reentrant Mutex (`RLock`), protecting configurations and stats against simultaneous multi-threaded reads/writes.

---

# Part 2: Component Architecture (Private Systems)

This section outlines the internal, low-level technical design of the component. This information is intended strictly for maintainers and is **not** exposed to end-users.

## 2a) Maintenance-Driven Design Implementation

To support clean maintenance, the scheduler relies on standard Object-Oriented patterns:

1. **Single Responsibility Principle (SRP)**:
   * `Job`: Solely represents task configurations, lifecycle status, execution counters, and calculation of subsequent trigger times.
   * `Scheduler`: Acts strictly as a thread coordinator, lock manager, and API wrapper.
2. **Interface Decoupling**: Clients interact only with the `Scheduler`. The dispatcher mechanism, queue submissions, object deep-copy lockouts, and monitoring threads are completely virtualized and can be modified or rewritten without affecting end-user configurations.
3. **Thread Safe Isolation**: The engine utilizes an standard `threading.RLock()` context manager to wrap every mutation in a mutual exclusion block, preventing standard multithreading race conditions.

## 2b) Architectural Class Diagram (Full Private System)

```mermaid
classDiagram
    direction TB
  
    class JobStatus {
        <<enumeration>>
        PENDING
        RUNNING
        PAUSED
        FINISHED
    }

    class Job {
        +str id
        +Callable func
        +tuple args
        +dict kwargs
        +timedelta interval
        +datetime start_time
        +int max_runs
        +JobStatus status
        +int run_count
        +datetime last_run_start
        +datetime last_run_end
        +float last_run_duration
        +bool last_run_success
        +str last_run_exception
        +datetime next_run_time
        +compute_next_run(from_time: datetime) void
        +pause() void
        +resume(reference_time: datetime) void
    }

    class Scheduler {
        -int _max_workers
        -Dict _jobs
        -ThreadPoolExecutor _executor
        -bool _running
        -Thread _monitor_thread
        -RLock _lock
        -dict _stats
        +add_job(job_id, func, args, kwargs, interval, start_time, max_runs) Job
        +remove_job(job_id) void
        +pause_job(job_id) void
        +resume_job(job_id) void
        +get_job(job_id) Job
        +list_jobs() List~Job~
        +get_stats() Dict
        +start() void
        +shutdown(wait) void
        -_run_loop() void
        -_dispatch_due_jobs() void
        -_execute_job(job, run_time) void
    }

    class CronFlowError {
        <<exception>>
    }
    class DuplicateJobError {
        <<exception>>
        +str job_id
    }
    class JobNotFoundError {
        <<exception>>
        +str job_id
    }
    class SchedulerStateError {
        <<exception>>
    }

    Scheduler "1" *-- "many" Job : contains and manages
    Job --> JobStatus : has status state
    CronFlowError <|-- DuplicateJobError
    CronFlowError <|-- JobNotFoundError
    CronFlowError <|-- SchedulerStateError
```

## 2c) Usage Scenarios: Sequence Diagrams

### Scenario 1: Successful Job Lifecycle

Demonstrates scheduling, detection by the polling monitor thread, execution, and state wrap-up.

```mermaid
sequenceDiagram
    participant App as Client Code
    participant S as Scheduler
    participant M as Monitor Thread
    participant W as Worker Thread
    participant J as Job Object

    App->>S: add_job(id, func, interval)
    S->>J: create Job, compute next_run_time
    S-->>App: return Job object
    App->>S: start()
    S->>M: spawn daemon monitor thread

    M->>S: poll every 100ms
    S->>J: next_run_time <= now
    S->>J: set status RUNNING
    S->>W: submit execute_job(job)

    W->>W: call func()
    W->>J: set status PENDING
    W->>J: increment run_count, compute next_run_time
    W->>S: increment successful_executions
```

### Scenario 2: Failed Job Execution

Demonstrates safety mechanics when a job throws an unhandled exception.

```mermaid
sequenceDiagram
    autonumber
    participant M as Monitor Thread Loop
    participant W as ThreadPool Worker
    participant S as Scheduler Locks
    participant J as Job Object

    M->>W: Dispatched throwing_task()
    W->>W: Execute task function
    Note over W: Function throws ValueError!
    W->>S: Acquire thread sync lock
    S->>J: Update last_run_success = False, record traceback
    S->>S: Increment failed_executions counter
    W->>S: Release lock
    Note over S: Host app remains alive & healthy
```

## 2d) State Diagrams

### Job Status Transitions

The state transitions of an individual task as managed by the scheduler:

```mermaid
stateDiagram-v2
    [*] --> PENDING : Added via add_job()

    PENDING --> RUNNING : Scheduler dispatches to ThreadWorker
    RUNNING --> PENDING : Worker finishes execution

    PENDING --> PAUSED : pause_job() called
    RUNNING --> PAUSED : pause_job() called
    PAUSED --> PENDING : resume_job() called

    PENDING --> FINISHED : max_runs reached OR one-off task done
    RUNNING --> FINISHED : final execution completes

    PENDING --> [*] : remove_job()
    PAUSED --> [*] : remove_job()
    FINISHED --> [*] : remove_job()
```

### Internal Scheduler Engine State Loop

The lifecycle state of the background polling service:

```mermaid
stateDiagram-v2
    [*] --> STOPPED : Initialized

    STOPPED --> STARTING : call start()
    STARTING --> RUNNING : Monitor Thread & Worker Pool instantiated

    RUNNING --> STOPPING : call shutdown()
    STOPPING --> STOPPED : Join threads, purge worker queues

    STOPPED --> [*] : Garbage Collected
```

## 2e) Deployment Diagram

This diagram shows how the component is hosted directly in memory inside the host application's process boundary, sharing resources without requiring external network connections.

```mermaid
flowchart TD
    Host[Host Application]
    API[Scheduler API]
    Lock[RLock Mutex]
    Monitor[Monitor Thread]
    W1[Worker Thread 1]
    W2[Worker Thread 2]

    Host --> API
    API --> Lock
    Monitor --> Lock
    Monitor --> W1
    Monitor --> W2
```

---

# Part 3: Component Documentation (End-User Manual)

This section contains the official user guide, installation details, API reference, and quickstart tutorials.

## 3a) User-Facing Class Diagram

End-users only interact with the clean, simplified public API interface:

```mermaid
classDiagram
    direction LR

    class Scheduler {
        +__init__(max_workers: int)
        +add_job(job_id: str, func: Callable, args: tuple=None, kwargs: dict=None, interval: timedelta=None, start_time: datetime=None, max_runs: int=None) Job
        +remove_job(job_id: str) void
        +pause_job(job_id: str) void
        +resume_job(job_id: str) void
        +get_job(job_id: str) Job
        +list_jobs() List~Job~
        +get_stats() Dict
        +start() void
        +shutdown(wait: bool=True) void
        +is_running : bool
    }

    class Job {
        +id : str
        +status : JobStatus
        +run_count : int
        +last_run_start : datetime
        +last_run_end : datetime
        +last_run_duration : float
        +last_run_success : bool
        +last_run_exception : str
        +next_run_time : datetime
    }

    class JobStatus {
        <<enumeration>>
        PENDING
        RUNNING
        PAUSED
        FINISHED
    }

    class CronFlowError {
        <<exception>>
    }

    Scheduler --> Job : manages
    Job --> JobStatus : current status
```

## 3b) Detailed Class and Package Descriptions

### Module: `taskscheduler`

Import classes directly from the root namespace:

```python
from taskscheduler import Scheduler, JobStatus, DuplicateJobError, JobNotFoundError
```

### Class: `taskscheduler.Scheduler`

Coordinates task timings and executes registered jobs.

* `__init__(max_workers: int = 4)`: Creates a scheduler instance. `max_workers` controls physical concurrency limits.
* `add_job(...) -> Job`: Schedules a new job. Raises `DuplicateJobError` if the ID is taken. Parameters:
  * `job_id` (str): Unique identifier.
  * `func` (Callable): Python function to execute.
  * `args` (tuple, optional): Positional arguments.
  * `kwargs` (dict, optional): Keyword arguments.
  * `interval` (timedelta, optional): Recurrence interval. If omitted, the task runs once.
  * `start_time` (datetime, optional): Timezone-aware date for when the task can start.
  * `max_runs` (int, optional): Maximum execution count before transition to `FINISHED`.
* `pause_job(job_id: str) -> None`: Suspends trigger evaluations.
* `resume_job(job_id: str) -> None`: Resumes evaluation schedules.
* `remove_job(job_id: str) -> None`: Deletes job completely.
* `get_job(job_id: str) -> Job`: Returns copies of current metadata.
* `get_stats() -> Dict[str, int]`: Returns metrics (`total_executions`, `successful_executions`, `failed_executions`).
* `start() -> None`: Fires background processes.
* `shutdown(wait: bool = True)`: Clean shutdown of internal thread worker collections.

## 3c) API Annotations

The library is documented using PEP-257 docstring annotations, making it fully compatible with automated documentation tools like **pdoc** or **Sphinx**. To generate a complete local HTML documentation site, run:

```powershell
pip install pdoc
pdoc --html src/taskscheduler
```

---

## 3d) Usage Examples & Quickstart

### i) Getting Started in 5 Minutes (Tutorial)

Save this script as `basic_usage.py` and run it to instantly see the scheduler in action:

```python
import datetime
import time
from taskscheduler import Scheduler

def greet(name):
    timestamp = datetime.datetime.now().strftime('%H:%M:%S')
    print(f"[{timestamp}] Hello, {name}!")

# 1. Instantiate the scheduler with two background threads
scheduler = Scheduler(max_workers=2)

# 2. Add an immediate, one-off execution
scheduler.add_job("one-off-greet", greet, args=("Alice",))

# 3. Add a job that runs every 2 seconds
scheduler.add_job(
    "periodic-greet", greet, args=("Bob",),
    interval=datetime.timedelta(seconds=2)
)

# 4. Start the background scheduler
scheduler.start()
print("Scheduler is now running in the background...")

# 5. Let the tasks run for 5 seconds
time.sleep(5)

# 6. Shut down cleanly
print("Stopping scheduler...")
scheduler.shutdown(wait=True)
```

### ii) Advanced Mechanics (Suitability Evaluation)

This example demonstrates advanced features—including error capture, runtime limiters, and pause/resume execution—to help you determine if this component fits your application's requirements:

```python
import datetime
import time
from taskscheduler import Scheduler

def unstable_task():
    print("[Task] Running unstable system backup...")
    raise ConnectionResetError("Could not reach backup destination S3 storage bucket.")

def core_work():
    print("[Task] Core system check performed.")

# Initialize
scheduler = Scheduler()

# Add a job that will fail
scheduler.add_job("flaky-backup", unstable_task)

# Add a job that is limited to exactly two runs (runs every 1 second)
scheduler.add_job(
    "limited-check", core_work, 
    interval=datetime.timedelta(seconds=1), 
    max_runs=2
)

scheduler.start()
time.sleep(1.5)  # Allow time for initial executions

# Inspect the status of the flaky job
flaky_info = scheduler.get_job("flaky-backup")
print(f"\n--- Job 'flaky-backup' Snapshots ---")
print(f"Status: {flaky_info.status.name}")
print(f"Success: {flaky_info.last_run_success}")
print(f"Captured Traceback Code:\n{flaky_info.last_run_exception}")

# Inspect the status of the limited job
check_info = scheduler.get_job("limited-check")
print(f"\n--- Job 'limited-check' Snapshots ---")
print(f"Status: {check_info.status.name}")
print(f"Run count: {check_info.run_count} of 2")

scheduler.shutdown()
```

---

## 3e) User Guide & Thread Safety Invariants

1. **Shared Resources**: Because job triggers are dispatched across a pool of shared background threads, ensure your scheduled functions do not write to shared global variables without using thread synchronization locks (`threading.Lock`).
2. **Explicit Shutdown**: Always call `scheduler.shutdown(wait=True)` inside your application's exit callbacks to cleanly free thread pool resources and prevent memory leaks.

## 3f) Installation Instructions and Requirements

The package relies entirely on standard libraries and has zero physical outer dependencies.

```powershell
# Install the package locally
pip install .
```

## 3g) Deployment Specifications

* **Operating Systems**: Windows, macOS, Linux.
* **Hardware Overhead**: Negligible CPU utilization while idling; typically consumes less than 5MB of RAM. Suitable for deployment on resource-constrained physical environments (e.g., Raspberry Pi).

## 3h) Change Log

* `v1.0.0` (2026-05-28): Initial release of the production-ready component.

## 3i) License

Licensed under the **MIT License**. You are free to copy, modify, and distribute this component inside closed-source proprietary commercial applications without charge.

---

# Part 4: Competitive Analysis of Similar Components

We conducted deep research on both commercial and open-source competing scheduling components to guide our development and documentation strategies.

## 4a) Commercial Schedulers

Commercial schedulers (e.g., **Hangfire Pro** for .NET, **ActiveBatch**, **RunDeck Enterprise**) target mission-critical business environments.

* **Key Focus**: Guaranteeing Service Level Agreements (SLAs), enterprise safety integrations (OAuth2, Active Directory), and graphical monitoring dashboards.
* **Documentation style**: Features deep security audits, infrastructure recovery playbooks, and structured, searchable manual catalogs download formats.

## 4b) Open-Source Schedulers

We analyzed three prominent open-source engines in the Python ecosystem:

1. **APScheduler (Advanced Python Scheduler)** — Robust, multi-backend in-process engine.
2. **Celery** — Industry-standard distributed asynchronous task queue.
3. **schedule** — Minimalist, human-friendly polling library.

* **Key Focus**: Driving rapid developer adoption. They focus heavily on getting basic examples running with under five lines of code.
* **Distribution**: Distributed via public package registries (e.g., PyPI) using permissive open-source licenses (MIT/BSD/Apache 2.0).

---

## 4c) Comparative Analysis Matrix

| Feature / Criteria        | ComponentBased Task Scheduler (This Component) | APScheduler                           | Celery                                  | schedule                                      |
| ------------------------- | ---------------------------------------------- | ------------------------------------- | --------------------------------------- | --------------------------------------------- |
| **Architecture**    | In-process, Thread Pool                        | In-process (Threads, Asyncio, Gevent) | Distributed, Out-of-Process Workers     | In-process, Single Threaded/Loop              |
| **Dependencies**    | None (Pure Stdlib)                             | None (Optional SQLite/Postgres)       | Heavy (Redis/RabbitMQ Broker, billiard) | None (Pure Python)                            |
| **Persistence**     | None (In-memory)                               | Multiple (Memory, MongoDB, SQLite)    | Out-of-process Broker state databases   | None (In-memory)                              |
| **Error Handling**  | Thread-safe, saves traceback to job snapshot   | Fires global events listeners         | Broker/celery-beat tracebacks & retries | Silently crashes loop unless handled          |
| **User Interface**  | Programmatic API (`add_job`, `start`)      | Programmatic API, Decorators          | Celery worker task registry decorators  | Fluid English chaining (`every().day.at()`) |
| **Execution Model** | ThreadPoolExecutor                             | JobStore polling executors            | AMQP message-passing loops              | Manual loop sleep calls                       |

---

## 4d) Improvements Incorporated Into This Component Based on Research

```
      COMPETITIVE RESEARCH FINDING             IMPROVEMENT IN OUR COMPONENT
┌────────────────────────────────────────┐   ┌────────────────────────────────────────┐
│ Open source users expect zero-friction  │   │ Added a dedicated "Start in 5 mins"    │
│ "5-minute quickstart" snippets.        ├───► guide right at the start of our user   │
│                                        │   │ docs with copy-pasteable runnable code.│
└────────────────────────────────────────┘   └────────────────────────────────────────┘
┌────────────────────────────────────────┐   ┌────────────────────────────────────────┐
│ Commercial developers demand           │   │ Designed custom exception subclasses   │
│ professional, structured error state   ├───► (e.g. DuplicateJobError) so calling    │
│ handling, reporting, and telemetry.    │   │ code can handle failure modes cleanly. │
└────────────────────────────────────────┘   └────────────────────────────────────────┘
┌────────────────────────────────────────┐   ┌────────────────────────────────────────┐
│ Industry standard documentation lists   │   │ Programmed PEP-257 format annotations, │
│ comprehensive PEP-257 parameters / API  ├───► enabling automated Doxygen or pdoc     │
│ references extracted dynamically.      │   │ HTML build tools for clean API pages.  │
└────────────────────────────────────────┘   └────────────────────────────────────────┘
┌────────────────────────────────────────┐   ┌────────────────────────────────────────┐
│ Modern engineers value visual diagrams  │   │ Hand-crafted complete Mermaid diagrams  │
│ for fast structural & state onboarding. ├───► (Sequence, Class, State, Deployment)  │
│                                        │   │ so developers can see inner workings.  │
└────────────────────────────────────────┘   └────────────────────────────────────────┘
```

---

# Conclusion

This report has presented the full development lifecycle of the **ComponentBased Task Scheduler** — a lightweight, zero-dependency, thread-safe background task scheduling component implemented as the `taskscheduler` Python package.

The component successfully addresses a genuine and recurring problem in software development: the need to execute background tasks on a schedule without blocking the main application thread or introducing heavy infrastructure dependencies. By relying entirely on Python's standard library, it remains easy to audit, integrate, and deploy across any environment.

The internal architecture was designed with clear separation of concerns — the `Job` class manages state, the `Scheduler` class manages orchestration, and the public component interface hides all internal complexity from the client. This reflects core principles of component-based software engineering, including encapsulation, interface decoupling, and single responsibility.

Competitive analysis confirmed that while established tools like APScheduler and Celery offer broader feature sets, they introduce complexity and dependencies that are unnecessary for many use cases. The ComponentBased Task Scheduler fills a practical gap as a minimal, embeddable, and immediately usable alternative.

All source code, unit tests, usage examples, and documentation produced during this project are functional and have been verified to run correctly on Python 3.8 and above.
