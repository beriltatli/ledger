from collections.abc import Sequence

from app.models import RecurringRule
from app.repositories.base import OwnedRepository
from app.schemas.common import PageParams


class RecurringRepository(OwnedRepository[RecurringRule]):
    model = RecurringRule
    label = "Recurring rule"

    def list_page(
        self, user_id: int, params: PageParams, sort: str = "description"
    ) -> tuple[Sequence[RecurringRule], int]:
        keys = {
            "description": RecurringRule.description,
            "start_date": RecurringRule.start_date,
            "amount": RecurringRule.amount_minor,
        }
        return self._page(self._owned(user_id), params, sort, keys)

    def lock_active(self, user_id: int) -> Sequence[RecurringRule]:
        """Active rules, row-locked so that concurrent runs take turns."""
        statement = (
            self._owned(user_id)
            .where(RecurringRule.is_active.is_(True))
            .order_by(RecurringRule.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.session.scalars(statement).all()
