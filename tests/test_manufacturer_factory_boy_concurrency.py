
import multiprocessing

import time

from django.db import connection
from django.test import TransactionTestCase

from tests.factory_boy_concurrency_worker import (
    create_competing_manufacturer,
)


class TestManufacturerFactoryBoyConcurrency(TransactionTestCase):

    def test_simultaneous_creation_with_same_name(self):

        if connection.vendor != "postgresql":
            self.skipTest(
                "This integration test requires PostgreSQL."
            )

        from django.conf import settings
        from inventory.models import Manufacturer

        worker_count = 8

        # Start from a clean table.
        Manufacturer.objects.all().delete()

        db_settings = connection.settings_dict.copy()
        settings_module = settings.SETTINGS_MODULE

        context = multiprocessing.get_context("spawn")

        barrier = context.Barrier(worker_count)
        result_queue = context.Queue()

        processes = []

        for _ in range(worker_count):
            process = context.Process(
                target=create_competing_manufacturer,
                args=(
                    db_settings,
                    settings_module,
                    barrier,
                    result_queue,
                ),
            )

            processes.append(process)

        connection.close()

        # Start all workers.
        for process in processes:
            process.start()

        # Give all workers a common timeout.
        deadline = time.monotonic() + 90

        for process in processes:
            remaining = max(0, deadline - time.monotonic())
            process.join(timeout=remaining)

        # Terminate workers that did not finish.
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)

        alive_processes = [
            process
            for process in processes
            if process.is_alive()
        ]

        self.assertEqual(
            alive_processes,
            [],
            "One or more worker processes did not terminate.",
        )

        exit_codes = [
            process.exitcode
            for process in processes
        ]

        self.assertEqual(
            exit_codes,
            [0] * worker_count,
            f"Unexpected worker exit codes: {exit_codes}",
        )

        # Collect results from all workers.
        results = []

        for _ in range(worker_count):
            results.append(result_queue.get(timeout=10))

        result_queue.close()
        result_queue.join_thread()

        errors = [
            result[1]
            for result in results
            if result[0] == "error"
        ]

        self.assertEqual(
            errors,
            [],
            "Worker errors:\n" + "\n".join(errors),
        )

        successful_results = [
            result
            for result in results
            if result[0] == "success"
        ]

        self.assertEqual(
            len(successful_results),
            worker_count,
        )

        # --------------------------------------------------
        # Verify database results
        # --------------------------------------------------

        manufacturers = list(
            Manufacturer.objects.order_by("pk")
        )

        self.assertEqual(
            len(manufacturers),
            worker_count,
        )

        names = [
            manufacturer.name
            for manufacturer in manufacturers
        ]

        # Exactly one process must preserve Lenovo.
        self.assertEqual(
            names.count("Lenovo"),
            1,
        )

        # All other processes must generate fallback names.
        generated_names = [
            name
            for name in names
            if name != "Lenovo"
        ]

        self.assertEqual(
            len(generated_names),
            worker_count - 1,
        )

        for name in generated_names:
            self.assertRegex(
                name,
                r"^Manufacturer [0-9]+$",
            )

        # No duplicates after case/whitespace normalization.
        normalized_names = [
            name.strip().casefold()
            for name in names
        ]

        self.assertEqual(
            len(normalized_names),
            len(set(normalized_names)),
        )

        # Every worker result must correspond to a DB record.
        database_records = {
            (manufacturer.pk, manufacturer.name)
            for manufacturer in manufacturers
        }

        worker_records = {
            (result[1], result[2])
            for result in successful_results
        }

        self.assertEqual(
            worker_records,
            database_records,
        )
