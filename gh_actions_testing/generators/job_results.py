"""Generator: results a workflow job can report to the jobs that need it.

GitHub documents four values for ``needs.<job_id>.result``. The empty string
stands beside them because a reference to a job that is absent from ``needs``
expands to it, so a consumer of the result can receive it as well.
"""

from __future__ import annotations

from typing import Final

SUCCESS: Final = "success"
DOCUMENTED_RESULTS: Final = (SUCCESS, "failure", "cancelled", "skipped")
ABSENT_RESULT: Final = ""


def every_result() -> tuple[str, ...]:
    """Return each documented job result and the absent one."""
    return (*DOCUMENTED_RESULTS, ABSENT_RESULT)


def results_other_than_success() -> tuple[str, ...]:
    """Return each result of a job that did not succeed, the absent one included."""
    return tuple(result for result in every_result() if result != SUCCESS)
