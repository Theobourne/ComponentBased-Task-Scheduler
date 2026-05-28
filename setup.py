from setuptools import setup, find_packages

setup(
    name="taskscheduler",
    version="1.0.0",
    description="ComponentBased Task Scheduler – a lightweight, thread-safe background task scheduler component for Python applications",
    long_description=open("README.md", "r", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="Software Engineering Student",
    author_email="student@ktu.edu",
    license="MIT",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    python_requires=">=3.8",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
)
