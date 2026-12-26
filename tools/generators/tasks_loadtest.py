"""Start a large number of tasks for load testing."""

from celery import chain

import django

NUMBER_OF_TASKS = 100

django.setup()


def main():
    from structures.tasks import fetch_all_notifications

    print(f"Starting {NUMBER_OF_TASKS} tasks...")
    chain([fetch_all_notifications.si() for _ in range(NUMBER_OF_TASKS)]).delay()
    print("Tasks started")


if __name__ == "__main__":
    main()
