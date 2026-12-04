from concurrent.futures import Future

import pytest

from .gather import gather
from .suspension import Suspension


class PendingSuspension(Suspension[None]):
    def __init__(self):
        super().__init__()
        self.future = Future[None]()

    def submit(self) -> Future[None]:
        return self.future


@pytest.mark.parametrize(
    ("error", "group_type"),
    [(ValueError(), ExceptionGroup), (KeyboardInterrupt(), BaseExceptionGroup)],
)
def test_gather_propagates_child_exceptions(error, group_type):
    suspension = PendingSuspension()
    gathered = gather(suspension).submit()

    suspension.future.set_exception(error)

    with pytest.raises(group_type) as caught:
        gathered.result(timeout=0)
    assert caught.value.exceptions == (error,)
