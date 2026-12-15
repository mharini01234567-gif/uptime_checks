
"""Monitoring checks used by PySentinel."""

import os
import shutil
import time
from pathlib import Path
import requests


class Check:
    def __init__(self, name):
        self.name = name

    def run(self):
        raise NotImplementedError

    def result(self, status, detail):
        return {
            "name": self.name,
            "status": status,
            "detail": str(detail)
        }


class DiskSpaceCheck(Check):
    def __init__(self, path, min_free_percent, fail_free_percent=5):
        super().__init__("Disk Space")
        self.path = Path(path)
        self.min_free_percent = float(min_free_percent)
        self.fail_free_percent = float(fail_free_percent)

    def run(self):
        try:
            total, used, free = shutil.disk_usage(self.path)

            free_percent = free / total * 100 if total else 0

            detail = f"{free_percent:.1f}% free on {self.path}"

            if free_percent <= self.fail_free_percent:
                return self.result("FAIL", detail)

            if free_percent < self.min_free_percent:
                return self.result("WARN", detail)

            return self.result("OK", detail)

        except (OSError, ValueError) as error:
            return self.result(
                "FAIL",
                f"Could not check disk space: {error}"
            )


class FolderSizeCheck(Check):
    def __init__(self, path, max_folder_mb, fail_folder_mb=None):
        super().__init__(f"Folder Size: {Path(path)}")

        self.path = Path(path)
        self.max_folder_mb = float(max_folder_mb)

        self.fail_folder_mb = (
            float(fail_folder_mb)
            if fail_folder_mb is not None
            else self.max_folder_mb * 1.5
        )

    def run(self):
        if not self.path.is_dir():
            return self.result(
                "FAIL",
                f"Folder does not exist: {self.path}"
            )

        total_bytes = 0

        for root, _, filenames in os.walk(
            self.path,
            followlinks=False
        ):

            for filename in filenames:
                try:
                    total_bytes += (
                        (Path(root) / filename).stat().st_size
                    )
                except OSError:
                    continue

        size_mb = total_bytes / (1024 ** 2)

        detail = (
            f"{size_mb:.1f} MB "
            f"(warning limit: {self.max_folder_mb:.1f} MB)"
        )

        if size_mb >= self.fail_folder_mb:
            return self.result("FAIL", detail)

        if size_mb > self.max_folder_mb:
            return self.result("WARN", detail)

        return self.result("OK", detail)


class LargeFileCheck(Check):
    def __init__(self, path, max_file_mb, fail_file_mb=None):
        super().__init__(f"Large Files: {Path(path)}")

        self.path = Path(path)
        self.max_file_mb = float(max_file_mb)

        self.fail_file_mb = (
            float(fail_file_mb)
            if fail_file_mb is not None
            else self.max_file_mb * 2
        )

    def run(self):
        if not self.path.is_dir():
            return self.result(
                "FAIL",
                f"Folder does not exist: {self.path}"
            )

        found = []

        for root, _, filenames in os.walk(
            self.path,
            followlinks=False
        ):

            for filename in filenames:
                file_path = Path(root) / filename

                try:
                    size_mb = (
                        file_path.stat().st_size / (1024 ** 2)
                    )
                except OSError:
                    continue

                if size_mb > self.max_file_mb:
                    found.append((size_mb, file_path))

        found.sort(key=lambda item: item[0], reverse=True)

        if not found:
            return self.result(
                "OK",
                f"No files larger than {self.max_file_mb:.1f} MB"
            )

        largest_mb, largest_path = found[0]

        detail = (
            f"{len(found)} large file(s); "
            f"largest is {largest_path} ({largest_mb:.1f} MB)"
        )

        return self.result(
            "FAIL" if largest_mb >= self.fail_file_mb else "WARN",
            detail
        )


class WebsiteCheck(Check):
    """Check one website; all network calls have a finite timeout."""

    def __init__(
        self,
        url,
        timeout=5,
        slow_response_ms=2000,
        expected_word=None
    ):
        super().__init__(f"Website: {url}")

        self.url = str(url)
        self.timeout = float(timeout)
        self.slow_response_ms = float(slow_response_ms)
        self.expected_word = expected_word

    def run(self):
        started = time.perf_counter()

        status_code = ""
        response_ms = ""

        try:
            response = requests.get(
                self.url,
                timeout=self.timeout
            )

            response_ms = round(
                (time.perf_counter() - started) * 1000,
                2
            )

            status_code = response.status_code

            if not 200 <= status_code < 300:
                result = self.result(
                    "FAIL",
                    f"HTTP {status_code}"
                )

            elif (
                self.expected_word
                and self.expected_word.lower()
                not in response.text.lower()
            ):
                result = self.result(
                    "FAIL",
                    f"HTTP {status_code}; expected text not found: "
                    f"{self.expected_word!r}"
                )

            elif response_ms > self.slow_response_ms:
                result = self.result(
                    "WARN",
                    f"HTTP {status_code}; slow response "
                    f"({response_ms:.2f} ms)"
                )

            else:
                result = self.result(
                    "OK",
                    f"HTTP {status_code}; {response_ms:.2f} ms"
                )

        except requests.exceptions.Timeout as error:
            result = self.result(
                "FAIL",
                f"Request timed out after {self.timeout:g}s: "
                f"{error or 'no response'}"
            )

        except requests.exceptions.ConnectionError as error:
            result = self.result(
                "FAIL",
                f"Connection failed: {error}"
            )

        except requests.exceptions.RequestException as error:
            result = self.result(
                "FAIL",
                f"Request error ({type(error).__name__}): {error}"
            )

        result.update({
            "url": self.url,
            "status_code": status_code,
            "response_ms": response_ms
        })

        return result
